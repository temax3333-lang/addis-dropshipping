# Delala - Digital Car Brokerage & Arbitrage Pipeline (Addis Ababa, Ethiopia)

A 0 ETB capital, part-time digital car brokerage system using free-tier platforms for automated car listing aggregation, TikTok marketing, and lead generation in Addis Ababa, Ethiopia.

## System Architecture

### Platform Split (Free Tier Only)
1. **GitHub Actions (Python 3.11)** - Runs every 6 hours on Ubuntu runner
   - Scrapes car listings from Telegram channels (Telethon) and Jiji Ethiopia (Playwright)
   - Renders 9:16 (1080x1920) TikTok slideshow videos with FFmpeg
   - Sends finished videos + hashtags to private Telegram Saved Messages

2. **n8n (Self-Hosted on Render Free + Neon Postgres)** - Central brain
   - `ingest_and_parse.json`: Webhook receives listings → Gemini 2.5 Flash parses Amharic/English → Google Sheets logging → Telegram approval card
   - `telegram_lead_bot.json`: 24/7 buyer qualification bot → queries Google Sheets → saves leads → alerts owner

3. **Make.com (Free Tier <1,000 ops/month)** - Social publisher
   - Fires only on manual `✅ Approve & Publish` click in n8n
   - Cross-posts to Instagram/Facebook/Telegram channel

## Business Rules

### Commission Protection (2% Brokerage Fee)
- **NEVER** expose original seller phone numbers, `@usernames`, or showroom names
- Every car referenced strictly by generated Listing ID (`#ADxxxx`)
- Seller contact shared only after buyer qualification and manual handoff

### Target Market
- Prioritize: BYD Seagull, Toyota bZ4X, VW ID.4, Vitz, Yaris, Corolla
- All prices in ETB (e.g., `2,650,000 ETB`)

### Compliance
- 100% digital operation (lead generation & marketing only)
- No physical street-broker activities to avoid licensing issues

## Quick Start

### 1. Google Sheets Setup
Create a Google Sheet with two tabs:

**Tab 1: `Inventory`**
- Columns: `listing_id`, `source`, `make`, `model`, `year`, `price_etb`, `mileage_km`, `fuel_type`, `transmission`, `condition`, `location`, `seller_phone_raw`, `seller_phone_masked`, `image_urls`, `description`, `status`, `created_at`, `updated_at`

**Tab 2: `Leads`**
- Columns: `lead_id`, `listing_id`, `buyer_name`, `buyer_phone`, `financing_type`, `timeline`, `notes`, `status`, `created_at`

Share the sheet with your service account email (see `.env.example`).

### 2. Environment Variables
Copy `.env.example` to `.env` and fill in all required credentials.

### 3. GitHub Actions Setup
- Fork this repository
- Enable GitHub Actions in repository settings
- Add secrets (see `.env.example` for required keys)
- Push to trigger the 6-hour scheduled workflow

### 4. n8n Setup
- Self-host n8n on Render Free Tier
- Import `n8n/ingest_and_parse.json` and `n8n/telegram_lead_bot.json`
- Configure credentials (Google Sheets, Telegram, Gemini API)
- Set webhook URLs in Python worker `.env`

### 5. Make.com Setup
- Create a new scenario
- Add Webhook trigger (use the URL in your `.env`)
- Follow `make/social_publisher_blueprint.md` for field mappings

## File Structure

```
.
├── README.md
├── .env.example
├── google_sheets_schema.md
├── python_worker/
│   ├── requirements.txt
│   ├── tg_scraper.py          # Telegram channel scraper
│   ├── jiji_scraper.py        # Jiji Ethiopia scraper
│   ├── video_maker.py         # FFmpeg video generator
│   └── main.py                # Orchestrator
├── .github/
│   └── workflows/
│       └── pipeline.yml       # 6-hour scheduled workflow
├── n8n/
│   ├── ingest_and_parse.json  # Webhook → AI → Sheets → Approval
│   └── telegram_lead_bot.json # 24/7 buyer qualification bot
└── make/
    ├── social_publisher_blueprint.md
    └── sample_webhook.json
```

## Webhook Payload Contracts

### Scraped Listing → n8n Webhook
```json
{
  "listing_id": "AD0001",
  "source": "telegram|jiji",
  "raw_text": "ዋጋ: 2,650,000 ETB...",
  "image_urls": ["https://...", "https://..."],
  "seller_phone": "+251911123456",
  "post_url": "https://t.me/channel/123"
}
```

### n8n → Make.com (Approved Listing)
```json
{
  "listing_id": "AD0001",
  "make": "Toyota",
  "model": "Vitz",
  "year": "2020",
  "price_etb": "2,650,000",
  "image_urls": ["https://...", "https://..."],
  "description": "Clean Toyota Vitz...",
  "hashtags": "#AddisAbaba #EthiopiaCars #BYDEthiopia #ToyotaEthiopia"
}
```

## License
Proprietary - Enat Bank Digital Brokerage Initiative
