"""
Delala Main Orchestrator (Simplified - No n8n)
Coordinates scraping, Google Sheets writing, video generation, and Telegram delivery.
"""

import os
import sys
import asyncio
import logging
import json
import random
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
import httpx
from telethon import TelegramClient
from google.oauth2 import service_account
from googleapiclient.discovery import build

from tg_scraper import TelegramCarScraper
from jiji_scraper import JijiCarScraper
from video_maker import VideoMaker

load_dotenv()

logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ListingIdGenerator:
    """Generates unique Listing IDs in format #ADxxxx."""

    def __init__(self, start: int = 1):
        self.current = start

    def next_id(self) -> str:
        """Generate the next Listing ID."""
        id_num = self.current
        self.current += 1
        return f"#AD{id_num:04d}"


class GoogleSheetsWriter:
    """Writes listing data directly to Google Sheets."""

    def __init__(self):
        """Initialize Google Sheets client."""
        self.sheet_id = os.getenv('GOOGLE_SHEET_ID')
        self.inventory_tab = os.getenv('GOOGLE_SHEET_INVENTORY_TAB', 'Inventory')
        self.leads_tab = os.getenv('GOOGLE_SHEET_LEADS_TAB', 'Leads')
        self.service_account_info = None

        # Load service account
        sa_base64 = os.getenv('GOOGLE_SERVICE_ACCOUNT_BASE64')
        if sa_base64:
            import base64
            self.service_account_info = json.loads(base64.b64decode(sa_base64))
        elif os.getenv('GOOGLE_SERVICE_ACCOUNT_PATH'):
            with open(os.getenv('GOOGLE_SERVICE_ACCOUNT_PATH'), 'r') as f:
                self.service_account_info = json.load(f)

        if self.service_account_info:
            credentials = service_account.Credentials.from_service_account_info(
                self.service_account_info,
                scopes=['https://www.googleapis.com/auth/spreadsheets']
            )
            self.service = build('sheets', 'v4', credentials=credentials)
        else:
            logger.warning("No Google Sheets credentials configured")

    def append_to_inventory(self, listing: Dict) -> bool:
        """Append a listing to the Inventory sheet."""
        if not self.service:
            logger.warning("Google Sheets service not available")
            return False

        try:
            # Mask seller phone
            seller_phone = listing.get('seller_phone', '')
            masked_phone = seller_phone[:4] + '***' + seller_phone[-2:] if seller_phone else '***'

            row = [
                listing['listing_id'],
                listing['source'],
                listing.get('make', 'Unknown'),
                listing.get('model', 'Unknown'),
                listing.get('year', 2020),
                listing.get('price_etb', 0),
                listing.get('mileage_km', 0),
                listing.get('fuel_type', 'Unknown'),
                listing.get('transmission', 'Unknown'),
                listing.get('condition', 'Unknown'),
                listing.get('location', 'Addis Ababa'),
                seller_phone,
                masked_phone,
                ','.join(listing.get('image_urls', [])),
                listing.get('raw_text', '')[:500],
                'pending',
                datetime.now().isoformat(),
                datetime.now().isoformat()
            ]

            body = {'values': [row]}

            self.service.spreadsheets().values().append(
                spreadsheetId=self.sheet_id,
                range=f"{self.inventory_tab}!A:R",
                valueInputOption="USER_ENTERED",
                body=body
            ).execute()

            logger.info(f"Added {listing['listing_id']} to Google Sheets")
            return True

        except Exception as e:
            logger.error(f"Error writing to Google Sheets: {e}")
            return False


class DelalaOrchestrator:
    """Main orchestrator for the Delala pipeline (simplified)."""

    def __init__(self):
        """Initialize the orchestrator."""
        self.tg_api_id = int(os.getenv('TG_API_ID'))
        self.tg_api_hash = os.getenv('TG_API_HASH')
        self.tg_phone = os.getenv('TG_PHONE')
        self.tg_my_user_id = int(os.getenv('TG_MY_USER_ID', '0'))

        self.id_generator = ListingIdGenerator(
            start=int(os.getenv('LISTING_ID_START', '1'))
        )

        self.video_maker = VideoMaker()
        self.sheets_writer = GoogleSheetsWriter()
        self.tg_client = None

    async def init_telegram(self):
        """Initialize Telegram client for sending videos."""
        self.tg_client = TelegramClient('sender_session', self.tg_api_id, self.tg_api_hash)
        await self.tg_client.connect()
        if not await self.tg_client.is_user_authorized():
            logger.warning("Telegram client not authorized. Videos won't be sent.")

    async def close_telegram(self):
        """Close Telegram client."""
        if self.tg_client:
            await self.tg_client.disconnect()

    async def send_video_with_approval(self, video_path: str, listing: Dict) -> bool:
        """Send video to Telegram with inline approval buttons."""
        if not self.tg_client or not await self.tg_client.is_user_authorized():
            logger.warning("Telegram client not available. Video not sent.")
            return False

        try:
            make = listing.get('make', 'Car')
            model = listing.get('model', '')
            hashtags = self.video_maker.generate_hashtags(make, model)

            caption = (
                f"🚗 **New Car Listing**\n\n"
                f"**ID:** {listing['listing_id']}\n"
                f"**Car:** {make} {model} ({listing.get('year', 2020)})\n"
                f"**Price:** {listing.get('price_etb', 0):,} ETB\n"
                f"**Location:** {listing.get('location', 'Addis Ababa')}\n\n"
                f"{hashtags}"
            )

            from telethon.tl.types import KeyboardButtonInline, KeyboardButtonRow

            await self.tg_client.send_file(
                entity='me',
                file=video_path,
                caption=caption,
                buttons=[
                    KeyboardButtonRow(
                        KeyboardButtonInline("✅ Approve", data=f"approve_{listing['listing_id']}"),
                        KeyboardButtonInline("❌ Discard", data=f"discard_{listing['listing_id']}")
                    )
                ],
                parse_mode='markdown'
            )
            logger.info(f"Sent video for {listing['listing_id']} with approval buttons")
            return True

        except Exception as e:
            logger.error(f"Error sending video with approval: {e}")
            return False

    async def process_listing(self, listing: Dict) -> Optional[Dict]:
        """Process a single listing through the pipeline."""
        listing_id = self.id_generator.next_id()
        listing['listing_id'] = listing_id

        logger.info(f"Processing listing {listing_id} from {listing['source']}")

        old_temp_id = listing.get('temp_id', f"TEMP_{random.randint(100000, 999999)}")
        new_dir = f'/tmp/car_images/{listing_id}'
        old_dir = f'/tmp/car_images/{old_temp_id}'

        if os.path.exists(old_dir):
            os.rename(old_dir, new_dir)
            listing['image_paths'] = [
                path.replace(old_dir, new_dir) for path in listing.get('image_paths', [])
            ]

        # Write to Google Sheets
        self.sheets_writer.append_to_inventory(listing)

        # Generate video
        price_etb = listing.get('price_etb', 0)
        image_paths = listing.get('image_paths', [])

        if not image_paths:
            logger.warning(f"No images for {listing_id}, skipping video")
            return listing

        video_path = f'/tmp/videos/{listing_id}.mp4'
        os.makedirs('/tmp/videos', exist_ok=True)

        video_result = self.video_maker.create_video(image_paths, price_etb, listing_id, video_path)

        if video_result:
            await self.send_video_with_approval(video_path, listing)
            try:
                os.remove(video_path)
            except:
                pass

        return listing

    async def run(self, telegram_limit: int = 30, jiji_limit: int = 30):
        """Run the complete pipeline."""
        logger.info("Starting Delala pipeline (simplified)")
        await self.init_telegram()

        all_listings = []

        if os.getenv('TG_CHANNELS_TO_SCRAPE'):
            logger.info("Scraping Telegram channels...")
            tg_scraper = TelegramCarScraper()
            await tg_scraper.connect()
            try:
                tg_listings = await tg_scraper.scrape_all_channels(limit_per_channel=telegram_limit)
                logger.info(f"Scraped {len(tg_listings)} listings from Telegram")
                all_listings.extend(tg_listings)
            finally:
                await tg_scraper.disconnect()

        logger.info("Scraping Jiji Ethiopia...")
        jiji_scraper = JijiCarScraper()
        await jiji_scraper.start()
        try:
            jiji_listings = await jiji_scraper.scrape_category(max_listings=jiji_limit)
            logger.info(f"Scraped {len(jiji_listings)} listings from Jiji")
            all_listings.extend(jiji_listings)
        finally:
            await jiji_scraper.stop()

        logger.info(f"Total listings scraped: {len(all_listings)}")

        processed = 0
        for listing in all_listings:
            try:
                await self.process_listing(listing)
                processed += 1
            except Exception as e:
                logger.error(f"Error processing listing: {e}")

        logger.info(f"Pipeline complete. Processed {processed}/{len(all_listings)} listings")
        await self.close_telegram()


async def main():
    """Main entry point."""
    orchestrator = DelalaOrchestrator()
    await orchestrator.run(telegram_limit=30, jiji_limit=30)


if __name__ == '__main__':
    asyncio.run(main())
