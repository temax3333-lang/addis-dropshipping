"""
Video Generator for TikTok Car Listings
Creates 9:16 (1080x1920) vertical slideshow videos with:
- Blurred background fill
- Top badge (VERIFIED DEAL • ADDIS ABABA)
- ETB price banner
- Listing ID (#ADxxxx)
"""

import os
import logging
import subprocess
from typing import List, Optional
from PIL import Image, ImageDraw, ImageFont
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=os.getenv('LOG_LEVEL', 'INFO'))
logger = logging.getLogger(__name__)


class VideoMaker:
    """Generates vertical slideshow videos for TikTok."""

    # Video dimensions (9:16 vertical)
    WIDTH = int(os.getenv('VIDEO_WIDTH', '1080'))
    HEIGHT = int(os.getenv('VIDEO_HEIGHT', '1920'))

    # Configuration
    SLIDE_DURATION = float(os.getenv('VIDEO_SLIDE_DURATION', '1.6'))
    BADGE_TEXT = os.getenv('VIDEO_BADGE_TEXT', 'VERIFIED DEAL • ADDIS ABABA')
    HOOK_TEXT = os.getenv('VIDEO_HOOK_TEXT')  # if unset, rotate templates per video
    CTA_TEXT = os.getenv('VIDEO_CTA_TEXT') or 'Comment the ID below for full details'
    FFMPEG_PRESET = os.getenv('FFMPEG_PRESET', 'medium')
    FFMPEG_CRF = int(os.getenv('FFMPEG_CRF', '23'))

    # Colors
    BADGE_BG_COLOR = (30, 30, 30)  # Dark gray
    BADGE_TEXT_COLOR = (255, 255, 255)  # White
    PRICE_BG_COLOR = (0, 150, 136)  # Teal
    PRICE_TEXT_COLOR = (255, 255, 255)  # White
    ID_TEXT_COLOR = (255, 255, 255)  # White

    def __init__(self):
        """Initialize the video maker."""
        self.temp_dir = '/tmp/video_frames'
        os.makedirs(self.temp_dir, exist_ok=True)

    # Amharic comment-bait hooks rotated across videos (Ethiopian TikTok tactic)
    COMMENT_HOOKS = [
        ('ይህ ዋጋ ተመጣጣኝ ነው ወይስ ተወዷል? ሀሳባችሁን ጻፉ 👇',
         'Fair price or overpriced? Comment below 👇'),
        ('በዚህ ብር ቪትዝ (Vitz) ይሻላል ወይስ ኤሌክትሪክ መኪና? ጻፉ አስተያየትዎን 👇',
         'Vitz or EV at this price? Share your take 👇'),
        ('ስንት ኪሎሜትር ነው? ባንክ ብድር አለው? ጥያቄዎችን በኮመንት ይጻፉ 👇',
         'How many km? Bank loan available? Ask below 👇'),
        ('ይህ መኪና ለእርስዎ ይሰማማል ወይስ አይደለም? ሀሳብ ይስጡ 👇',
         'Is this car right for you? Tell us 👇'),
        ('ጥሩ ዋጋ ነው ብለው ያምናሉ? ወይስ ተመጣጣኝ አይደለም? 👇',
         'Good deal or not? Vote in comments 👇'),
        ('ለአዲስ አበባ ይህ መኪና ለምን ተስማሚቷል? ምክንያትዎን ጻፉ 👇',
         'Why is this car perfect for Addis? Tell us 👇'),
        ('ታዲያ ሌላ ተመሳሳይ መኪና ካለ ይልቅ ይህን ይምረጡ? ለምን? 👇',
         'Would you pick this over a similar car? Why? 👇'),
        ('ይህን መኪና ለመግዛት ምን ያህል ገንዘብ ያስፈልገዋል? ያስሉን 👇',
         'How much would you pay for this car? 👇'),
        ('እውነት ንገሩን: ባንክ ብድር ወይስ ካሽ? እውነተኛ አስተያየት ብቻ 👇',
         'Honest answer: loan or cash? Real opinions only 👇'),
        ('ይህ የሚታየው መኪና እውነት ላይ እንዴት ነው? ኮሜንት ላይ ይጻፉ 👇',
         'How does this car look in real life? Comment 👇'),
        ('ለልጅ ቤተሰብ ይሰማማል ወይስ ለወጣት? ያስሩን 👇',
         'Family car or young driver pick? Tell us 👇'),
        ('ይህን ዋጋ ለማየት ዝግጁ ነዎት? ወይስ ገና ለመረዳት ትችላላችሁ? 👇',
         'Ready to see this price or still browsing? 👇'),
        ('ምን አይነት ነው ብለው ያስባሉ? ትክክለኛውን መኪና በኮሜንት ይጻፉ 👇',
         'What car do you think this is? Guess below 👇'),
        ('ይህ መኪና ስንት ዓመት አለው? ምን ያህል ኪሎ ሄዷል? ጥያቄ ጻፉ 👇',
         'How old is it? How many km? Ask away 👇'),
        ('ታዲያ አንተ ስንት ብር ለማከፈል ዝግጁ ነህ? ኮሜንት ላይ ያስሩን 👇',
         'How much would YOU pay? Comment your number 👇'),
    ]

    ETHIOPIC_FONT_PATHS = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts', 'NotoSansEthiopic-Regular.ttf'),
        '/usr/share/fonts/truetype/noto/NotoSansEthiopic-Bold.ttf',
        '/usr/share/fonts/truetype/noto/NotoSansEthiopic-Regular.ttf',
        '/usr/share/fonts/opentype/noto/NotoSansEthiopic-Bold.otf',
        '/usr/share/fonts/truetype/abyssinica/AbyssinicaSIL-Regular.ttf',
    ]

    def _get_font(self, size: int, ethiopic: bool = False) -> ImageFont.FreeTypeFont:
        """Get a font with specified size. Set ethiopic=True for Amharic text."""
        try:
            if ethiopic:
                for path in self.ETHIOPIC_FONT_PATHS:
                    if os.path.exists(path):
                        return ImageFont.truetype(path, size)
            font_paths = [
                '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
                '/usr/share/fonts/truetype/freefont/FreeSansBold.ttf',
                '/System/Library/Fonts/Helvetica.ttc',  # macOS
            ]
            for path in font_paths:
                if os.path.exists(path):
                    return ImageFont.truetype(path, size)
        except Exception:
            pass
        # Fallback to default
        return ImageFont.load_default()

    def _needs_ethiopic(self, text: str) -> bool:
        """Check if text contains Ethiopic (Amharic) characters."""
        return any('\u1200' <= c <= '\u137f' for c in text)

    def _create_blurred_background(self, image_path: str) -> Image.Image:
        """Create a blurred version of the image for background."""
        try:
            img = Image.open(image_path)
            # Resize to cover canvas
            img_ratio = img.width / img.height
            canvas_ratio = self.WIDTH / self.HEIGHT

            if img_ratio > canvas_ratio:
                # Image is wider - scale by height
                new_height = self.HEIGHT
                new_width = int(new_height * img_ratio)
            else:
                # Image is taller - scale by width
                new_width = self.WIDTH
                new_height = int(new_width / img_ratio)

            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # Center crop
            left = (new_width - self.WIDTH) // 2
            top = (new_height - self.HEIGHT) // 2
            img = img.crop((left, top, left + self.WIDTH, top + self.HEIGHT))

            # Apply blur
            img = img.filter(ImageFilter.GaussianBlur(radius=20))

            return img
        except Exception as e:
            logger.error(f"Error creating blurred background: {e}")
            # Return solid dark background as fallback
            return Image.new('RGB', (self.WIDTH, self.HEIGHT), (20, 20, 20))

    def _add_badge(self, img: Image.Image) -> Image.Image:
        """Add the top badge to the image."""
        draw = ImageDraw.Draw(img)
        font = self._get_font(36)

        # Badge dimensions
        badge_height = 80
        badge_y = 20

        # Draw badge background
        draw.rectangle(
            [(20, badge_y), (self.WIDTH - 20, badge_y + badge_height)],
            fill=self.BADGE_BG_COLOR,
            outline=(255, 255, 255),
            width=2
        )

        # Draw badge text
        text_bbox = draw.textbbox((0, 0), self.BADGE_TEXT, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_x = (self.WIDTH - text_width) // 2
        text_y = badge_y + (badge_height - (text_bbox[3] - text_bbox[1])) // 2

        draw.text((text_x, text_y), self.BADGE_TEXT, font=font, fill=self.BADGE_TEXT_COLOR)

        return img

    def _add_price_banner(self, img: Image.Image, price_etb: int) -> Image.Image:
        """Add the price banner at the bottom."""
        draw = ImageDraw.Draw(img)
        font = self._get_font(52)

        # Format price
        price_text = f"{price_etb:,} ETB"

        # Banner dimensions
        banner_height = 100
        banner_y = self.HEIGHT - banner_height - 20

        # Draw banner background
        draw.rectangle(
            [(20, banner_y), (self.WIDTH - 20, banner_y + banner_height)],
            fill=self.PRICE_BG_COLOR,
            outline=(255, 255, 255),
            width=2
        )

        # Draw price text
        text_bbox = draw.textbbox((0, 0), price_text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_x = (self.WIDTH - text_width) // 2
        text_y = banner_y + (banner_height - (text_bbox[3] - text_bbox[1])) // 2

        draw.text((text_x, text_y), price_text, font=font, fill=self.PRICE_TEXT_COLOR)

        return img

    def _add_listing_id(self, img: Image.Image, listing_id: str) -> Image.Image:
        """Add the listing ID overlay."""
        draw = ImageDraw.Draw(img)
        font = self._get_font(32)

        # Position - right side, middle
        id_text = listing_id
        text_bbox = draw.textbbox((0, 0), id_text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]

        x = self.WIDTH - text_width - 30
        y = (self.HEIGHT - text_height) // 2

        # Draw semi-transparent background
        from PIL import ImageColor
        overlay = Image.new('RGBA', (text_width + 20, text_height + 20), (0, 0, 0, 180))
        img.paste(overlay, (x - 10, y - 10), overlay)

        # Draw text
        draw.text((x, y), id_text, font=font, fill=self.ID_TEXT_COLOR)

        return img

    def _add_title_hook(self, img: Image.Image, title_text: str) -> Image.Image:
        """Add bold title text (car name + price) on the first frame."""
        draw = ImageDraw.Draw(img)
        font = self._get_font(64, ethiopic=self._needs_ethiopic(title_text))

        # Draw semi-transparent band behind title
        band_height = 160
        band_y = 120
        draw.rectangle(
            [(20, band_y), (self.WIDTH - 20, band_y + band_height)],
            fill=(0, 0, 0, 200)
        )

        # Word-wrap title into up to 2 lines
        words = title_text.split()
        lines = []
        current = ''
        for word in words:
            candidate = f"{current} {word}".strip()
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if bbox[2] - bbox[0] > self.WIDTH - 80 and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        lines = lines[:2]

        total_h = len(lines) * 75
        start_y = band_y + (band_height - total_h) // 2
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font)
            tw = bbox[2] - bbox[0]
            tx = (self.WIDTH - tw) // 2
            ty = start_y + i * 75
            draw.text((tx, ty), line, font=font, fill=(255, 255, 0))  # Yellow for visibility

        return img

    def _add_hook_banner(self, img: Image.Image, text: str) -> Image.Image:
        """Add a bold curiosity-hook banner above the price banner (first ~3s)."""
        draw = ImageDraw.Draw(img)
        font = self._get_font(52)

        band_height = 110
        band_y = self.HEIGHT - band_height - 140  # just above price banner

        # Measure wrapped text (up to 2 lines)
        words = text.split()
        lines, current = [], ''
        for word in words:
            candidate = f"{current} {word}".strip()
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if bbox[2] - bbox[0] > self.WIDTH - 80 and current:
                lines.append(current); current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        lines = lines[:2]

        total_h = len(lines) * 60
        band_h = max(band_height, total_h + 30)
        band_y = self.HEIGHT - band_h - 140

        draw.rectangle(
            [(20, band_y), (self.WIDTH - 20, band_y + band_h)],
            fill=(255, 0, 0), outline=(255, 255, 0), width=3
        )
        start_y = band_y + (band_h - total_h) // 2
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font)
            tx = (self.WIDTH - (bbox[2] - bbox[0])) // 2
            draw.text((tx, start_y + i * 60), line, font=font, fill=(255, 255, 255))
        return img

    def _add_end_cta(self, img: Image.Image, listing_id: str) -> Image.Image:
        """Add end-card CTA on the last slide — no seller info."""
        draw = ImageDraw.Draw(img)
        font = self._get_font(44)

        text = f"{self.CTA_TEXT}  {listing_id}"
        words = text.split()
        lines, current = [], ''
        for word in words:
            candidate = f"{current} {word}".strip()
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if bbox[2] - bbox[0] > self.WIDTH - 80 and current:
                lines.append(current); current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        lines = lines[:2]

        total_h = len(lines) * 55
        band_h = total_h + 40
        band_y = self.HEIGHT - band_h - 160  # above price banner area

        draw.rectangle(
            [(20, band_y), (self.WIDTH - 20, band_y + band_h)],
            fill=(0, 0, 0, 210), outline=(0, 229, 255), width=2
        )
        start_y = band_y + (band_h - total_h) // 2
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font)
            tx = (self.WIDTH - (bbox[2] - bbox[0])) // 2
            draw.text((tx, start_y + i * 55), line, font=font, fill=(255, 255, 255))
        return img

    # Rotating curiosity-hook templates (one picked per video)
    HOOK_TEMPLATES = [
        '👀 {year} {car} just listed in Addis Ababa',
        '⚡ {price} ETB for this {car}? Would YOU pay it?',
        '🚗 Clean {car} spotted in Addis!',
        '📊 Price check: {year} {car}',
    ]

    def _pick_hook(self, make: str, model: str, price_etb: int, year: int) -> str:
        """Pick a rotating hook template; env override wins."""
        if self.HOOK_TEXT:
            return self.HOOK_TEXT
        import random
        car = f'{make} {model}'.strip() or 'car'
        price = f'{price_etb:,}' if price_etb else '???'
        year_s = str(year) if year else 'New'
        return random.choice(self.HOOK_TEMPLATES).format(car=car, price=price, year=year_s)

    def get_comment_hook(self, listing_id: str) -> tuple:
        """Pick a random Amharic+English comment-bait hook per listing."""
        import random
        return random.choice(self.COMMENT_HOOKS)

    def _create_end_card(self, listing_id: str, make: str, model: str, comment_hook: Optional[tuple] = None) -> Optional[str]:
        """Create a final text card with a comment-bait question (Amharic + English)."""
        try:
            img = Image.new('RGB', (self.WIDTH, self.HEIGHT), (15, 15, 25))
            draw = ImageDraw.Draw(img)

            # Brand line
            brand_font = self._get_font(72)
            brand_text = 'Sheger Mekina'
            bbox = draw.textbbox((0, 0), brand_text, font=brand_font)
            tx = (self.WIDTH - (bbox[2] - bbox[0])) // 2
            draw.text((tx, 500), brand_text, font=brand_font, fill=(0, 229, 255))

            # Car summary
            summary_font = self._get_font(52)
            summary = f'{make} {model}'
            bbox = draw.textbbox((0, 0), summary, font=summary_font)
            tx = (self.WIDTH - (bbox[2] - bbox[0])) // 2
            draw.text((tx, 640), summary, font=summary_font, fill=(255, 255, 255))

            # Comment-bait question (Amharic) - provided hook or random fallback
            amharic_q, english_q = comment_hook or self.get_comment_hook(listing_id)
            q_font = self._get_font(56, ethiopic=True)
            question = amharic_q
            # Word-wrap Amharic question
            words = question.split()
            lines = []
            current = ''
            for word in words:
                candidate = f"{current} {word}".strip()
                bbox = draw.textbbox((0, 0), candidate, font=q_font)
                if bbox[2] - bbox[0] > self.WIDTH - 120 and current:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            if current:
                lines.append(current)

            y = 850
            for line in lines[:4]:
                bbox = draw.textbbox((0, 0), line, font=q_font)
                tx = (self.WIDTH - (bbox[2] - bbox[0])) // 2
                draw.text((tx, y), line, font=q_font, fill=(255, 255, 255))
                y += 80

            # English subtext
            en_font = self._get_font(40)
            en_text = english_q
            bbox = draw.textbbox((0, 0), en_text, font=en_font)
            tx = (self.WIDTH - (bbox[2] - bbox[0])) // 2
            draw.text((tx, y + 60), en_text, font=en_font, fill=(180, 180, 180))

            # Listing ID
            id_font = self._get_font(36)
            id_bbox = draw.textbbox((0, 0), listing_id, font=id_font)
            tx = (self.WIDTH - (id_bbox[2] - id_bbox[0])) // 2
            draw.text((tx, 1600), listing_id, font=id_font, fill=(255, 255, 255))

            frame_path = os.path.join(self.temp_dir, 'frame_end.jpg')
            img.save(frame_path, quality=95)
            return frame_path

        except Exception as e:
            logger.error(f"Error creating end card: {e}")
            return None

    def _create_slide(
        self,
        image_path: str,
        price_etb: int,
        listing_id: str,
        index: int,
        title_text: Optional[str] = None,
        hook_text: Optional[str] = None,
        cta: bool = False
    ) -> str:
        """Create a single slide frame."""
        try:
            # Create blurred background
            bg = self._create_blurred_background(image_path)

            # Load and center the main image
            main_img = Image.open(image_path)

            # Calculate main image size (80% of canvas)
            main_width = int(self.WIDTH * 0.85)
            main_height = int(self.HEIGHT * 0.6)

            # Resize main image maintaining aspect ratio
            img_ratio = main_img.width / main_img.height
            target_ratio = main_width / main_height

            if img_ratio > target_ratio:
                new_width = main_width
                new_height = int(main_width / img_ratio)
            else:
                new_height = main_height
                new_width = int(main_height * img_ratio)

            main_img = main_img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # Center the main image on the background
            main_x = (self.WIDTH - new_width) // 2
            main_y = (self.HEIGHT - new_height) // 2 - 50  # Slightly offset up

            # Paste main image onto background
            bg.paste(main_img, (main_x, main_y))

            # Overlays: badge + price banner every slide; listing ID only on
            # first frame (comment target) and last frame (with CTA)
            bg = self._add_badge(bg)
            if price_etb:
                bg = self._add_price_banner(bg, price_etb)
            if index == 0 or cta:
                bg = self._add_listing_id(bg, listing_id)
            if index == 0 and title_text:
                bg = self._add_title_hook(bg, title_text)
            if hook_text:
                bg = self._add_hook_banner(bg, hook_text)
            if cta:
                bg = self._add_end_cta(bg, listing_id)

            # Save frame
            frame_path = os.path.join(self.temp_dir, f'frame_{index:04d}.jpg')
            bg.save(frame_path, quality=95)

            return frame_path

        except Exception as e:
            logger.error(f"Error creating slide from {image_path}: {e}")
            return None

    def create_video(
        self,
        image_paths: List[str],
        price_etb: int,
        listing_id: str,
        output_path: str,
        make: str = '',
        model: str = '',
        year: int = 0,
        comment_hook: Optional[tuple] = None,
        voiceover_path: Optional[str] = None
    ) -> Optional[str]:
        """
        Create a slideshow video from images.

        Args:
            image_paths: List of paths to source images
            price_etb: Price in ETB
            listing_id: Listing ID (e.g., #AD0001)
            output_path: Path to save the output video
            make: Car make (e.g., Toyota)
            model: Car model (e.g., Vitz)
            year: Model year
            comment_hook: Optional (amharic, english) hook tuple for end card
            voiceover_path: Optional path to TTS voiceover mp3 (edge-tts)

        Returns:
            Path to the created video or None if failed
        """
        if not image_paths:
            logger.error("No images provided")
            return None

        # Create frames — badge + price banner + title hook on first frame,
        # curiosity hook on first ~3s, CTA on last slide
        car_name = f'{make} {model}'.strip() or 'Car'
        title_text = f'{car_name} — {price_etb:,} ETB' if price_etb else car_name
        num_frames = min(len(image_paths), 5)

        # If a voiceover exists, sync slide pacing so the video length
        # matches the audio (clamped 9-15s total)
        # Concat repeats the last frame with a full slide duration, so the
        # real slide count is num_frames + 1 — account for it in pacing.
        effective_slides = num_frames + 1
        slide_duration = self.SLIDE_DURATION
        if voiceover_path and os.path.exists(voiceover_path):
            try:
                from mutagen.mp3 import MP3
                vo_secs = MP3(voiceover_path).info.length
                slide_duration = max(0.7, min(3.0, (vo_secs - 0.4) / effective_slides))
                video_secs_target = effective_slides * slide_duration
                video_secs_target = max(9.0, min(15.0, video_secs_target))
                slide_duration = video_secs_target / effective_slides
                logger.info(f"Voiceover {vo_secs:.1f}s -> slide_duration {slide_duration:.2f}s")
            except Exception as e:
                logger.warning(f"Could not probe voiceover duration: {e}")

        hook_slides = max(1, int(3.0 / slide_duration + 0.999))  # ~3s
        hook_text = self._pick_hook(make, model, price_etb, year)
        frame_paths = []
        for i, img_path in enumerate(image_paths[:5]):  # Max 5 images
            is_last = (i == num_frames - 1)
            frame_path = self._create_slide(
                img_path, price_etb, listing_id, i,
                title_text=title_text if i == 0 else None,
                hook_text=hook_text if i < hook_slides else None,
                cta=is_last
            )
            if frame_path:
                frame_paths.append(frame_path)

        if not frame_paths:
            logger.error("No frames created")
            return None

        try:
            # Build FFmpeg command
            # Create input file list for concat
            concat_file = os.path.join(self.temp_dir, 'concat.txt')
            with open(concat_file, 'w') as f:
                for frame_path in frame_paths:
                    f.write(f"file '{frame_path}'\n")
                    f.write(f"duration {slide_duration}\n")
                # Repeat last frame — concat demuxer gives it the previous
                # slide's duration, so total = (num_frames + 1) * slide_duration
                f.write(f"file '{frame_paths[-1]}'\n")

            # Optional background music — random track from MUSIC_DIR,
            # random start offset, fade in/out
            music_path, music_offset = self._pick_music()
            video_secs = (len(frame_paths) + 1) * slide_duration
            total_frames = max(1, int(video_secs * 30))
            # Subtle Ken-Burns zoom: 1.0 → 1.15 across the whole clip
            vf = (
                f"fps=30,zoompan=z='1+0.15*min(on\\,{total_frames})/{total_frames}'"
                f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d=1:s={self.WIDTH}x{self.HEIGHT}:fps=30"
            )
            cmd = [
                'ffmpeg',
                '-y',  # Overwrite output
                '-f', 'concat',
                '-safe', '0',
                '-i', concat_file,
            ]
            if music_path:
                cmd += ['-stream_loop', '-1', '-ss', str(music_offset), '-i', music_path]
            if voiceover_path and os.path.exists(voiceover_path):
                cmd += ['-i', voiceover_path]
            cmd += ['-vf', vf]

            if voiceover_path and os.path.exists(voiceover_path):
                # Voiceover (full volume) ducked over quiet music bed, padded
                # to exact video length so audio never cuts early
                vo_idx = 2 if music_path else 1
                cmd += [
                    '-filter_complex',
                    f'[{vo_idx}:a]volume=1.0,afade=t=in:st=0:d=0.2,'
                    f'afade=t=out:st={max(0.0, video_secs - 0.5):.2f}:d=0.5,'
                    f'apad=whole_dur={video_secs:.2f}[vo];'
                    + (f'[1:a]volume=0.12[m];[vo][m]amix=inputs=2:duration=first[a]'
                       if music_path else '[vo]anull[a]'),
                    '-map', '0:v', '-map', '[a]',
                    '-c:a', 'aac', '-b:a', '128k',
                ]
            elif music_path:
                fade_start = max(0.0, video_secs - 1.0)
                cmd += [
                    '-map', '0:v', '-map', '1:a',
                    '-af', f'volume=0.3,afade=t=in:st=0:d=0.5,afade=t=out:st={fade_start:.2f}:d=1',
                    '-c:a', 'aac', '-b:a', '128k',
                    '-shortest',
                ]
            cmd += [
                '-c:v', 'libx264',
                '-preset', self.FFMPEG_PRESET,
                '-crf', str(self.FFMPEG_CRF),
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                output_path
            ]

            logger.info(f"Running FFmpeg: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                logger.error(f"FFmpeg error: {result.stderr}")
                return None

            logger.info(f"Video created: {output_path}")
            return output_path

        except Exception as e:
            logger.error(f"Error creating video: {e}")
            return None
        finally:
            # Clean up frames
            for frame_path in frame_paths:
                try:
                    os.remove(frame_path)
                except:
                    pass

    def _pick_music(self) -> tuple:
        """Pick a random background track + random start offset (seconds)."""
        import random
        music_dir = os.getenv(
            'VIDEO_MUSIC_DIR',
            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'trending_audio')
        )
        if not os.path.isdir(music_dir):
            return None, 0
        tracks = [
            os.path.join(music_dir, f) for f in sorted(os.listdir(music_dir))
            if f.lower().endswith(('.mp3', '.m4a', '.aac', '.wav', '.ogg'))
        ]
        if not tracks:
            return None, 0
        path = random.choice(tracks)
        offset = 0.0
        try:
            from mutagen.mp3 import MP3
            dur = MP3(path).info.length
            # keep at least ~10s of audio after the offset
            offset = random.uniform(0, max(0.0, dur - 10.0))
        except Exception:
            pass
        logger.info(f"Music track: {os.path.basename(path)} @ {offset:.1f}s")
        return path, offset

    def generate_hashtags(self, make: str, model: str) -> str:
        """Generate hashtags for the video (Amharic + English mix for Ethiopian TikTok SEO)."""
        base_tags = "#EthiopiaCars #AddisAbaba #Mekina #መኪና #አዲስአበባ #ShegerMekina"

        # Add make-specific tags
        make_tags = {
            'Toyota': '#ToyotaEthiopia',
            'BYD': '#BYDEthiopia',
            'Volkswagen': '#VWEthiopia',
            'VW': '#VWEthiopia',
            'Hyundai': '#HyundaiEthiopia',
            'Kia': '#KiaEthiopia',
        }

        tag = make_tags.get(make, '')
        if model:
            tag += f' #{make}{model}Ethiopia'.replace(' ', '')

        return f"{base_tags} {tag}".strip()


# Import ImageFilter at module level
from PIL import ImageFilter


async def main():
    """Test the video maker."""
    maker = VideoMaker()

    # Create a test image
    test_img = Image.new('RGB', (1080, 1920), color='blue')
    test_path = '/tmp/test_image.jpg'
    test_img.save(test_path)

    video_path = maker.create_video(
        [test_path],
        2650000,
        '#AD0001',
        '/tmp/test_video.mp4'
    )

    if video_path:
        print(f"Video created: {video_path}")
        print(f"Hashtags: {maker.generate_hashtags('Toyota', 'Vitz')}")


if __name__ == '__main__':
    import asyncio
    asyncio.run(main())
