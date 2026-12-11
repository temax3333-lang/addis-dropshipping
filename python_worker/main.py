"""
Delala Main Orchestrator
Coordinates scraping, n8n webhook integration, video generation, and Telegram delivery.
"""

import os
import sys
import asyncio
import logging
import json
import random
import string
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
import httpx
from telethon import TelegramClient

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


class DelalaOrchestrator:
    """Main orchestrator for the Delala pipeline."""

    def __init__(self):
        """Initialize the orchestrator."""
        self.n8n_webhook = os.getenv('N8N_INGEST_WEBHOOK')
        self.tg_api_id = int(os.getenv('TG_API_ID'))
        self.tg_api_hash = os.getenv('TG_API_HASH')
        self.tg_phone = os.getenv('TG_PHONE')
        self.tg_my_user_id = int(os.getenv('TG_MY_USER_ID', '0'))

        self.id_generator = ListingIdGenerator(
            start=int(os.getenv('LISTING_ID_START', '1'))
        )

        self.video_maker = VideoMaker()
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

    async def send_to_n8n(self, listing: Dict) -> bool:
        """
        Send scraped listing to n8n webhook.

        Args:
            listing: Listing data dictionary

        Returns:
            True if successful, False otherwise
        """
        if not self.n8n_webhook:
            logger.warning("N8N webhook URL not configured. Skipping webhook send.")
            return False

        try:
            # Prepare payload
            payload = {
                'listing_id': listing['listing_id'],
                'source': listing['source'],
                'raw_text': listing['raw_text'],
                'image_urls': listing.get('image_urls', []),
                'seller_phone': listing.get('seller_phone'),
                'post_url': listing.get('post_url', listing.get('listing_url', '')),
                'scraped_at': listing['scraped_at'],
                # Add parsed fields if available
                'price_etb': listing.get('price_etb'),
                'year': listing.get('year'),
                'make': listing.get('make'),
                'model': listing.get('model'),
                'location': listing.get('location'),
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(self.n8n_webhook, json=payload)
                response.raise_for_status()
                logger.info(f"Sent listing {listing['listing_id']} to n8n webhook")
                return True

        except Exception as e:
            logger.error(f"Error sending to n8n webhook: {e}")
            return False

    async def send_video_to_telegram(self, video_path: str, listing_id: str, hashtags: str) -> bool:
        """
        Send video to Telegram Saved Messages.

        Args:
            video_path: Path to the video file
            listing_id: Listing ID
            hashtags: Hashtags string

        Returns:
            True if successful, False otherwise
        """
        if not self.tg_client or not await self.tg_client.is_user_authorized():
            logger.warning("Telegram client not available. Video not sent.")
            return False

        try:
            # Send video to Saved Messages (user's own chat)
            caption = f"{listing_id}\n\n{hashtags}"
            await self.tg_client.send_file(
                entity='me',  # Saved Messages
                file=video_path,
                caption=caption,
                parse_message_types=['video']
            )
            logger.info(f"Sent video for {listing_id} to Telegram Saved Messages")
            return True

        except Exception as e:
            logger.error(f"Error sending video to Telegram: {e}")
            return False

    async def process_listing(self, listing: Dict) -> Optional[Dict]:
        """
        Process a single listing through the pipeline.

        Args:
            listing: Raw listing data from scraper

        Returns:
            Processed listing data or None if failed
        """
        # Generate Listing ID
        listing_id = self.id_generator.next_id()
        listing['listing_id'] = listing_id

        logger.info(f"Processing listing {listing_id} from {listing['source']}")

        # Rename image directory with real listing ID
        old_temp_id = listing.get('temp_id', f"TEMP_{random.randint(100000, 999999)}")
        new_dir = f'/tmp/car_images/{listing_id}'
        old_dir = f'/tmp/car_images/{old_temp_id}'

        if os.path.exists(old_dir):
            os.rename(old_dir, new_dir)
            # Update image paths
            listing['image_paths'] = [
                path.replace(old_dir, new_dir) for path in listing.get('image_paths', [])
            ]

        # Send to n8n webhook
        await self.send_to_n8n(listing)

        # Generate video
        price_etb = listing.get('price_etb', 0)
        if not price_etb:
            logger.warning(f"No price for {listing_id}, using 0")
            price_etb = 0

        image_paths = listing.get('image_paths', [])
        if not image_paths:
            logger.warning(f"No images for {listing_id}, skipping video generation")
            return listing

        video_path = f'/tmp/videos/{listing_id}.mp4'
        os.makedirs('/tmp/videos', exist_ok=True)

        video_result = self.video_maker.create_video(
            image_paths,
            price_etb,
            listing_id,
            video_path
        )

        if video_result:
            # Generate hashtags
            make = listing.get('make', 'Car')
            model = listing.get('model', '')
            hashtags = self.video_maker.generate_hashtags(make, model)

            # Send to Telegram
            await self.send_video_to_telegram(video_path, listing_id, hashtags)

            # Clean up video file
            try:
                os.remove(video_path)
            except:
                pass

        return listing

    async def run(self, telegram_limit: int = 30, jiji_limit: int = 30):
        """
        Run the complete pipeline.

        Args:
            telegram_limit: Max listings to scrape from Telegram
            jiji_limit: Max listings to scrape from Jiji
        """
        logger.info("Starting Delala pipeline")

        # Initialize Telegram client for sending
        await self.init_telegram()

        all_listings = []

        # Scrape Telegram channels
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

        # Scrape Jiji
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

        # Process each listing
        processed = 0
        for listing in all_listings:
            try:
                await self.process_listing(listing)
                processed += 1
            except Exception as e:
                logger.error(f"Error processing listing: {e}")

        logger.info(f"Pipeline complete. Processed {processed}/{len(all_listings)} listings")

        # Close Telegram client
        await self.close_telegram()


async def main():
    """Main entry point."""
    orchestrator = DelalaOrchestrator()
    await orchestrator.run(telegram_limit=30, jiji_limit=30)


if __name__ == '__main__':
    asyncio.run(main())
