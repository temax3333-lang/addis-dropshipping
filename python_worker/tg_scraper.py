"""
Telegram Channel Car Listings Scraper
Scrapes car listings from specified Telegram channels in Addis Ababa, Ethiopia.
Uses Telethon to extract text, images, and seller information.
"""

import os
import re
import logging
from typing import List, Dict, Optional, AsyncGenerator
from datetime import datetime
from telethon import TelegramClient, types
from telethon.sessions import StringSession
from telethon.tl.functions.messages import GetHistoryRequest
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO'))
logger = logging.getLogger(__name__)


class TelegramCarScraper:
    """Scrapes car listings from Telegram channels."""

    # Strong car-specific keywords — at least one must match.
    # Generic commerce words (price, phone, battery...) are excluded so
    # phone/camera/electronics ads don't pass the filter.
    CAR_KEYWORDS = [
        'car', 'cars', 'መኪና', 'toyota', 'ቶዮታ', 'byd', 'ቢይዲ',
        'vw', 'volkswagen', 'ቮልክስዋገን', 'vitz', 'ቪትዝ', 'yaris', 'ያሪስ',
        'corolla', 'ኮሮላ', 'camry', 'ካምሪ', 'land cruiser', 'landcruiser',
        'prado', 'ፕራዶ', 'hilux', 'ሂሉክስ', 'hiace', 'ሃይስ', 'seagull',
        'bz4x', 'id.4', 'ኤሌክትሪክ መኪና', 'electric car',
        'ኪራይ', 'ሽሪክ', 'ዳሽቦርድ', 'steering', 'gear', 'ግሪ',
        'odometer', 'ኦዶሜትር', 'ብርሃን ወደፊት', 'headlight',
        'mechanic', 'መካኒክ', 'garage', 'ጋራጅ', 'plated', 'plate no',
        'ሞዴል', 'model year', 'second hand', 'used car', 'new car',
        'automatic transmission', 'manual transmission', 'benz', 'ቤንዝ',
        'bmw', 'ሜርሴድስ', 'mercedes', 'honda', 'ሆንዳ', 'nissan', 'ኒሳን',
        'መልካም ሁኔታ', 'second hand car', 'የተጠቀመ', 'brand new car',
    ]

    # Phone number patterns (Ethiopia: +251, 0911, 0922, etc.)
    PHONE_PATTERNS = [
        r'\+251\d{9}',  # +251911123456
        r'09\d{8}',     # 0911123456
        r'251\d{9}',    # 251911123456
    ]

    def __init__(self):
        """Initialize the Telegram client."""
        self.api_id = int(os.getenv('TG_API_ID'))
        self.api_hash = os.getenv('TG_API_HASH')
        self.session_string = os.getenv('TG_SESSION_STRING')
        self.channels = os.getenv('TG_CHANNELS_TO_SCRAPE', '').split(',')
        self.channels = [ch.strip() for ch in self.channels if ch.strip()]

        if self.session_string:
            logger.info("Using session string for authentication")
            self.client = TelegramClient(StringSession(self.session_string), self.api_id, self.api_hash)
        else:
            logger.warning("No session string found, using phone authentication")
            self.client = TelegramClient('tg_session', self.api_id, self.api_hash)

    async def connect(self) -> None:
        """Connect to Telegram."""
        await self.client.connect()
        if not await self.client.is_user_authorized():
            logger.error("Telegram client not authorized after connection")

    async def disconnect(self) -> None:
        """Disconnect from Telegram."""
        await self.client.disconnect()

    def _is_car_listing(self, text: str) -> bool:
        """Check if message is likely a car listing — needs a car-specific keyword."""
        text_lower = text.lower()
        for kw in self.CAR_KEYWORDS:
            kw_lower = kw.lower()
            # Word-boundary match for latin keywords; substring for Amharic
            if all(ord(c) < 128 for c in kw_lower):
                if re.search(r'\b' + re.escape(kw_lower) + r'\b', text_lower):
                    return True
            elif kw_lower in text_lower:
                return True
        return False

    def _extract_phone(self, text: str) -> Optional[str]:
        """Extract phone number from text."""
        for pattern in self.PHONE_PATTERNS:
            match = re.search(pattern, text)
            if match:
                phone = match.group()
                # Normalize to +251 format
                if phone.startswith('09'):
                    phone = '+251' + phone[1:]
                elif phone.startswith('251') and not phone.startswith('+'):
                    phone = '+' + phone
                return phone
        return None

    def _extract_price(self, text: str) -> Optional[int]:
        """Extract price in ETB from text."""
        # Look for patterns like "2,650,000 ETB", "2650000 birr", "ዋጋ 2.6 ሚሊዮን"
        patterns = [
            r'([\d,]+\.?\d*)\s*(?:etb|birr|ብር)',
            r'([\d,]+\.?\d*)\s*ዋጋ',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                price_str = match.group(1).replace(',', '').replace('.', '')
                try:
                    return int(price_str)
                except ValueError:
                    continue
        return None

    def _extract_year(self, text: str) -> Optional[int]:
        """Extract car year from text."""
        # Look for 4-digit years between 1990 and current year + 1
        current_year = datetime.now().year + 1
        match = re.search(r'\b(19[9]\d|20[0-2]\d)\b', text)
        if match:
            year = int(match.group(1))
            if 1990 <= year <= current_year:
                return year
        return None

    def _extract_images(self, message: types.Message) -> List[str]:
        """Extract image URLs from message."""
        images = []
        if message.media and isinstance(message.media, (types.MessageMediaPhoto, types.MessageMediaDocument)):
            # For simplicity, we'll download and get file paths
            # In production, you might want to get the file URL directly
            pass
        return images

    async def _download_media(self, message: types.Message, listing_id: str) -> List[str]:
        """Download media from message and return local file paths."""
        image_paths = []
        if not message.media:
            return image_paths

        try:
            # Create directory for this listing
            os.makedirs(f'/tmp/car_images/{listing_id}', exist_ok=True)

            if message.grouped_id:
                # Part of an album - get all messages in the group
                async for msg in self.client.iter_messages(
                    entity=message.chat_id,
                    min_id=message.id - 10,
                    max_id=message.id + 10
                ):
                    if msg.grouped_id == message.grouped_id and msg.media:
                        file_path = await self.client.download_media(
                            msg.media,
                            file=f'/tmp/car_images/{listing_id}/{msg.id}.jpg'
                        )
                        if file_path:
                            image_paths.append(file_path)
            else:
                # Single image
                file_path = await self.client.download_media(
                    message.media,
                    file=f'/tmp/car_images/{listing_id}/{message.id}.jpg'
                )
                if file_path:
                    image_paths.append(file_path)

        except Exception as e:
            logger.error(f"Error downloading media: {e}")

        return image_paths

    async def scrape_channel(self, channel_username: str, limit: int = 50) -> AsyncGenerator[Dict, None]:
        """
        Scrape car listings from a Telegram channel.

        Args:
            channel_username: Channel username (without @)
            limit: Maximum number of messages to check

        Yields:
            Dict containing listing data
        """
        try:
            entity = await self.client.get_entity(channel_username)
            logger.info(f"Scraping channel: {channel_username}")

            messages = await self.client(GetHistoryRequest(
                peer=entity,
                limit=limit,
                offset_date=None,
                offset_id=0,
                max_id=0,
                min_id=0,
                add_offset=0,
                hash=0
            ))

            for message in messages.messages:
                if not message.message:
                    continue

                # Skip video posts — we only want photo listings
                if isinstance(message.media, types.MessageMediaDocument):
                    doc = message.media.document
                    mime = getattr(doc, 'mime_type', '') or ''
                    if mime.startswith('video') or any(
                        getattr(attr, 'class_name', '') == 'DocumentAttributeVideo'
                        for attr in getattr(doc, 'attributes', [])
                    ):
                        continue

                text = message.message

                # Check if this looks like a car listing
                if not self._is_car_listing(text):
                    continue

                # Extract data
                phone = self._extract_phone(text)
                price = self._extract_price(text)
                year = self._extract_year(text)

                # Generate temporary listing ID (will be replaced by main.py)
                temp_id = f"TEMP_{message.id}"

                # Download images
                image_paths = await self._download_media(message, temp_id)

                if image_paths:  # Only yield if there are images
                    yield {
                        'source': 'telegram',
                        'channel': channel_username,
                        'message_id': message.id,
                        'post_url': f"https://t.me/{channel_username}/{message.id}",
                        'raw_text': text,
                        'seller_phone': phone,
                        'price_etb': price,
                        'year': year,
                        'image_paths': image_paths,
                        'scraped_at': datetime.now().isoformat()
                    }

        except Exception as e:
            logger.error(f"Error scraping channel {channel_username}: {e}")

    async def scrape_all_channels(self, limit_per_channel: int = 50) -> List[Dict]:
        """
        Scrape all configured channels.

        Args:
            limit_per_channel: Maximum messages to check per channel

        Returns:
            List of all scraped listings
        """
        all_listings = []
        for channel in self.channels:
            async for listing in self.scrape_channel(channel, limit_per_channel):
                all_listings.append(listing)
        return all_listings


async def main():
    """Test the scraper."""
    scraper = TelegramCarScraper()
    await scraper.connect()

    try:
        listings = await scraper.scrape_all_channels(limit_per_channel=20)
        logger.info(f"Scraped {len(listings)} listings")
        for listing in listings[:3]:
            logger.info(f"Listing: {listing['post_url']} - {len(listing['image_paths'])} images")
    finally:
        await scraper.disconnect()


if __name__ == '__main__':
    import asyncio
    asyncio.run(main())
