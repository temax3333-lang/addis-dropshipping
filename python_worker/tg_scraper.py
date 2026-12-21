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

    # Make → model keywords, checked in order (first match wins).
    # Multi-word models must appear before their shorter forms.
    CAR_MAKES = [
        ('Toyota', ['land cruiser', 'prado', 'fortuner', 'hilux', 'corolla',
                    'camry', 'vitz', 'yaris', 'rav4', 'rush', 'axio', 'fielder',
                    'noah', 'wish', 'c-hr', 'chr', 'harrier', 'hiace', 'coaster',
                    'premio', 'allion', 'aqua', 'passo', 'raum', 'probox',
                    'mark x', 'markx', 'progres', 'regius', 'dyna', 'toyota']),
        ('Honda', ['accord', 'civic', 'cr-v', 'crv', 'fit', 'hr-v', 'hrv',
                   'shuttle', 'city', 'vezel', 'freed', 'n box', 'nbox', 'honda']),
        ('Nissan', ['x-trail', 'xtrail', 'patrol', 'serena', 'march', 'note',
                    'sunny', 'tiida', 'dualis', 'juke', 'navara', 'qashqai',
                    'sylphy', 'pathfinder', 'leaf', 'fuga', 'teana', 'nissan']),
        ('Hyundai', ['tucson', 'elantra', 'sonata', 'accent', 'i30', 'creta',
                     'santa fe', 'santafe', 'venue', 'i10', 'i20', 'verna',
                     'h1', 'h100', 'h350', 'staria', 'hyundai']),
        ('Kia', ['sportage', 'sorento', 'seltos', 'rio', 'cerato', 'picanto',
                 'stonic', 'carnival', 'k5', 'k3', 'k8', 'pepe', 'morning',
                 'kia']),
        ('Mitsubishi', ['pajero', 'montero', 'lancer', 'outlander', 'asx',
                        'l200', 'triton', 'mirage', 'eclipse cross',
                        'delica', 'mitsubishi']),
        ('Subaru', ['forester', 'impreza', 'legacy', 'outback', 'xv', 'crosstrek',
                    'brz', 'wrx', 'tribeca', 'levorg', 'subaru']),
        ('Mercedes-Benz', ['mercedes', 'benz', 'መርሴዴስ', 'ሜርሴዴስ',
                           'c-class', 'e-class', 's-class', 'glc', 'gle', 'glk',
                           'a-class', 'b-class', 'cla', 'clk', 'c200', 'e200',
                           'e300', 's500', 'c300', 'ml350', 'gl350', 'g-class']),
        ('BMW', ['bmw', 'ሚኒ', '320', '325', '328', '330', '520', '525', '528',
                 '530', '730', 'x3', 'x5', 'x1', 'x6', 'i8', 'mini cooper']),
        ('Volkswagen', ['volkswagen', 'vw', 'ቮልክስዋገን', 'golf', 'jetta',
                        'polo', 'tiguan', 'passat', 'amarok', 'teramont', 't-roc',
                        'troc', 'taos', 'virtus', 'vento', 'crosspolo']),
        ('Mazda', ['mazda', 'cx-5', 'cx5', 'cx-9', 'cx9', 'demio', 'axela',
                   'atena', 'atenza', 'bt-50', 'bt50', 'cx-30', 'cx30']),
        ('Suzuki', ['suzuki', 'swift', 'vitara', 'ertiga', 'jimny', 'ciaz',
                    'alto', 'every', 'solio', 'wagon r', 'baleno']),
        ('Isuzu', ['isuzu', 'd-max', 'dmax', 'mu-x', 'mux', 'mu x']),
        ('Lexus', ['lexus', 'rx', 'nx', 'es', 'is', 'gx', 'lx', 'ux']),
        ('Land Rover', ['land rover', 'range rover', 'defender', 'discovery',
                        'evoque', 'velar', 'freelander', 'landrover']),
        ('Chery', ['chery', 'tiggo', 'arrizo', 'qq', 'omoda', 'jaecoo',
                   'jetour', 'exeed']),
        ('Haval', ['haval', 'h6', 'h9', 'jolion', 'big dog']),
        ('GWM', ['gwm', 'great wall', 'poer', 'wingle', 'steed', 'p series',
                 'p300', 'p500', 'tank', 'florid', 'cannon', 'deer', 'p11',
                 'having', 'ora']),
        ('BYD', ['byd', 'ቢይዲ', 'atto 3', 'atto3', 'seal', 'dolphin',
                 'song plus', 'yuan plus', 'king', 'shark', 'tang']),
        ('Changan', ['changan', 'chang an', 'cs35', 'cs55', 'cs75', 'cs95',
                     'hunter', ' UNI-T', 'uni-t', ' UNI-K', 'uni-k', 'UNI-V']),
        ('Geely', ['geely', 'monjaro', 'coolray', 'atlas', 'azkarra',
                   'preface', 'okavango', 'gx3', 'gx7', 'emgrand']),
        ('JAC', ['jac', 'js4', 'js6', 't6', 't8', 's3', 'x8']),
        ('Renault', ['renault', 'duster', 'logan', 'megan', 'kadjar', 'symbol',
                     'koleos', 'arkana']),
        ('Peugeot', ['peugeot', '208', '301', '2008', '3008', '508', 'partner',
                     'expert', 'boxer', 'rifter', 'landtrek']),
        ('Ford', ['ford', 'ranger', 'everest', 'explorer', 'escape', 'ecosport',
                  'transit', 'figo', 'mustang']),
        ('Chevrolet', ['chevrolet', 'chevy', 'tracker', 'captiva', 'trailblazer',
                       'spark', 'aveo', 'cruze', 'malibu', 'tahoe', 'silverado']),
        ('Jeep', ['jeep', 'wrangler', 'grand cherokee', 'cherokee', 'compass',
                  'renegade']),
        ('Audi', ['audi', 'a3', 'a4', 'a6', 'q3', 'q5', 'q7', 'tt', 's3', 's4']),
        ('Tesla', ['tesla', 'model 3', 'model y', 'model s', 'model x']),
        ('Porsche', ['porsche', 'cayenne', 'macan', 'panamera', 'taycan', '911',
                     'cayman', 'boxster']),
        ('Lamborghini', ['lamborghini', 'urus', 'huracan', 'aventador',
                         'revuelto', 'temerario']),
        ('Ferrari', ['ferrari', 'roma', 'f8', '296', 'sf90', 'purosangue']),
        ('Mercedes AMG', ['amg']),
        ('Volvo', ['volvo', 'xc60', 'xc90', 's60', 'v60', 'v90', 's90']),
        ('Fiat', ['fiat', 'doblo', 'ducato', 'panda', 'tipo', '500']),
        ('Citroen', ['citroen', 'c3', 'c4', 'c5', 'berlingo', 'jumpy', 'c-elise']),
        ('Mini', ['mini cooper', 'mini countryman', 'mini clubman']),
        ('Dodge', ['dodge', 'challenger', 'charger', 'durango', 'journey']),
        ('Chrysler', ['chrysler', 'pacifica', '300c', 'voyager']),
        ('Acura', ['acura', 'mdx', 'rdx', 'tlx', 'ilx', 'nsx']),
        ('Infiniti', ['infiniti', 'q50', 'q60', 'qx60', 'qx80', 'g37', 'fx35']),
        ('Genesis', ['genesis', 'gv80', 'g80', 'gv70', 'g70']),
        ('Jaguar', ['jaguar', 'xe', 'xf', 'f-pace', 'fpace', 'e-pace', 'f-type']),
        ('Cadillac', ['cadillac', 'escalade', 'ct5', 'xt5', 'xt6', 'ats']),
        ('Lincoln', ['lincoln', 'navigator', 'aviator', 'nautilus', 'corsair']),
        ('Buick', ['buick', 'encore', 'enclave', 'lacrosse', 'regal']),
        ('GMC', ['gmc', 'sierra', 'yukon', 'terrain', 'acadia', 'canyon']),
        ('Ram', ['ram 1500', 'ram 2500', 'ram 3500', 'ram']),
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

    # Keywords that are common words — never used for make/model matching
    # (prevents "Addis Ababa city" → Honda City, "320,000" → BMW 320, etc.)
    _BLOCKED_KW = {
        'city', 'note', 'fit', 'jazz', 'ray', 'king', 'seal', 'han', 'tang',
        'song', 'yuan', 'atlas', 'tank', 'having', 'ora', 'fox', 'edge',
        'escape', 'focus', 'figo', 'spark', 'matiz', 'tipo', 'bravo',
        'linea', 'punto', 'vento', 'colt', 'justy', 'dias', 'dex', 'r2',
        'vue', 'ion', 'sky', 'astra', 'relay', 'outlook', 'nubira', 'tacuma',
        'espero', 'leganza', 'magnus', 'waja', 'gen2', 'saga', 'persona',
        'savrina', 'solano', 'breez', 'murman', 'kalina', 'granta', 'niva',
        'priora', 'vesta', 'blitz', 'beetle', 'shell', 'bolt', 'mini', 'ram',
        'rio', 'accent', 'venue', 'seltos', 'carens', 'niro', 'mirage',
        'deer', 'wey', 'hover', 'cannon', 'florid', 'dolphin', 'shark',
        'hunter', 'alsvin', 'eado', 'benben', 'monjaro', 'coolray',
        'azkarra', 'preface', 'okavango', 'wingle', 'steed', 'poer',
        'sierra', 'yukon', 'terrain', 'acadia', 'canyon', 'sonoma',
        'envoy', 'jimmy', 'typhoon', 'navigator', 'aviator', 'nautilus',
        'corsair', 'encore', 'enclave', 'lacrosse', 'regal', 'verano',
        'excel', 'rainier', 'terraza', 'savana', 'le saber', 'park avenue',
        'key', 'moon', 'dune', 'cobra', 'pantera', 'stingray', 'viper',
        'town', 'lebaron', 'neon', 'essence', 'soult', 'staria',
    }

    # Keywords that are just the make name — never treated as model
    _MAKE_ONLY = {
        'toyota', 'ቶዮታ', 'honda', 'ሆንዳ', 'nissan', 'ኒሳን', 'hyundai',
        'kia', 'mitsubishi', 'subaru', 'mercedes', 'benz', 'መርሴዴስ',
        'ሜርሴዴስ', 'amg', 'bmw', 'ሚኒ', 'volkswagen', 'vw', 'ቮልክስዋገን',
        'mazda', 'suzuki', 'isuzu', 'lexus', 'land rover', 'landrover',
        'chery', 'haval', 'gwm', 'great wall', 'byd', 'ቢይዲ', 'changan',
        'chang an', 'geely', 'jac', 'renault', 'peugeot', 'citroen', 'ford',
        'chevrolet', 'chevy', 'audi', 'tesla', 'porsche', 'lamborghini',
        'ferrari', 'volvo', 'fiat', 'mini', 'dodge', 'chrysler', 'acura',
        'infiniti', 'genesis', 'jaguar', 'cadillac', 'lincoln', 'buick',
        'gmc', 'ram', 'saturn', 'daewoo', 'proton', 'lifan', 'lada',
        'nissan frontier',
    }

    # Acronym display fixes for prettified model names
    _MODEL_DISPLAY = {
        'cr-v': 'CR-V', 'crv': 'CR-V', 'hr-v': 'HR-V', 'hrv': 'HR-V',
        'rav4': 'RAV4', 'x-trail': 'X-Trail', 'xtrail': 'X-Trail',
        'n-box': 'N-Box', 'nbox': 'N-Box', 'l200': 'L200', 'asx': 'ASX',
        'xv': 'XV', 'brz': 'BRZ', 'wrx': 'WRX', 'tt': 'TT', 'r8': 'R8',
        's3': 'S3', 's4': 'S4', 'a3': 'A3', 'a4': 'A4', 'a5': 'A5',
        'a6': 'A6', 'q3': 'Q3', 'q5': 'Q5', 'q7': 'Q7', 'q8': 'Q8',
        'cx-5': 'CX-5', 'cx5': 'CX-5', 'cx-9': 'CX-9', 'cx9': 'CX-9',
        'cx-30': 'CX-30', 'cx30': 'CX-30', 'cx-7': 'CX-7', 'cx7': 'CX-7',
        'bt-50': 'BT-50', 'bt50': 'BT-50', 'mx-5': 'MX-5', 'mx5': 'MX-5',
        'mpv': 'MPV', 'd-max': 'D-Max', 'dmax': 'D-Max', 'mu-x': 'MU-X',
        'mux': 'MU-X', 'h1': 'H-1', 'i10': 'i10', 'i20': 'i20', 'i30': 'i30',
        'k5': 'K5', 'k3': 'K3', 'k8': 'K8', 'pepe': 'PEPE',
        'rx350': 'RX350', 'rx450': 'RX450', 'nx300': 'NX300', 'nx350': 'NX350',
        'es350': 'ES350', 'es300': 'ES300', 'is350': 'IS350', 'is300': 'IS300',
        'gx460': 'GX460', 'lx570': 'LX570', 'ux300': 'UX300',
        'ct200': 'CT200', 'ct200h': 'CT200h', 'gs300': 'GS300',
        'gs350': 'GS350', 'ls500': 'LS500', 'rc300': 'RC300',
        'mdx': 'MDX', 'rdx': 'RDX', 'tlx': 'TLX', 'ilx': 'ILX',
        'nsx': 'NSX', 'zdx': 'ZDX', 'qx60': 'QX60', 'qx80': 'QX80',
        'qx4': 'QX4', 'g37': 'G37', 'g35': 'G35', 'g25': 'G25',
        'fx35': 'FX35', 'fx37': 'FX37', 'm35': 'M35', 'm45': 'M45',
        'gv80': 'GV80', 'g80': 'G80', 'gv70': 'GV70', 'g70': 'G70',
        'g90': 'G90', 'gv60': 'GV60', 'eq900': 'EQ900', 'xe': 'XE',
        'xf': 'XF', 'xj': 'XJ', 'xk': 'XK', 'ct5': 'CT5', 'ct4': 'CT4',
        'xt5': 'XT5', 'xt6': 'XT6', 'xt4': 'XT4', 'ats': 'ATS', 'cts': 'CTS',
        'xts': 'XTS', 's60': 'S60', 's90': 'S90', 'v60': 'V60', 'v90': 'V90',
        'xc60': 'XC60', 'xc90': 'XC90', 'xc40': 'XC40', 's40': 'S40',
        'v40': 'V40', 's80': 'S80', 'v70': 'V70', 'ex90': 'EX90',
        'e-tron': 'e-tron', '911': '911', '718': '718', 'f8': 'F8',
        '296': '296', 'sf90': 'SF90', '208': '208', '301': '301',
        '5008': '5008', '3008': '3008', '508': '508', 'p300': 'P300',
        'p500': 'P500', 'cs35': 'CS35', 'cs55': 'CS55', 'cs75': 'CS75',
        'js4': 'JS4', 'js6': 'JS6', 'x8': 'X8', 't6': 'T6', 't8': 'T8',
        '4runner': '4Runner', 'c-hr': 'C-HR', 'id.4': 'ID.4', 'bz4x': 'BZ4X',
        'wagon r': 'Wagon R', 'wagonr': 'Wagon R', 'eclipse cross': 'Eclipse Cross',
        'grand cherokee': 'Grand Cherokee', 'santa fe': 'Santa Fe',
        'santafe': 'Santa Fe', 'land cruiser': 'Land Cruiser',
        'landcruiser': 'Land Cruiser', 'range rover': 'Range Rover',
        'mark x': 'Mark X', 'markx': 'Mark X', 'mark ii': 'Mark II',
        'grand starex': 'Grand Starex', 'stepwgn': 'Stepwgn',
        'grand vitara': 'Grand Vitara', 'eclipse cross': 'Eclipse Cross',
        'c3 aircross': 'C3 Aircross', 'c5 aircross': 'C5 Aircross',
        'song plus': 'Song Plus', 'yuan plus': 'Yuan Plus',
        'uni-k': 'UNI-K', 'uni-t': 'UNI-T', 'uni-v': 'UNI-V',
        'omoda 5': 'Omoda 5', 'omoda5': 'Omoda 5', 'omoda': 'Omoda',
        'jaecoo 7': 'Jaecoo 7', 'jaecoo7': 'Jaecoo 7', 'jaecoo': 'Jaecoo',
        'jetour t2': 'Jetour T2', 'jetour': 'Jetour', 'arrizo 8': 'Arrizo 8',
        'arrizo8': 'Arrizo 8', 'arrizo 5': 'Arrizo 5', 'arrizo5': 'Arrizo 5',
        'arrizo 6': 'Arrizo 6', 'arrizo6': 'Arrizo 6', 'haval h6': 'Haval H6',
        'haval h9': 'Haval H9', 'jolion': 'Jolion', 'big dog': 'Big Dog',
        'tank 300': 'Tank 300', 'tank 500': 'Tank 500', 'c-elysee': 'C-Elysee',
        'celysee': 'C-Elysee', 'e-2008': 'E-2008', 'e-3008': 'E-3008',
        'f-pace': 'F-Pace', 'fpace': 'F-Pace', 'e-pace': 'E-Pace',
        'f-type': 'F-Type', 'i-pace': 'I-Pace', 'ipace': 'I-Pace',
        's-cross': 'S-Cross', 'scross': 'S-Cross', 'az-offroad': 'AZ Offroad',
        'azoffroad': 'AZ Offroad', 'biante': 'Biante', 'voxy': 'Voxy',
        'alphard': 'Alphard', 'vellfire': 'Vellfire', 'estima': 'Estima',
        'dyna': 'Dyna', 'noah': 'Noah', 'wish': 'Wish', 'sienta': 'Sienta',
        'probox': 'Probox', 'raum': 'Raum', 'passo': 'Passo',
        'premio': 'Premio', 'allion': 'Allion', 'corolla': 'Corolla',
        'camry': 'Camry', 'vitz': 'Vitz', 'yaris': 'Yaris', 'rush': 'Rush',
        'axio': 'Axio', 'fielder': 'Fielder', 'harrier': 'Harrier',
        'hiace': 'Hiace', 'coaster': 'Coaster', 'progres': 'Progres',
        'regius': 'Regius', 'accord': 'Accord', 'civic': 'Civic',
        'fit': 'Fit', 'jazz': 'Jazz', 'shuttle': 'Shuttle', 'vezel': 'Vezel',
        'freed': 'Freed', 'serena': 'Serena', 'march': 'March',
        'sunny': 'Sunny', 'tiida': 'Tiida', 'dualis': 'Dualis',
        'juke': 'Juke', 'navara': 'Navara', 'qashqai': 'Qashqai',
        'sylphy': 'Sylphy', 'pathfinder': 'Pathfinder', 'leaf': 'Leaf',
        'teana': 'Teana', 'fuga': 'Fuga', 'skyline': 'Skyline',
        'elgrand': 'Elgrand', 'president': 'President', 'tucson': 'Tucson',
        'elantra': 'Elantra', 'sonata': 'Sonata', 'accent': 'Accent',
        'creta': 'Creta', 'venue': 'Venue', 'palisade': 'Palisade',
        'staria': 'Staria', 'ioniq': 'Ioniq', 'sportage': 'Sportage',
        'sorento': 'Sorento', 'seltos': 'Seltos', 'cerato': 'Cerato',
        'picanto': 'Picanto', 'morning': 'Morning', 'stonic': 'Stonic',
        'carnival': 'Carnival', 'carens': 'Carens', 'niro': 'Niro', 'ev6': 'EV6',
        'soult': 'Soult', 'pajero': 'Pajero', 'montero': 'Montero',
        'lancer': 'Lancer', 'outlander': 'Outlander', 'triton': 'Triton',
        'mirage': 'Mirage', 'delica': 'Delica', 'canter': 'Canter',
        'colt': 'Colt', 'forester': 'Forester', 'impreza': 'Impreza',
        'legacy': 'Legacy', 'outback': 'Outback', 'crosstrek': 'Crosstrek',
        'tribeca': 'Tribeca', 'levorg': 'Levorg', 'exiga': 'Exiga',
        'justy': 'Justy', 'dex': 'DEX', 'dias': 'Dias', 'stella': 'Stella',
        'pleo': 'Pleo', 'vivio': 'Vivio', 'r2': 'R2', 'golf': 'Golf',
        'jetta': 'Jetta', 'vento': 'Vento', 'polo': 'Polo', 'crosspolo': 'CrossPolo',
        'tiguan': 'Tiguan', 'passat': 'Passat', 'amarok': 'Amarok',
        'teramont': 'Teramont', 't-roc': 'T-Roc', 'troc': 'T-Roc',
        'taos': 'Taos', 'virtus': 'Virtus', 'fox': 'Fox', 'saveiro': 'Saveiro',
        'demio': 'Demio', 'axela': 'Axela', 'atenza': 'Atenza',
        'atena': 'Atenza', 'swift': 'Swift', 'vitara': 'Vitara',
        'ertiga': 'Ertiga', 'jimny': 'Jimny', 'escudo': 'Escudo',
        'ciaz': 'Ciaz', 'alto': 'Alto', 'every': 'Every', 'solio': 'Solio',
        'baleno': 'Baleno', 'duster': 'Duster', 'logan': 'Logan',
        'megan': 'Megane', 'megane': 'Megane', 'kadjar': 'Kadjar',
        'koleos': 'Koleos', 'arkana': 'Arkana', 'sandero': 'Sandero',
        'clio': 'Clio', 'captur': 'Captur', 'partner': 'Partner',
        'expert': 'Expert', 'boxer': 'Boxer', 'rifter': 'Rifter',
        'landtrek': 'Landtrek', 'ranger': 'Ranger', 'everest': 'Everest',
        'explorer': 'Explorer', 'ecosport': 'EcoSport', 'transit': 'Transit',
        'figo': 'Figo', 'mustang': 'Mustang', 'focus': 'Focus',
        'fiesta': 'Fiesta', 'kuga': 'Kuga', 'bronco': 'Bronco',
        'maverick': 'Maverick', 'tracker': 'Tracker', 'captiva': 'Captiva',
        'trailblazer': 'Trailblazer', 'spark': 'Spark', 'aveo': 'Aveo',
        'cruze': 'Cruze', 'malibu': 'Malibu', 'tahoe': 'Tahoe',
        'silverado': 'Silverado', 'traverse': 'Traverse', 'equino': 'Equinox',
        'optra': 'Optra', 'lacetti': 'Lacetti', 'matiz': 'Matiz',
        'nexia': 'Nexia', 'lanos': 'Lanos', 'cayenne': 'Cayenne',
        'macan': 'Macan', 'panamera': 'Panamera', 'taycan': 'Taycan',
        'cayman': 'Cayman', 'boxster': 'Boxster', 'urus': 'Urus',
        'huracan': 'Huracan', 'aventador': 'Aventador', 'revuelto': 'Revuelto',
        'temerario': 'Temerario', 'roma': 'Roma', 'purosangue': 'Purosangue',
        'doblo': 'Doblo', 'ducato': 'Ducato', 'panda': 'Panda', 'tipo': 'Tipo',
        'palio': 'Palio', 'siena': 'Siena', 'stilo': 'Stilo', 'punto': 'Punto',
        'multipla': 'Multipla', 'bravo': 'Bravo', 'linea': 'Linea',
        'berlingo': 'Berlingo', 'jumpy': 'Jumpy', 'wrangler': 'Wrangler',
        'cherokee': 'Cherokee', 'compass': 'Compass', 'renegade': 'Renegade',
        'gladiator': 'Gladiator', 'wagoneer': 'Wagoneer', 'integra': 'Integra',
        'essence': 'Essence', 'defender': 'Defender', 'discovery': 'Discovery',
        'evoque': 'Evoque', 'velar': 'Velar', 'freelander': 'Freelander',
        'tiggo 8': 'Tiggo 8', 'tiggo8': 'Tiggo 8', 'tiggo 7': 'Tiggo 7',
        'tiggo7': 'Tiggo 7', 'tiggo 4': 'Tiggo 4', 'tiggo4': 'Tiggo 4',
        'tiggo 2': 'Tiggo 2', 'tiggo2': 'Tiggo 2', 'arrizo': 'Arrizo',
        'monjaro': 'Monjaro', 'coolray': 'Coolray', 'atlas': 'Atlas',
        'azkarra': 'Azkarra', 'preface': 'Preface', 'okavango': 'Okavango',
        'wingle': 'Wingle', 'steed': 'Steed', 'poer': 'Poer', 'florid': 'Florid',
        'cannon': 'Cannon', 'deer': 'Deer', 'having': 'Haval', 'ora': 'Ora',
        'wey': 'Wey', 'king kong': 'King Kong', 'hover': 'Hover',
        'coolbear': 'Coolbear', 'geely': 'Geely', 'chery': 'Chery',
        'jac': 'JAC', 'gwm': 'GWM', 'haval': 'Haval', 'byd': 'BYD',
        'changan': 'Changan', 'cs35': 'CS35', 'cs55': 'CS55',
        'cs75': 'CS75', 'cs95': 'CS95', 'hunter': 'Hunter', 'alsvin': 'Alsvin',
        'eado': 'Eado', 'benben': 'Benben', 'x5 plus': 'X5 Plus',
        'x7 plus': 'X7 Plus', 'lx': 'LX', 'gx': 'GX', 'es': 'ES',
        'is': 'IS', 'nx': 'NX', 'rx': 'RX', 'ux': 'UX', 'ct': 'CT',
        'gs': 'GS', 'ls': 'LS', 'rc': 'RC',
    }

    def _extract_make_model(self, text: str) -> tuple:
        """Extract car make and model from listing text."""
        t = text.lower()
        for make, keywords in self.CAR_MAKES:
            present = []
            for kw in keywords:
                k = kw.lower().strip()
                if not k or k in self._BLOCKED_KW:
                    continue
                # Skip ambiguous short/numeric tokens (e.g. '320', '911', 'is')
                if k.isdigit() and len(k) < 4:
                    continue
                if not any(c.isalpha() for c in k) or len(k) < 3:
                    continue
                if all(ord(c) < 128 for c in k):
                    if re.search(r'\b' + re.escape(k) + r'\b', t):
                        present.append(kw)
                elif k in t:
                    present.append(kw)
            if not present:
                continue
            # Model = longest present keyword that isn't a bare make name
            candidates = [k for k in present if k.lower() not in self._MAKE_ONLY]
            model = ''
            if candidates:
                best = max(candidates, key=len)
                model = self._MODEL_DISPLAY.get(best.lower(), best.title())
                # Fix common title-case artifacts
                model = re.sub(r'\bMc', 'MC', model)
            return make, model
        return '', ''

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

                # Detect video posts — raw phone footage converts better on TikTok
                is_video = False
                if isinstance(message.media, types.MessageMediaDocument):
                    doc = message.media.document
                    mime = getattr(doc, 'mime_type', '') or ''
                    is_video = mime.startswith('video') or any(
                        getattr(attr, 'class_name', '') == 'DocumentAttributeVideo'
                        for attr in getattr(doc, 'attributes', [])
                    )

                text = message.message

                # Check if this looks like a car listing
                if not self._is_car_listing(text):
                    continue

                # Extract data
                phone = self._extract_phone(text)
                price = self._extract_price(text)
                year = self._extract_year(text)
                make, model = self._extract_make_model(text)

                # Generate temporary listing ID (will be replaced by main.py)
                temp_id = f"TEMP_{message.id}"

                if is_video:
                    # Download the raw video file for direct posting
                    try:
                        os.makedirs('/tmp/car_videos', exist_ok=True)
                        video_path = await self.client.download_media(
                            message.media,
                            file=f'/tmp/car_videos/{temp_id}.mp4'
                        )
                    except Exception as e:
                        logger.error(f"Error downloading video {temp_id}: {e}")
                        continue
                    if not video_path:
                        continue
                    yield {
                        'source': 'telegram',
                        'channel': channel_username,
                        'message_id': message.id,
                        'post_url': f"https://t.me/{channel_username}/{message.id}",
                        'raw_text': text,
                        'seller_phone': phone,
                        'price_etb': price,
                        'year': year,
                        'make': make,
                        'model': model,
                        'media_type': 'video',
                        'video_path': video_path,
                        'image_paths': [],
                        'scraped_at': datetime.now().isoformat()
                    }
                    continue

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
                        'make': make,
                        'model': model,
                        'media_type': 'photo',
                        'video_path': None,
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
