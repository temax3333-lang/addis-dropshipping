"""
Jiji Ethiopia Car Listings Scraper
Uses Jiji's internal JSON API (/api_web/v1/listing) instead of HTML scraping.
Returns structured listing data including price, images, and region.
"""

import os
import re
import logging
import asyncio
from typing import List, Dict, Optional
from datetime import datetime

import httpx
from PIL import Image
from io import BytesIO
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO'))
logger = logging.getLogger(__name__)

USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/120.0.0.0 Safari/537.36'
)


class JijiCarScraper:
    """Scrapes car listings from Jiji Ethiopia via the internal listing API."""

    TARGET_MAKES = ['toyota', 'byd', 'volkswagen', 'vw', 'hyundai', 'kia', 'nissan', 'mitsubishi']
    MAKE_DISPLAY = {
        'toyota': 'Toyota', 'byd': 'BYD', 'volkswagen': 'Volkswagen', 'vw': 'Volkswagen',
        'hyundai': 'Hyundai', 'kia': 'Kia', 'nissan': 'Nissan', 'mitsubishi': 'Mitsubishi',
    }

    BASE_URL = os.getenv('JIJI_BASE_URL', 'https://jiji.com.et')
    LISTING_API = f"{BASE_URL}/api_web/v1/listing"
    # 'vehicles' slug covers all vehicle categories; we filter to cars below
    CATEGORY_SLUG = os.getenv('JIJI_CATEGORY_SLUG', 'vehicles')
    TARGET_REGION = os.getenv('JIJI_REGION', 'Addis Ababa')
    MAX_IMAGES = 5
    MAX_PAGES = 10  # safety cap: 20 ads/page

    def __init__(self):
        self.client = httpx.AsyncClient(
            headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'},
            timeout=30,
            follow_redirects=True,
        )

    async def start(self):
        """Kept for interface compatibility — httpx client is ready in __init__."""

    async def stop(self):
        """Close the HTTP client."""
        await self.client.aclose()

    # ------------------------------------------------------------------
    # Parsing helpers
    # ------------------------------------------------------------------

    def _extract_price(self, text: str) -> Optional[int]:
        patterns = [
            r'[\s,]?([\d,]+)\s*Br',
            r'[\s,]?([\d,]+)\s*ETB',
            r'^([\d,]+)$',
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    return int(match.group(1).replace(',', ''))
                except ValueError:
                    continue
        return None

    def _extract_year(self, *texts: str) -> Optional[int]:
        for text in texts:
            if not text:
                continue
            match = re.search(r'\b(19[9]\d|20[0-2]\d)\b', text)
            if match:
                return int(match.group(1))
        return None

    def _parse_details(self, details: str) -> Dict[str, str]:
        """Parse 'Make:X\\nModel:Y\\nYear: Z' style details into a dict."""
        result = {}
        for line in (details or '').split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                result[key.strip().lower()] = value.strip()
        return result

    def _extract_make_model(self, advert: Dict) -> tuple:
        """Extract (make, model) from details block, falling back to title."""
        details = self._parse_details(advert.get('details', ''))
        make = (details.get('make') or '').strip()
        model = (details.get('model') or '').strip()

        # Normalize messy makes like "BYD plug-In Hybrid" -> "BYD"
        normalized = self._normalize_make(make)
        if normalized:
            make = normalized
        elif not make:
            make = self._normalize_make(advert.get('title', '') + ' ' + advert.get('details', ''))
        if make and not model:
            # try title: "Toyota Hilux Revo ... 2021" -> model words between make and year
            title = advert.get('title', '')
            rest = re.sub(re.escape(make), '', title, flags=re.IGNORECASE)
            rest = re.sub(r'\b(19[9]\d|20[0-2]\d)\b.*$', '', rest).strip()
            rest = re.sub(r'\b(gray|grey|white|black|silver|red|blue|brown|beige|gold|green)\b.*$', '', rest, flags=re.IGNORECASE).strip()
            if rest:
                model = rest.split()[0].capitalize()
        return make or None, model or None

    def _normalize_make(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        for make in self.TARGET_MAKES:
            if make in text_lower:
                return self.MAKE_DISPLAY[make]
        return None

    def _attrs_dict(self, advert: Dict) -> Dict[str, any]:
        return {a['name'].lower(): a.get('value') for a in advert.get('attrs', []) if a.get('name')}

    def _canonical_url(self, advert: Dict) -> str:
        """Build a stable canonical URL from region/slug/guid for dedup."""
        guid = advert.get('guid', '')
        region_slug = advert.get('region_slug', '')
        slug = advert.get('slug', '')
        if guid:
            return f"{self.BASE_URL}/{region_slug}/cars/{slug}-{guid}.html"
        url = advert.get('url', '')
        path = url.split('?')[0]
        return f"{self.BASE_URL}{path}"

    # ------------------------------------------------------------------
    # Image download (webp -> jpg via Pillow)
    # ------------------------------------------------------------------

    async def _download_image(self, url: str, listing_id: str, index: int) -> Optional[str]:
        try:
            os.makedirs(f'/tmp/car_images/{listing_id}', exist_ok=True)
            file_path = f'/tmp/car_images/{listing_id}/jiji_{index}.jpg'

            resp = await self.client.get(url)
            resp.raise_for_status()

            img = Image.open(BytesIO(resp.content))
            if img.mode != 'RGB':
                img = img.convert('RGB')
            img.save(file_path, 'JPEG', quality=90)
            return file_path
        except Exception as e:
            logger.error(f"Error downloading image {url}: {e}")
        return None

    # ------------------------------------------------------------------
    # Listing conversion
    # ------------------------------------------------------------------

    def _advert_to_listing(self, advert: Dict, temp_id: str, image_paths: List[str]) -> Optional[Dict]:
        if not image_paths:
            return None

        details = self._parse_details(advert.get('details', ''))
        attrs = self._attrs_dict(advert)
        make, model = self._extract_make_model(advert)

        price = None
        price_obj = advert.get('price_obj') or {}
        if isinstance(price_obj.get('value'), (int, float)):
            price = int(price_obj['value'])
        if price is None:
            price = self._extract_price(advert.get('price_title', ''))

        year = self._extract_year(
            details.get('year', ''),
            advert.get('title', ''),
            advert.get('details', '')
        )

        mileage = attrs.get('mileage')
        transmission = attrs.get('transmission')

        return {
            'source': 'jiji',
            'listing_url': self._canonical_url(advert),
            'post_url': self._canonical_url(advert),
            'temp_id': temp_id,
            'raw_text': f"{advert.get('title', '')}\n{advert.get('details', '')}",
            'seller_phone': None,
            'price_etb': price,
            'year': year,
            'make': make,
            'model': model,
            'mileage_km': mileage if isinstance(mileage, (int, float)) else 0,
            'transmission': transmission or 'Unknown',
            'location': advert.get('region_item_text') or advert.get('region', self.TARGET_REGION),
            'image_paths': image_paths,
            'image_urls': [img['url'] for img in advert.get('images', [])[:self.MAX_IMAGES]],
            'scraped_at': datetime.now().isoformat(),
        }

    # ------------------------------------------------------------------
    # Public API (same interface as before)
    # ------------------------------------------------------------------

    async def _fetch_page(self, page: int) -> Optional[Dict]:
        try:
            resp = await self.client.get(
                self.LISTING_API,
                params={
                    'slug': self.CATEGORY_SLUG,
                    'init_page': 'true',
                    'page': page,
                    'webp': 'true',
                    'sort': 'new',
                },
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Error fetching Jiji API page {page}: {e}")
            return None

    async def scrape_category(self, max_listings: int = 30) -> List[Dict]:
        """
        Scrape newest car listings in the target region via the JSON API.

        Args:
            max_listings: Maximum number of listings to return

        Returns:
            List of scraped listings compatible with the pipeline
        """
        listings = []
        page = 1

        while len(listings) < max_listings and page <= self.MAX_PAGES:
            data = await self._fetch_page(page)
            if not data:
                break

            adverts = (data.get('adverts_list') or {}).get('adverts') or []
            if not adverts:
                break

            for advert in adverts:
                # Only cars in the target region
                if advert.get('category_slug') != 'cars':
                    continue
                if self.TARGET_REGION.lower() not in (advert.get('region_parent_name') or '').lower():
                    continue

                guid = advert.get('guid', '')
                temp_id = f"TEMP_JIJI_{guid}" if guid else f"TEMP_JIJI_{advert.get('id', page)}"

                image_urls = [img['url'] for img in advert.get('images', [])[:self.MAX_IMAGES]]
                image_paths = []
                for i, url in enumerate(image_urls):
                    path = await self._download_image(url, temp_id, i)
                    if path:
                        image_paths.append(path)

                listing = self._advert_to_listing(advert, temp_id, image_paths)
                if listing:
                    listings.append(listing)
                    logger.info(
                        f"Scraped: {listing['make']} {listing['model']} - "
                        f"{listing['price_etb']} ETB ({len(image_paths)} imgs)"
                    )
                    if len(listings) >= max_listings:
                        break

            page += 1

        logger.info(f"Jiji API scrape complete: {len(listings)} listings")
        return listings


async def main():
    """Test the scraper."""
    scraper = JijiCarScraper()
    await scraper.start()
    try:
        listings = await scraper.scrape_category(max_listings=5)
        logger.info(f"Scraped {len(listings)} listings")
        for listing in listings[:3]:
            logger.info(f"Listing: {listing['make']} {listing['model']} - {listing['price_etb']} ETB")
    finally:
        await scraper.stop()


if __name__ == '__main__':
    asyncio.run(main())
