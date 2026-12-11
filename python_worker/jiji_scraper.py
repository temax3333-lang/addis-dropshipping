"""
Jiji Ethiopia Car Listings Scraper
Scrapes car listings from Jiji Ethiopia (Addis Ababa) using Playwright.
Extracts car details, prices, and images.
"""

import os
import re
import logging
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
from playwright.async_api import async_playwright
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO'))
logger = logging.getLogger(__name__)


class JijiCarScraper:
    """Scrapes car listings from Jiji Ethiopia."""

    # Target vehicles - prioritize EVs and popular Toyotas
    TARGET_MAKES = ['toyota', 'byd', 'volkswagen', 'vw', 'hyundai', 'kia', 'nissan', 'mitsubishi']

    # Base URL
    BASE_URL = os.getenv('JIJI_BASE_URL', 'https://jiji.com.et')
    ADDIS_ABABA_URL = os.getenv('JIJI_ADDIS_ABABA_CARS_URL', 'https://jiji.com.et/cars/addis-ababa')

    def __init__(self):
        """Initialize the scraper."""
        self.playwright = None
        self.browser = None
        self.page = None

    async def start(self):
        """Start the browser."""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=True)
        self.page = await self.browser.new_page()

    async def stop(self):
        """Stop the browser."""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    def _extract_price(self, text: str) -> Optional[int]:
        """Extract price in ETB from text."""
        # Jiji formats prices like "Br 2,650,000" or "2,650,000"
        patterns = [
            r'[\s,]?([\d,]+)\s*Br',
            r'[\s,]?([\d,]+)\s*ETB',
            r'^([\d,]+)$',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                price_str = match.group(1).replace(',', '')
                try:
                    return int(price_str)
                except ValueError:
                    continue
        return None

    def _extract_phone(self, text: str) -> Optional[str]:
        """Extract phone number from text."""
        patterns = [
            r'\+251\d{9}',
            r'09\d{8}',
            r'251\d{9}',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                phone = match.group()
                if phone.startswith('09'):
                    phone = '+251' + phone[1:]
                elif phone.startswith('251') and not phone.startswith('+'):
                    phone = '+' + phone
                return phone
        return None

    def _normalize_make(self, text: str) -> Optional[str]:
        """Normalize car make from text."""
        text_lower = text.lower()
        for make in self.TARGET_MAKES:
            if make in text_lower:
                if make == 'vw':
                    return 'Volkswagen'
                return make.capitalize()
        return None

    async def _download_image(self, url: str, listing_id: str, index: int) -> Optional[str]:
        """Download an image and return local path."""
        try:
            os.makedirs(f'/tmp/car_images/{listing_id}', exist_ok=True)
            file_path = f'/tmp/car_images/{listing_id}/jiji_{index}.jpg'

            # Use the page to download the image
            response = await self.page.goto(url)
            if response and response.ok:
                with open(file_path, 'wb') as f:
                    f.write(await response.body())
                return file_path
        except Exception as e:
            logger.error(f"Error downloading image {url}: {e}")
        return None

    async def scrape_listing_page(self, listing_url: str) -> Optional[Dict]:
        """
        Scrape a single listing page.

        Args:
            listing_url: URL of the listing page

        Returns:
            Dict containing listing data or None if failed
        """
        try:
            await self.page.goto(listing_url, wait_until='networkidle')
            await self.page.wait_for_timeout(1000)  # Additional wait for dynamic content

            # Extract basic info
            title = await self.page.locator('h1').first.text_content() or ''
            price_text = await self.page.locator('[class*="price"], [data-testid="price"]').first.text_content() or ''
            price = self._extract_price(price_text)

            # Extract description
            description = ''
            desc_selector = await self.page.locator('[class*="description"], [data-testid="description"]').first
            if desc_selector:
                description = await desc_selector.text_content() or ''

            # Extract specifications
            specs = {}
            spec_items = await self.page.locator('[class*="attribute"], [class*="spec"]').all()
            for item in spec_items:
                text = await item.text_content() or ''
                if ':' in text:
                    key, value = text.split(':', 1)
                    specs[key.strip().lower()] = value.strip()

            # Extract year
            year = None
            for key in ['year', 'model year', 'አመት']:
                if key in specs:
                    year_match = re.search(r'\d{4}', specs[key])
                    if year_match:
                        year = int(year_match.group())
                        break

            # Extract make
            make = self._normalize_make(title + ' ' + description)

            # Extract model (simplified - take first word after make if present)
            model = None
            if make and make.lower() in title.lower():
                model_part = title.lower().replace(make.lower(), '').strip()
                if model_part:
                    model = model_part.split()[0].capitalize() if model_part.split() else None

            # Extract phone from description or seller info
            phone = self._extract_phone(description)
            if not phone:
                seller_text = await self.page.locator('[class*="seller"], [class*="phone"]').first.text_content() or ''
                phone = self._extract_phone(seller_text)

            # Extract images
            image_urls = []
            image_elements = await self.page.locator('img[class*="gallery"], img[class*="thumb"]').all()
            for img in image_elements[:5]:  # Max 5 images
                src = await img.get_attribute('src')
                if src and not src.startswith('data:'):
                    image_urls.append(src)

            # Extract location
            location = 'Addis Ababa'  # Default since we're filtering by Addis Ababa
            location_elem = await self.page.locator('[class*="location"], [class*="address"]').first
            if location_elem:
                loc_text = await location_elem.text_content() or ''
                if loc_text:
                    location = loc_text.strip()

            # Generate temp ID
            temp_id = f"TEMP_{hash(listing_url) % 1000000}"

            # Download images
            image_paths = []
            for i, url in enumerate(image_urls):
                path = await self._download_image(url, temp_id, i)
                if path:
                    image_paths.append(path)

            if image_paths:  # Only return if we have images
                return {
                    'source': 'jiji',
                    'listing_url': listing_url,
                    'raw_text': f"{title}\n{description}",
                    'seller_phone': phone,
                    'price_etb': price,
                    'year': year,
                    'make': make,
                    'model': model,
                    'location': location,
                    'image_paths': image_paths,
                    'image_urls': image_urls,
                    'scraped_at': datetime.now().isoformat()
                }

        except Exception as e:
            logger.error(f"Error scraping listing {listing_url}: {e}")

        return None

    async def scrape_category(self, max_listings: int = 30) -> List[Dict]:
        """
        Scrape car listings from the Addis Ababa category page.

        Args:
            max_listings: Maximum number of listings to scrape

        Returns:
            List of scraped listings
        """
        listings = []

        try:
            await self.page.goto(self.ADDIS_ABABA_URL, wait_until='networkidle')
            await self.page.wait_for_timeout(2000)

            # Get listing links
            listing_links = []
            link_elements = await self.page.locator('a[href*="/cars/"]').all()

            for elem in link_elements[:max_listings * 2]:  # Get more than needed in case of duplicates
                href = await elem.get_attribute('href')
                if href and '/cars/' in href:
                    full_url = href if href.startswith('http') else self.BASE_URL + href
                    if full_url not in listing_links:
                        listing_links.append(full_url)
                        if len(listing_links) >= max_listings:
                            break

            logger.info(f"Found {len(listing_links)} listing links")

            # Scrape each listing
            for url in listing_links[:max_listings]:
                listing = await self.scrape_listing_page(url)
                if listing:
                    listings.append(listing)
                    logger.info(f"Scraped: {listing['make']} {listing['model']} - {listing['price_etb']} ETB")

        except Exception as e:
            logger.error(f"Error scraping category: {e}")

        return listings


async def main():
    """Test the scraper."""
    scraper = JijiCarScraper()
    await scraper.start()

    try:
        listings = await scraper.scrape_category(max_listings=10)
        logger.info(f"Scraped {len(listings)} listings")
        for listing in listings[:3]:
            logger.info(f"Listing: {listing['make']} {listing['model']} - {listing['price_etb']} ETB")
    finally:
        await scraper.stop()


if __name__ == '__main__':
    asyncio.run(main())
