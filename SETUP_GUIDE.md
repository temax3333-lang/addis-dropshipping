# Delala Setup Guide - Current Status

## ✅ Completed

### 1. Project Structure
- All Python worker files created (scrapers, video maker, orchestrator)
- GitHub Actions workflow configured (6-hour schedule)
- n8n workflows generated (ingest_and_parse.json, telegram_lead_bot.json)
- Make.com blueprint documented
- Docker and Render deployment files created

### 2. Environment Configuration (.env)
**✅ Configured:**
- `TG_API_ID`, `TG_API_HASH`, `TG_PHONE` - Telegram scraping credentials
- `TG_MY_USER_ID` - For receiving videos in Saved Messages
- `GOOGLE_SHEET_ID` - Your Google Sheet (tab: `addisscraper`)
- `TG_CHANNELS_TO_SCRAPE` - 6 channels: ethiocar2, car_market_ethio, eyaddiscarm, EthioCarMarket, beshbeshcars, CarmaxMarket
- `TG_BOT_TOKEN` - Lead bot token
- `TG_OWNER_ID` - Your Telegram ID for lead alerts
- `GEMINI_API_KEY` - AI parsing key ✅
- `MAKE_WEBHOOK_URL` - Added placeholder (may need verification)

**❌ Still Needed:**
- `N8N_INGEST_WEBHOOK` - After deploying n8n on Render
- `GOOGLE_SERVICE_ACCOUNT_BASE64` - Base64 encoded service account JSON

---

## 🔧 Next Steps

### Step 1: Configure Google Service Account

Your `service_account.json` needs to be base64 encoded for GitHub Actions:

**Option A: If you have the file locally:**
1. Copy `service_account.json` to `/home/work/Dropshipping/`
2. Run: `python3 encode_service_account.py`
3. Copy the output and add it to:
   - GitHub Secret: `GOOGLE_SERVICE_ACCOUNT_BASE64`
   - Your `.env` file: `GOOGLE_SERVICE_ACCOUNT_BASE64=<encoded_value>`

**Option B: Using base64 command:**
```bash
base64 -w 0 /path/to/service_account.json
```

**Important:** Before encoding, ensure your Google Sheet is shared with the service account email (from the JSON file) with **Editor** permission.

---

### Step 2: Deploy n8n on Render

Follow the guide: `n8n/deploy_n8n_render.md`

**Quick Summary:**
1. Create Neon Postgres database (free)
2. Push project to GitHub
3. Connect Render to GitHub
4. Deploy using `render.yaml` (or manually with Dockerfile)
5. Import the two n8n workflows
6. Configure credentials (Google Sheets, Telegram, Gemini)
7. Activate workflows
8. Copy the webhook URL from the first node

**Add webhook URL to:**
- `.env`: `N8N_INGEST_WEBHOOK=https://your-n8n-instance.com/webhook/ingest-listings`
- GitHub Secret: `N8N_INGEST_WEBHOOK`

---

### Step 3: Verify Make.com Webhook

Your shared scenario URL: `https://eu1.make.com/public/shared-scenario/onN8uAYjSbQ/addis-dropshipping-social-publish`

**To get the actual webhook URL:**
1. Open the scenario in Make.com
2. Find the Webhook trigger module
3. Copy the webhook URL
4. Update `.env` if different from the placeholder

---

### Step 4: Add GitHub Secrets

Go to your GitHub repository → Settings → Secrets and variables → Actions

Add these secrets:

| Secret Name | Value |
|-------------|-------|
| `TG_API_ID` | `35907261` |
| `TG_API_HASH` | `199c6056055186aa780993b6e05b54c0` |
| `TG_PHONE` | `+251926158337` |
| `TG_MY_USER_ID` | `1654913609` |
| `N8N_INGEST_WEBHOOK` | Your n8n webhook URL (from Step 2) |
| `GOOGLE_SHEET_ID` | `1-CtgoPu3lE8DZpxygpWsrtql_QS6549aSID_SZ7Ko8o` |
| `GOOGLE_SERVICE_ACCOUNT_BASE64` | Base64 encoded service account (from Step 1) |
| `TG_CHANNELS_TO_SCRAPE` | `ethiocar2,car_market_ethio,eyaddiscarm,EthioCarMarket,beshbeshcars,CarmaxMarket` |
| `JIJI_BASE_URL` | `https://jiji.com.et` |
| `JIJI_ADDIS_ABABA_CARS_URL` | `https://jiji.com.et/cars/addis-ababa` |

---

### Step 5: Google Sheet Setup

Ensure your Google Sheet has the correct structure:

**Tab 1: `addisscraper` (Inventory)**
Columns: `listing_id`, `source`, `make`, `model`, `year`, `price_etb`, `mileage_km`, `fuel_type`, `transmission`, `condition`, `location`, `seller_phone_raw`, `seller_phone_masked`, `image_urls`, `description`, `status`, `created_at`, `updated_at`

**Tab 2: `Leads`**
Columns: `lead_id`, `listing_id`, `buyer_name`, `buyer_phone`, `financing_type`, `timeline`, `notes`, `status`, `created_at`

**Share the sheet** with your service account email (from `service_account.json`) with **Editor** permission.

---

### Step 6: Push to GitHub

```bash
cd /home/work/Dropshipping
git init
git add .
git commit -m "Initial commit - Delala car brokerage pipeline"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/delala.git
git push -u origin main
```

After pushing, the GitHub Actions workflow will start running every 6 hours.

---

## 📁 Project Structure

```
/home/work/Dropshipping/
├── .env                              # Your working environment (DO NOT COMMIT)
├── .env.example                      # Template for repository
├── .gitignore                        # Protects sensitive files
├── README.md                         # Project documentation
├── google_sheets_schema.md           # Sheet structure guide
├── Dockerfile                        # n8n Docker config
├── render.yaml                       # Render deployment blueprint
├── encode_service_account.py         # Helper to encode service account
├── python_worker/
│   ├── requirements.txt
│   ├── tg_scraper.py
│   ├── jiji_scraper.py
│   ├── video_maker.py
│   └── main.py
├── .github/workflows/
│   └── pipeline.yml                  # 6-hour scheduled workflow
├── n8n/
│   ├── ingest_and_parse.json         # n8n workflow 1
│   ├── telegram_lead_bot.json        # n8n workflow 2
│   └── deploy_n8n_render.md          # Deployment guide
└── make/
    ├── social_publisher_blueprint.md  # Make.com setup guide
    └── sample_webhook.json
```

---

## 🧪 Testing

### Test Locally (before GitHub Actions)

```bash
cd /home/work/Dropshipping/python_worker
pip install -r requirements.txt
playwright install chromium
python main.py
```

### Test n8n Workflow

1. Send a test POST to your n8n webhook:
```bash
curl -X POST https://your-n8n-instance.com/webhook/ingest-listings \
  -H "Content-Type: application/json" \
  -d '{
    "listing_id": "#AD9999",
    "source": "test",
    "raw_text": "Toyota Vitz 2020 for sale",
    "image_urls": ["https://example.com/test.jpg"],
    "seller_phone": "+251911123456",
    "post_url": "https://test.com"
  }'
```

2. Check if you receive the approval card in Telegram

---

## 🔗 Useful Links

- Google Sheets API: https://developers.google.com/sheets/api
- n8n Documentation: https://docs.n8n.io
- Make.com Documentation: https://www.make.com/en/help
- Render Documentation: https://render.com/docs
- Neon Documentation: https://neon.tech/docs
