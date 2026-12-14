# Delala — Addis Ababa Car Brokerage Pipeline
## Full Build Report

**Project:** `addis-dropshipping` (GitHub: `temax3333-lang/addis-dropshipping`)
**Goal:** Zero-capital, part-time digital car brokerage in Addis Ababa — scrape public listings, generate promo videos, review in Telegram, post to TikTok, capture leads.

**Status:** ✅ Production — running 3× daily at Addis Ababa peak hours.

---

## 1. What the System Does

Every day at **7:30 AM, 12:30 PM, and 8:00 PM EAT**, GitHub Actions runs a Python worker that:

1. **Scrapes** car listings from **17 Telegram channels** (Jiji optional — geo-blocked, see §7)
2. **Filters** strictly for car posts (car-specific keywords, photo media only — phone/camera/video posts rejected)
3. **Deduplicates** against a `Processed` tab in Google Sheets — each listing processed once ever
4. **Generates** a 1080×1920 vertical slideshow per listing (Pillow + FFmpeg — badge, price banner when known, listing ID tag)
5. **Uploads** the video to Neon Object Storage (public S3-compatible bucket)
6. **Posts the video to the Telegram channel** `@ShegermekinaCarMarket` (Telethon, `TG_POST_CHANNEL`)
7. **Schedules the video to TikTok** via Buffer GraphQL API (`addToQueue`, auto-publish at queue times)
8. **Sends a reminder** to Saved Messages summarizing how many new videos were posted

Seller identities are protected: videos use generated IDs like `#AD0001`, never seller names or showroom names.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│              GITHUB ACTIONS (3× daily, EAT peak hours)          │
│   04:30 / 09:30 / 17:00 UTC  →  workflow_dispatch also enabled  │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PYTHON WORKER (python_worker/)               │
│                                                                 │
│  main.py ── DelalaOrchestrator                                  │
│    ├── tg_scraper.py      → scrape 17 TG channels (Telethon)    │
│    ├── jiji_scraper.py    → Jiji JSON API (opt-in, geo-blocked) │
│    ├── video_maker.py     → Pillow slides + FFmpeg → MP4        │
│    ├── storage.py         → boto3 → Neon Object Storage         │
│    ├── buffer_poster.py   → Buffer GraphQL API → TikTok queue   │
│    └── GoogleSheetsWriter → Inventory + Processed tabs          │
└──────┬──────────────┬──────────────┬──────────────┬─────────────┘
       │              │              │              │
       ▼              ▼              ▼              ▼
┌────────────┐  ┌────────────┐  ┌───────────┐  ┌──────────────┐
│ TELEGRAM   │  │ NEON       │  │ BUFFER    │  │ GOOGLE SHEETS│
│ channel    │  │ Object     │  │ GraphQL   │  │ Inventory +  │
│ @Sheger-   │  │ Storage    │  │ API       │  │ Processed    │
│ mekinaCar- │  │ delala-    │  │ addToQueue│  │ (dedup + ID  │
│ Market +   │  │ videos     │  │ → TikTok  │  │  counter)    │
│ Saved Msgs │  │ (Public)   │  │ auto-post │  │              │
└────────────┘  └────────────┘  └───────────┘  └──────────────┘
```

**Make.com webhook:** code retained but disabled (`ENABLE_MAKE_WEBHOOK=false`) — replaced by direct Telethon channel posting + Buffer API.

**TikTok path:** pipeline → Buffer `createPost` (`schedulingType: automatic`, `mode: addToQueue`, video asset = public Neon URL) → Buffer publishes to `@shegermekinacarmarket` at configured queue times. Free plan = 10 queued posts/channel; queue-full rejections are non-fatal.

---

## 3. Components

### Python Worker (`python_worker/`)

| File | Purpose |
|------|---------|
| `main.py` | Orchestrator: scrape → dedup → Sheets → video → upload → TG channel → Buffer → reminder. Includes `_generate_comment_hook()` (Gemini API, falls back to 16-hook pool) |
| `tg_scraper.py` | Telethon scraper; strict car-keyword filter (word-boundary Latin + Amharic), skips video posts, extracts phone/price/year |
| `jiji_scraper.py` | **JSON API scraper** (`/api_web/v1/listing?slug=vehicles&sort=new`) — no Playwright; parses price_obj, attrs, details; images webp→jpg via Pillow |
| `video_maker.py` | 9:16 slideshow: blurred bg + centered photo, 2s/slide, max 5 images. Overlays: top badge, bottom price banner (only when price known), right-side `#ADxxxx` ID tag |
| `storage.py` | boto3 S3 client → Neon Object Storage |
| `buffer_poster.py` | Buffer GraphQL API client: auto-discovers TikTok channel, `createPost` with `addToQueue` + video URL asset; graceful on queue-full |
| `requirements.txt` | telethon, httpx, Pillow, boto3, google-api (Playwright removed) |

### Supporting Files

| File | Purpose |
|------|---------|
| `.github/workflows/pipeline.yml` | Cron schedule + manual trigger; builds `.env` from GitHub Secrets |
| `fonts/NotoSansEthiopic-Regular.ttf` | Bundled Ethiopic font (Amharic captions render correctly) |
| `AUTO_POSTING_PLAN.md`, `MAKE_COM_SETUP.md` | Planning/setup docs |

---

## 4. Data Flow (per listing)

```
Listing scraped (Telegram channel)
  → dedup check vs Processed tab (key: tg:{channel}:{message_id})
  → listing_id assigned: #AD0001, #AD0002, ...
  → images downloaded to /tmp/car_images/TEMP_xxx/
  → Google Sheets append → Inventory tab (seller phone + masked)
  → Gemini generates Amharic comment hook (fallback: random of 16)
  → video_maker.create_video() → /tmp/videos/AD0001.mp4
  → storage.upload_video() → Neon public URL
  → Telethon send_file(TG_POST_CHANNEL or 'me') → channel/Saved Messages
  → Buffer createPost(addToQueue, video=Neon URL) → TikTok queue
  → key written to Processed tab (never reprocessed)
  → end of run: reminder message to Saved Messages if sent_count > 0
```

TikTok caption (auto-built, max 5 hashtags, car-specific tags first):

```
🚗 Toyota Vitz (2018)
💰 950,000 ETB
📍 Addis Ababa
📩 DM for details

{amharic_hook}

#ToyotaEthiopia #ToyotaVitzEthiopia #EthiopiaCars #AddisAbaba #Mekina
```

Webhook payload (only sent if `ENABLE_MAKE_WEBHOOK=true`):

```json
{
  "listing_id": "#AD0001", "make": "Toyota", "model": "Vitz",
  "year": 2018, "price_etb": 950000, "location": "Addis Ababa",
  "video_url": "https://br-damp-lab-bg6ehrr4.storage.c-9.eu-central-1.aws.neon.tech/delala-videos/AD0001.mp4",
  "caption": "🚗 Toyota Vitz (2018)\n💰 950,000 ETB\n📍 Addis Ababa\n📩 DM for details\n\n{amharic_hook}\n\n#hashtags",
  "hashtags": "#EthiopiaCars #AddisAbaba ...", "source": "telegram"
}
```

---

## 5. Telegram Channels Scraped (17)

`ethiocar2, car_market_ethio, eyaddiscarm, EthioCarMarket, beshbeshcars, CarmaxMarket, ethio_car, ethio_car_sales, addis_cars, sheger_car, addiscarmarket, ethiomekina3, addisabebacarmarket, ethio_auto, gechocarmarkeatinethiopia, fastcarmarket, ridegebeya`

Configured via `TG_CHANNELS_TO_SCRAPE` secret (comma-separated). Content-protected channels (fastcarmarket ~179K members, gechocarmarkeatinethiopia ~122K) may fail per-channel — scraper logs error and continues.

---

## 6. Secrets / Configuration

### GitHub Secrets

| Secret | Purpose |
|--------|---------|
| `TG_API_ID`, `TG_API_HASH` | Telegram API credentials |
| `TG_SESSION_STRING` | Telethon user-session (real account — scraping risk noted) |
| `TG_CHANNELS_TO_SCRAPE` | Comma-separated channel list (§5) |
| `TG_BOT_TOKEN`, `TG_OWNER_ID` | Bot API (lead bot path) |
| `GOOGLE_SERVICE_ACCOUNT_BASE64` | Service-account JSON → Sheets ✅ working |
| `GOOGLE_SHEET_ID` (+ tab envs) | Spreadsheet + tab names |
| `GEMINI_API_KEY` | Gemini hook generation (optional — falls back to pool) |
| `TG_POST_CHANNEL` | Telegram channel for video posts (`@ShegermekinaCarMarket`) |
| `BUFFER_API_KEY` | Buffer GraphQL API key → TikTok auto-posting |
| `BUFFER_CHANNEL_ID` | Optional — auto-discovers TikTok channel if unset |
| `MAKE_WEBHOOK_URL` | Make.com webhook (only used if enabled) |
| `ENABLE_MAKE_WEBHOOK` | `false` — webhook disabled |
| `JIJI_ENABLED` | unset/false — Jiji disabled on CI |
| `NEON_STORAGE_*`, `AWS_REGION` | Neon bucket credentials |
| `VIDEO_SLIDE_DURATION` | `2` seconds |

### Local `.env` caveat
The `GOOGLE_SERVICE_ACCOUNT_BASE64` and both local `service_account.json` files are **stale** (Invalid JWT Signature). Only the GitHub secret works — do not run Sheets locally without updating it.

---

## 7. What Works vs What's Blocked

### ✅ Working
- 3× daily cron at EAT peak hours + manual trigger
- Telegram scraping across 17 channels, strict car-only filter
- Dedup via Processed tab (no repeat videos); listing IDs resume from Sheet max `#AD`
- Video generation (badge + conditional price banner + ID tag)
- Neon public upload + **Telegram channel posting** (`@ShegermekinaCarMarket`)
- **Buffer API → TikTok auto-queue** (`shegermekinacarmarket`, `addToQueue`)
- Google Sheets Inventory (seller phones captured) + Processed tabs
- End-of-run reminder message
- Gemini hook generation (when key set; pool fallback otherwise)

### ⚠️ Degraded / Blocked
- **Jiji**: rewritten to JSON API and works locally, but **geo/ASN-blocks foreign datacenter IPs** → 403 on GitHub Actions and via r.jina.ai proxy. Code kept, gated by `JIJI_ENABLED`. Needs Ethiopian IP to run.
- **Content-protected TG channels**: may return errors; non-fatal.
- **Video yield**: listings with corrupt/missing images still skip video (marked processed — won't retry).

### ❌ Not Doing (by choice)
- Make.com auto-posting (replaced by direct Telethon channel post + Buffer API)
- TikTok Content Posting API (official path — needs developer app review/audit; Buffer covers the interim)

---

## 8. Security Notes

- **Exposed credentials** (pasted in chat — rotate when convenient):
  - Gemini API key (`AQ.Ab8RN6...`) → rotate at aistudio.google.com
- `service_account.json` files at repo root are stale local copies — gitignored (`service_account.json*`), never commit
- GitHub push protection blocks service-account JSON — working as intended
- Seller phone numbers stored in private Sheet; masked copy also stored
- Telegram session string = full account access — GitHub Secrets only

---

## 9. How to Operate

### Trigger manually
GitHub → Actions → "Delala Car Brokerage Pipeline" → **Run workflow**.

### Verify a run
```
INFO:__main__:Scraped N listings from Telegram
INFO:__main__:After dedup: N new listings (M already processed)
INFO:storage:Uploaded video to storage: .../delala-videos/ADxxxx.mp4
INFO:__main__:Sent video for #ADxxxx to @ShegermekinaCarMarket
INFO:buffer_poster:Buffer scheduled #ADxxxx → post ...
INFO:__main__:Sent reminder to Saved Messages (N videos)
```

### Daily workflow
1. Videos auto-post to `@ShegermekinaCarMarket` + auto-queue to TikTok via Buffer
2. Buffer publishes at configured queue times (set 4–5 slots first days, then 10)
3. Optional: monitor TikTok analytics → which listing IDs convert
4. Lead path unchanged: buyer comments/DMs → `#ADxxxx` → Inventory tab → seller phone

### Lead lookup
- Listing ID `#ADxxxx` → Inventory tab row → seller phone (column L raw / M masked)
- Source channel/message → `tg:{channel}:{message_id}` in Processed tab

---

## 10. Remaining Roadmap

1. **Lead-capture bot** — "DM @addisscraperbot for this car" in TikTok captions; bot replies with seller contact. Files exist in `n8n/` (telegram_lead_bot.json).
2. **Top-N selection** — score listings (photos, price completeness, hot models) and cap videos/run to control volume.
3. **Duplicate-car detection** — same car across channels (match by phone+price) → single video.
4. **Jiji via Ethiopian IP** — run scraper on local machine/Android phone on Ethio Telecom; write to a "Jiji Inbox" Sheet tab the worker reads.
5. **TikTok Content Posting API** — official direct posting (needs developer app review + audit; could replace Buffer and lift the 10-post queue cap).
6. **Buffer queue management** — free plan caps at 10 queued posts; if runs outpace slots, add per-run scheduling spread or upgrade plan.
7. **Analytics** — track which listing IDs get posted → learn which makes/models convert.
