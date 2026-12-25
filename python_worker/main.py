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
import re
import subprocess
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
from storage import NeonStorage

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
        self.processed_tab = os.getenv('GOOGLE_SHEET_PROCESSED_TAB', 'Processed')
        self.service_account_info = None

        # Load service account
        sa_base64 = os.getenv('GOOGLE_SERVICE_ACCOUNT_BASE64')
        if sa_base64:
            try:
                import base64
                self.service_account_info = json.loads(base64.b64decode(sa_base64))
            except Exception as e:
                logger.warning(f"Failed to load Google Sheets credentials: {e}")
                self.service_account_info = None
        elif os.getenv('GOOGLE_SERVICE_ACCOUNT_PATH'):
            try:
                with open(os.getenv('GOOGLE_SERVICE_ACCOUNT_PATH'), 'r') as f:
                    self.service_account_info = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load Google Sheets from path: {e}")
                self.service_account_info = None

        if self.service_account_info:
            try:
                credentials = service_account.Credentials.from_service_account_info(
                    self.service_account_info,
                    scopes=['https://www.googleapis.com/auth/spreadsheets']
                )
                self.service = build('sheets', 'v4', credentials=credentials)
            except Exception as e:
                logger.warning(f"Failed to initialize Google Sheets service: {e}")
                self.service = None
        else:
            logger.warning("No Google Sheets credentials configured")
            self.service = None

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

    def _ensure_processed_tab(self):
        """Create the Processed tab if it doesn't exist."""
        try:
            sheet_meta = self.service.spreadsheets().get(
                spreadsheetId=self.sheet_id
            ).execute()
            titles = [s['properties']['title'] for s in sheet_meta.get('sheets', [])]
            if self.processed_tab not in titles:
                self.service.spreadsheets().batchUpdate(
                    spreadsheetId=self.sheet_id,
                    body={'requests': [{'addSheet': {'properties': {'title': self.processed_tab}}}]}
                ).execute()
                logger.info(f"Created '{self.processed_tab}' tab")
        except Exception as e:
            logger.error(f"Error ensuring processed tab: {e}")

    def load_processed_keys(self) -> set:
        """Load all processed dedup keys from the Processed tab."""
        if not self.service:
            return set()
        try:
            self._ensure_processed_tab()
            result = self.service.spreadsheets().values().get(
                spreadsheetId=self.sheet_id,
                range=f"{self.processed_tab}!A:A"
            ).execute()
            values = result.get('values', [])
            return {row[0] for row in values if row}
        except Exception as e:
            logger.error(f"Error loading processed keys: {e}")
            return set()

    def get_max_listing_num(self) -> int:
        """Return the highest #AD number already used in the Inventory tab."""
        if not self.service:
            return 0
        try:
            result = self.service.spreadsheets().values().get(
                spreadsheetId=self.sheet_id,
                range=f"{self.inventory_tab}!A:A"
            ).execute()
            highest = 0
            for row in result.get('values', []):
                if row:
                    m = re.search(r'AD(\d+)', str(row[0]))
                    if m:
                        highest = max(highest, int(m.group(1)))
            return highest
        except Exception as e:
            logger.error(f"Error reading max listing ID: {e}")
            return 0

    def mark_processed(self, key: str) -> bool:
        """Append a dedup key to the Processed tab."""
        if not self.service:
            return False
        try:
            self.service.spreadsheets().values().append(
                spreadsheetId=self.sheet_id,
                range=f"{self.processed_tab}!A:A",
                valueInputOption="USER_ENTERED",
                body={'values': [[key]]}
            ).execute()
            return True
        except Exception as e:
            logger.error(f"Error marking processed key: {e}")
            return False


class DelalaOrchestrator:
    """Main orchestrator for the Delala pipeline (simplified)."""

    def __init__(self):
        """Initialize the orchestrator."""
        self.tg_api_id = int(os.getenv('TG_API_ID'))
        self.tg_api_hash = os.getenv('TG_API_HASH')
        self.tg_bot_token = os.getenv('TG_BOT_TOKEN')
        self.tg_owner_id = int(os.getenv('TG_OWNER_ID', '0'))
        self.session_string = os.getenv('TG_SESSION_STRING')

        # Initialize Telegram client
        from telethon import TelegramClient
        from telethon.sessions import StringSession
        if self.session_string:
            self.tg_client = TelegramClient(StringSession(self.session_string), self.tg_api_id, self.tg_api_hash)
        else:
            self.tg_client = None

        self.id_generator = ListingIdGenerator(
            start=int(os.getenv('LISTING_ID_START', '1'))
        )

        self.video_maker = VideoMaker()
        self.sheets_writer = GoogleSheetsWriter()
        self.storage = NeonStorage()
        from buffer_poster import BufferPoster
        self.buffer_poster = BufferPoster()

    async def send_video_with_approval(self, video_path: str, listing: Dict) -> bool:
        """Send video to Telegram with inline approval buttons using personal account."""
        if not self.tg_client:
            logger.warning("Telegram client not configured. Video not sent.")
            return False

        try:
            make = listing.get('make', '')
            model = listing.get('model', '')
            car_name = f"{make} {model}".strip() or 'Car'
            hashtags = self.video_maker.generate_hashtags(make, model)
            price_line = f"Price: {(listing.get('price_etb') or 0):,} ETB\n" if listing.get('price_etb') else ""
            caption = (
                f"🚗 New Car Listing\n\n"
                f"ID: {listing['listing_id']}\n"
                f"Car: {car_name} ({listing.get('year') or 2020})\n"
                f"{price_line}"
                f"Location: {listing.get('location', 'Addis Ababa')}\n\n"
                f"{hashtags}"
            )

            # Post to configured channel, fallback to Saved Messages
            destination = os.getenv('TG_POST_CHANNEL', '').strip() or 'me'
            await self.tg_client.send_file(
                destination,
                video_path,
                caption=caption
            )

            logger.info(f"Sent video for {listing['listing_id']} to {destination}")
            return True

        except Exception as e:
            logger.error(f"Error sending video: {e}")
            return False

    def _build_tiktok_caption(self, listing: Dict) -> tuple:
        """Build (caption, hashtags) for TikTok/Buffer posts."""
        make = listing.get('make', '')
        model = listing.get('model', '')
        car_name = f"{make} {model}".strip() or 'Car'
        # Cap at 5 hashtags (Buffer/TikTok limit); lead with car-specific tag
        all_tags = self.video_maker.generate_hashtags(make, model).split()
        car_tags = [t for t in all_tags if 'Ethiopia' in t or (make and make.lower() in t.lower())]
        base_tags = [t for t in all_tags if t not in car_tags]
        hashtags = ' '.join((car_tags + base_tags)[:5])
        price = listing.get('price_etb') or 0
        price_tag = f"{price:,} ETB" if price else "Price in comments"
        # Lead with price — it's the hook that stops the scroll
        # ID goes on line 2 — visible without expanding "more" on TikTok
        caption = (
            f"🚗 {price_tag} — {car_name} ({listing.get('year') or 2020})\n"
            f"{listing.get('listing_id', '')} 📍 {listing.get('location', 'Addis Ababa')}\n"
            f"💬 Comment {listing.get('listing_id', '')} for full specs — is this a fair price in Addis? 👇\n\n"
            f"{hashtags}"
        )
        return caption, hashtags

    async def _generate_voiceover(self, listing: Dict, listing_id: str) -> Optional[str]:
        """Generate a short TTS voiceover via edge-tts (free, no API key).
        Amharic by default for the local audience; VOICEOVER_LANG=en for English.
        Returns path to mp3 or None on any failure (video still renders)."""
        if os.getenv('VOICEOVER_ENABLED', 'true').lower() != 'true':
            return None
        try:
            import edge_tts
        except ImportError:
            logger.warning("edge-tts not installed — skipping voiceover")
            return None

        make = listing.get('make', '')
        model = listing.get('model', '')
        car_name = f"{make} {model}".strip() or 'car'
        year = listing.get('year') or 0
        price = listing.get('price_etb') or 0
        safe_id = listing_id.replace('#', '')
        path = f'/tmp/vo_{safe_id}.mp3'

        if os.getenv('VOICEOVER_LANG', 'am').lower() == 'en':
            voice = os.getenv('VOICEOVER_VOICE', 'en-US-AndrewNeural')
            price_txt = f"{price:,} Birr" if price else 'a great price'
            script = (f"Just listed in Addis Ababa! A {year or 'clean'} {car_name} "
                      f"at {price_txt}. Comment below for full details!")
        else:
            voice = os.getenv('VOICEOVER_VOICE', 'am-ET-AmehaNeural')
            price_txt = f"{price:,}" if price else 'ምርጥ'
            script = (f"አዲስ አበባ! {year or ''} {car_name} ለ {price_txt} ብር ቀርቧል። "
                      f"ሙሉ ዝርዝሩን ለማየት ኮሜንት ላይ ይጻፉ!")

        try:
            await edge_tts.Communicate(script, voice).save(path)
            logger.info(f"Voiceover generated ({voice}): {script[:60]}...")
            return path
        except Exception as e:
            logger.warning(f"Voiceover generation failed: {e}")
            return None

    def _build_growth_caption(self) -> str:
        """Simple organic caption for stock-footage growth posts — no price, no CTA."""
        captions = [
            "🚗 Addis Ababa traffic never sleeps",
            "POV: car spotting in Ethiopia",
            "The roads of Addis 🏙️",
            "Car culture in Ethiopia hits different",
            "Weekend drive vibes 🚗💨",
            "Addis Ababa, we outside",
            "Smooth rides only",
            "Ethiopian roads, Ethiopian cars",
            "That new car smell never fades",
            "CarTok Ethiopia 🇪🇹",
        ]
        return random.choice(captions) + "\n\n#CarTok #Ethiopia #AddisAbaba #CarCommunity #FYP"

    def _make_growth_overlay(self, text: str) -> str:
        """Render a transparent PNG text card for ffmpeg overlay (first 3s hook)."""
        from PIL import Image, ImageDraw, ImageFont
        text = text.split('\n')[0].encode('ascii', 'ignore').decode().strip(' .')
        img = Image.new('RGBA', (1080, 320), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 64)
        except Exception:
            font = ImageFont.load_default()
        words, lines, cur = text.split(), [], ''
        for w in words:
            cand = (cur + ' ' + w).strip()
            if d.textlength(cand, font=font) > 940 and cur:
                lines.append(cur); cur = w
            else:
                cur = cand
        if cur:
            lines.append(cur)
        heights = [d.textbbox((0, 0), ln, font=font)[3] - d.textbbox((0, 0), ln, font=font)[1] for ln in lines[:2]]
        total_h = sum(heights) + 18 * (len(lines[:2]) - 1) + 48
        d.rounded_rectangle([40, 20, 1040, 20 + total_h], radius=24, fill=(0, 0, 0, 170))
        y = 44
        for ln in lines[:2]:
            bb = d.textbbox((0, 0), ln, font=font)
            tw = bb[2] - bb[0]
            d.text(((1080 - tw) / 2, y), ln, font=font, fill=(255, 255, 255, 255))
            y += bb[3] - bb[1] + 18
        path = f'/tmp/growth_overlay_{random.randint(100000, 999999)}.png'
        img.save(path)
        return path

    def send_to_make_webhook(self, listing: Dict, video_url: str) -> bool:
        """Send listing data and video URL to Make.com webhook for TikTok posting."""
        webhook_url = os.getenv('MAKE_WEBHOOK_URL')
        if not webhook_url:
            logger.warning("Make.com webhook URL not configured. Skipping webhook.")
            return False

        try:
            make = listing.get('make', 'Car')
            model = listing.get('model', '')
            caption, hashtags = self._build_tiktok_caption(listing)

            payload = {
                'listing_id': listing['listing_id'],
                'make': make,
                'model': model,
                'year': listing.get('year') or 2020,
                'price_etb': listing.get('price_etb') or 0,
                'location': listing.get('location', 'Addis Ababa'),
                'video_url': video_url,
                'caption': caption,
                'hashtags': hashtags,
                'source': listing.get('source', 'telegram')
            }

            response = httpx.post(webhook_url, json=payload, timeout=30)
            response.raise_for_status()

            logger.info(f"Sent webhook to Make.com for {listing['listing_id']}")
            return True

        except Exception as e:
            logger.error(f"Error sending webhook to Make.com: {e}")
            return False

    async def process_listing(self, listing: Dict) -> Optional[Dict]:
        """Process a single listing through the pipeline."""
        listing_id = self.id_generator.next_id()
        listing['listing_id'] = listing_id

        logger.info(f"Processing listing {listing_id} from {listing['source']}")

        old_temp_id = listing.get('temp_id', f"TEMP_{random.randint(100000, 999999)}")
        new_dir = f'/tmp/car_images/{listing_id}'
        old_dir = f'/tmp/car_images/{old_temp_id}'

        if listing.get('media_type') == 'video' and listing.get('video_path'):
            return await self._process_video_listing(listing, listing_id)

        if os.path.exists(old_dir):
            os.rename(old_dir, new_dir)
            listing['image_paths'] = [
                path.replace(old_dir, new_dir) for path in listing.get('image_paths', [])
            ]

        # Write to Google Sheets
        self.sheets_writer.append_to_inventory(listing)

        # Generate video
        price_etb = listing.get('price_etb') or 0
        image_paths = listing.get('image_paths', [])

        if not image_paths:
            logger.warning(f"No images for {listing_id}, skipping video")
            return listing

        # Use filename without special characters for Telegram
        safe_id = listing_id.replace('#', '')
        video_path = f'/tmp/videos/{safe_id}.mp4'
        os.makedirs('/tmp/videos', exist_ok=True)

        vo_path = await self._generate_voiceover(listing, listing_id)
        video_result = self.video_maker.create_video(
            image_paths,
            price_etb,
            listing_id,
            video_path,
            make=listing.get('make', ''),
            model=listing.get('model', ''),
            year=listing.get('year') or 0,
            voiceover_path=vo_path
        )
        if vo_path:
            try:
                os.remove(vo_path)
            except Exception:
                pass

        if video_result:
            # Upload to Neon Object Storage
            storage_key = f"{safe_id}.mp4"
            video_url = self.storage.upload_video(video_path, storage_key)

            # Send to Telegram Saved Messages
            listing['_video_sent'] = await self.send_video_with_approval(video_path, listing)

            # Send webhook to Make.com for TikTok posting (opt-in)
            if video_url and os.getenv('ENABLE_MAKE_WEBHOOK', 'false').lower() == 'true':
                self.send_to_make_webhook(listing, video_url)

            # Schedule to TikTok via Buffer (auto if BUFFER_API_KEY set)
            if video_url and self.buffer_poster.enabled:
                caption, _ = self._build_tiktok_caption(listing)
                await self.buffer_poster.schedule_video(video_url, caption, listing_id)

            try:
                os.remove(video_path)
            except:
                pass

        return listing

    async def _process_video_listing(self, listing: Dict, listing_id: str, growth: bool = False) -> Dict:
        """Process a raw video: trim/normalize, upload, post. growth=True skips
        Sheets inventory + TG channel and uses an organic caption."""
        if not growth:
            self.sheets_writer.append_to_inventory(listing)

        safe_id = listing_id.replace('#', '')
        source_path = listing['video_path']
        trimmed_path = f'/tmp/videos/{safe_id}.mp4'
        os.makedirs('/tmp/videos', exist_ok=True)

        # Probe audio stream + duration (ffprobe failure -> treat as silent)
        trim = float(os.getenv('VIDEO_TRIM_SECONDS', '15'))
        try:
            probe = subprocess.run(
                ['ffprobe', '-v', 'error', '-print_format', 'json',
                 '-show_format', '-show_streams', source_path],
                capture_output=True, text=True, timeout=60
            )
            info = json.loads(probe.stdout or '{}')
            has_audio = any(s.get('codec_type') == 'audio' for s in info.get('streams', []))
            dur = min(float(info.get('format', {}).get('duration') or trim), trim)
        except Exception:
            has_audio, dur = False, trim

        music_dir = Path(__file__).parent / 'assets' / 'trending_audio'
        music_track = None
        if not has_audio and music_dir.is_dir():
            tracks = sorted(music_dir.glob('*.mp3'))
            if tracks:
                music_track = tracks[random.randrange(len(tracks))]

        # Inputs: source video (trimmed) + optional music bed + optional text overlay
        cmd = ['ffmpeg', '-y', '-i', source_path, '-t', str(trim)]
        music_idx = overlay_idx = None
        if music_track:
            music_idx = 1
            cmd += ['-stream_loop', '-1', '-i', str(music_track)]
        overlay_path = listing.get('overlay_path')
        if overlay_path:
            overlay_idx = 2 if music_track else 1
            cmd += ['-loop', '1', '-i', overlay_path]

        vbase = ('fps=30,scale=1080:1920:force_original_aspect_ratio=decrease,'
                 'pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black')
        fade_st = max(dur - 1.5, 0)

        if overlay_path:
            # Growth edit: hook text first 3s + gold progress bar + music bed
            fc = [
                f"[0:v]{vbase}[v0]",
                f"[v0][{overlay_idx}:v]overlay=(W-w)/2:1300:enable='lt(t,3)'[v1]",
                f"[v1]drawbox=x=0:y=ih-14:w='iw*min(t\\,{dur:.2f})/{dur:.2f}':h=14:color=0xFFD700:t=fill[vout]",
            ]
            maps = ['[vout]']
            if music_track:
                fc.append(f"[{music_idx}:a]volume=0.3,afade=t=out:st={fade_st:.2f}:d=1.5[a]")
                maps.append('[a]')
            elif has_audio:
                maps.append('0:a?')
            cmd += ['-filter_complex', ';'.join(fc)]
            for m in maps:
                cmd += ['-map', m]
            cmd += ['-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-shortest']
            cmd += ['-c:a', 'aac', '-b:a', '128k'] if (has_audio or music_track) else ['-an']
        elif has_audio:
            cmd += ['-vf', vbase, '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
                    '-c:a', 'aac', '-b:a', '128k']
        elif music_track:
            cmd += [
                '-vf', vbase, '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
                '-filter_complex',
                f'[{music_idx}:a]volume=0.3,afade=t=out:st={fade_st:.2f}:d=1.5[a]',
                '-map', '0:v', '-map', '[a]',
                '-c:a', 'aac', '-b:a', '128k', '-shortest'
            ]
        else:
            cmd += ['-vf', vbase, '-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-an']
        cmd += ['-t', f'{dur:.2f}', '-movflags', '+faststart', trimmed_path]

        logger.info(f"Trimming video for {listing_id}: has_audio={has_audio} dur={dur:.1f}s")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error(f"ffmpeg failed for {listing_id}: {result.stderr[-500:]}")
            return listing

        # Upload to Neon Object Storage
        storage_key = f"{safe_id}.mp4"
        video_url = self.storage.upload_video(trimmed_path, storage_key)

        # Send to Telegram channel (real listings only — stock clips stay off-channel)
        if not growth:
            listing['_video_sent'] = await self.send_video_with_approval(trimmed_path, listing)

        # Schedule to TikTok via Buffer
        if video_url and self.buffer_poster.enabled:
            caption = (listing.get('_growth_caption') if growth
                       else self._build_tiktok_caption(listing)[0])
            if not caption:
                caption = self._build_growth_caption()
            await self.buffer_poster.schedule_video(video_url, caption, listing_id)

        if os.getenv('ENABLE_MAKE_WEBHOOK', 'false').lower() == 'true' and video_url:
            self.send_to_make_webhook(listing, video_url)

        try:
            os.remove(trimmed_path)
            os.remove(source_path)
            if listing.get('overlay_path'):
                os.remove(listing['overlay_path'])
        except Exception:
            pass

        return listing

    async def _generate_growth_posts(self, count: int):
        """Create `count` organic growth posts from royalty-free stock footage
        (Mixkit, free license). These build reach; ad posts convert it."""
        urls_file = Path(__file__).parent / 'assets' / 'stock_footage' / 'urls.txt'
        if not urls_file.exists():
            return
        urls = [u.strip() for u in urls_file.read_text().splitlines() if u.strip()]
        if not urls:
            return

        # Sample without replacement — never repeat a clip within a run
        picked = random.sample(urls, min(count, len(urls)))
        for url in picked:
            try:
                async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
                    resp = await client.get(url)
                    resp.raise_for_status()
                tmp_path = f'/tmp/stock_clip_{random.randint(100000, 999999)}.mp4'
                with open(tmp_path, 'wb') as f:
                    f.write(resp.content)

                listing_id = self.id_generator.next_id()
                caption = self._build_growth_caption()
                listing = {
                    'source': 'stock',
                    'media_type': 'video',
                    'video_path': tmp_path,
                    'overlay_path': self._make_growth_overlay(caption),
                    '_growth_caption': caption,
                    'make': '', 'model': '', 'year': 0,
                    'location': 'Addis Ababa',
                }
                await self._process_video_listing(listing, listing_id, growth=True)
                logger.info(f"Growth post {listing_id} scheduled from {url.rsplit('/', 1)[-1]}")
            except Exception as e:
                logger.error(f"Error generating growth post: {e}")

    @staticmethod
    def _text_dedup_key(listing: Dict) -> Optional[str]:
        """Hash of normalized post text — catches the same listing reposted
        across multiple channels (different message_ids, same content)."""
        import hashlib
        text = listing.get('raw_text') or ''
        norm = re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', '', text.lower())).strip()[:500]
        return 'txt:' + hashlib.md5(norm.encode()).hexdigest() if len(norm) > 20 else None

    @staticmethod
    def _dedup_key(listing: Dict) -> Optional[str]:
        """Stable dedup key: telegram uses channel+message_id, jiji uses post_url."""
        if listing.get('source') == 'telegram' and listing.get('channel') and listing.get('message_id'):
            return f"tg:{listing['channel']}:{listing['message_id']}"
        return listing.get('post_url') or None

    async def run(self, telegram_limit: int = 30, jiji_limit: int = 30):
        """Run the complete pipeline."""
        logger.info("Starting Delala pipeline (simplified)")

        # Connect Telegram client for sending videos
        if self.tg_client:
            await self.tg_client.connect()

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

        # Jiji geo-blocks foreign/datacenter IPs (GitHub Actions) — opt-in only
        if os.getenv('JIJI_ENABLED', 'false').lower() == 'true':
            logger.info("Scraping Jiji Ethiopia...")
            jiji_scraper = JijiCarScraper()
            await jiji_scraper.start()
            try:
                jiji_listings = await jiji_scraper.scrape_category(max_listings=jiji_limit)
                logger.info(f"Scraped {len(jiji_listings)} listings from Jiji")
                all_listings.extend(jiji_listings)
            finally:
                await jiji_scraper.stop()
        else:
            logger.info("Jiji scraping disabled (JIJI_ENABLED != true)")

        logger.info(f"Total listings scraped: {len(all_listings)}")

        # Resume listing IDs from the highest #AD already in the sheet
        max_num = self.sheets_writer.get_max_listing_num()
        env_start = int(os.getenv('LISTING_ID_START', '1'))
        if max_num >= env_start:
            self.id_generator.current = max_num + 1
            logger.info(f"Resuming listing IDs from #{self.id_generator.current:04d}")

        # Deduplicate: skip listings already processed in previous runs
        processed_keys = self.sheets_writer.load_processed_keys()
        new_listings = []
        seen_text_keys = set()
        for listing in all_listings:
            key = self._dedup_key(listing)
            tkey = self._text_dedup_key(listing)
            if (key and key in processed_keys) or (tkey and (tkey in processed_keys or tkey in seen_text_keys)):
                continue
            if tkey:
                seen_text_keys.add(tkey)
            new_listings.append((listing, key, tkey))
        logger.info(f"After dedup: {len(new_listings)} new listings ({len(all_listings) - len(new_listings)} already processed)")

        # Priority: new cars first (recent model year), used cars fill remaining slots
        new_car_min_year = int(os.getenv('NEW_CAR_MIN_YEAR', '2024'))
        new_car_listings = [x for x in new_listings if (x[0].get('year') or 0) >= new_car_min_year]
        used_car_listings = [x for x in new_listings if (x[0].get('year') or 0) < new_car_min_year]
        if new_car_listings:
            logger.info(f"New-car priority: {len(new_car_listings)} new cars (year >= {new_car_min_year}), {len(used_car_listings)} used")
            new_listings = new_car_listings + used_car_listings
        else:
            logger.info(f"No new cars this run — posting {len(used_car_listings)} used cars")

        processed = 0
        sent_count = 0
        for listing, key, tkey in new_listings:
            try:
                await self.process_listing(listing)
                if key:
                    self.sheets_writer.mark_processed(key)
                if tkey:
                    self.sheets_writer.mark_processed(tkey)
                processed += 1
                if listing.get('_video_sent'):
                    sent_count += 1
            except Exception as e:
                logger.error(f"Error processing listing: {e}")

        # Organic growth posts from stock footage (Mixkit) — builds reach for the ads
        growth_count = int(os.getenv('GROWTH_POSTS_PER_RUN', '5'))
        if growth_count > 0:
            logger.info(f"Generating {growth_count} stock-footage growth posts")
            await self._generate_growth_posts(growth_count)

        # Personal reminder in Saved Messages when new videos are ready
        if sent_count > 0 and self.tg_client:
            try:
                dest = os.getenv('TG_POST_CHANNEL', '').strip() or 'Saved Messages'
                reminder = (
                    f"🚗 *{sent_count} new car videos* posted to {dest}!\n\n"
                    f"⏰ TikTok peak window — write your caption and cross-post "
                    f"your top picks to *TikTok*."
                )
                await self.tg_client.send_message('me', reminder, parse_mode='md')
                logger.info(f"Sent reminder to Saved Messages ({sent_count} videos)")
            except Exception as e:
                logger.error(f"Error sending reminder: {e}")

        # Disconnect Telegram client
        if self.tg_client:
            await self.tg_client.disconnect()

        logger.info(f"Pipeline complete. Processed {processed}/{len(all_listings)} listings")


async def main():
    """Main entry point."""
    orchestrator = DelalaOrchestrator()
    await orchestrator.run(telegram_limit=30, jiji_limit=30)


if __name__ == '__main__':
    asyncio.run(main())
