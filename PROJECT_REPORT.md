# Delala — Addis Ababa Car Brokerage Pipeline
## Full Build Report

**Project:** `addis-dropshipping` (GitHub: `temax3333-lang/addis-dropshipping`)
**Goal:** Zero-capital, part-time digital car brokerage in Addis Ababa — scrape public listings, generate promo videos, publish anonymously, capture leads, protect a 2% brokerage fee.

---

## 1. What the System Does

Every **6 hours**, GitHub Actions runs a Python worker that:

1. **Scrapes** car listings from public Telegram channels (and attempts Jiji Ethiopia)
2. **Parses** listing text (Amharic/English mixed) into structured data: make, model, year, price, location, images
3. **Generates** a 1080×1920 vertical slideshow video per listing using Pillow + FFmpeg
4. **Uploads** the video to Neon Object Storage (public S3-compatible bucket)
5. **Delivers** the video to your Telegram **Saved Messages** for review (personal account via Telethon)
6. **Sends a webhook** to Make.com with listing metadata + public video URL
7. **Make.com posts** the video to the `@ShegermekinaCarMarket` Telegram channel automatically

Seller identities are protected: videos and posts use generated IDs like `#AD0001`, never seller names, phone numbers, or showroom names.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    GITHUB ACTIONS (every 6h)                    │
│  .github/workflows/pipeline.yml  →  cron: 0 */6 * * *           │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PYTHON WORKER (python_worker/)               │
│                                                                 │
│  main.py ── DelalaOrchestrator                                  │
│    ├── tg_scraper.py      → scrape Telegram channels (Telethon) │
│    ├── jiji_scraper.py    → scrape Jiji Ethiopia (Playwright)   │
│    ├── video_maker.py     → Pillow slides + FFmpeg → MP4        │
│    ├── storage.py         → boto3 → Neon Object Storage         │
│    └── GoogleSheetsWriter → inventory sheet (OPTIONAL now)      │
└──────┬──────────────┬──────────────┬────────────────────────────┘
       │              │              │
       ▼              ▼              ▼
┌────────────┐  ┌────────────┐  ┌──────────────────────────────┐
│ TELEGRAM   │  │ NEON       │  │ MAKE.COM                     │
│ Saved Msgs │  │ Object     │  │ Custom Webhook               │
│ (Telethon  │  │ Storage    │  │   → JSON Parse               │
│  session)  │  │ delala-    │  │   → Telegram module          │
│            │  │ videos     │  │   → @ShegermekinaCarMarket   │
│            │  │ (Public)   │  │                              │
└────────────┘  └────────────┘  └──────────────────────────────┘
```

---

## 3. Components Built

### Python Worker (`python_worker/`)

| File | Purpose |
|------|---------|
| `main.py` | Orchestrator: scrape → parse → video → upload → notify |
| `tg_scraper.py` | Telethon scraper for Telegram car channels |
| `jiji_scraper.py` | Playwright scraper for Jiji Ethiopia |
| `video_maker.py` | Pillow + FFmpeg vertical slideshow generator |
| `storage.py` | boto3 S3 client → Neon Object Storage upload |
| `requirements.txt` | telethon, playwright, Pillow, boto3, httpx, google-api |

### Supporting Files

| File | Purpose |
|------|---------|
| `.github/workflows/pipeline.yml` | 6-hour cron + manual trigger; builds `.env` from GitHub Secrets |
| `.env.example` | Documented env vars |
| `generate_session_string.py` | Generates Telethon session string for CI (no interactive login) |
| `encode_service_account.py` / `generate_secret_local.py` | Encode Google service account JSON → base64 for GitHub Secret |
| `AUTO_POSTING_PLAN.md` | Architecture plan (Options A/B/C compared) |
| `MAKE_COM_SETUP.md` | Make.com scenario setup guide |

### Removed/Deprecated
- `n8n/`, `render.yaml`, `Dockerfile` — n8n + Render + Neon Postgres path was abandoned; worker now talks directly to Sheets/Telegram/Storage.

---

## 4. Data Flow (per listing)

```
Listing scraped (Telegram/Jiji)
  → listing_id assigned: #AD0001, #AD0002, ...
  → images downloaded to /tmp/car_images/TEMP_xxx/
  → Google Sheets append (masked seller phone)   [optional]
  → video_maker.create_video() → /tmp/videos/AD0004.mp4
  → storage.upload_video() → Neon public URL
  → Telethon send_file('me') → Saved Messages
  → httpx POST MAKE_WEBHOOK_URL → Make.com
       → Telegram module → posts to @ShegermekinaCarMarket
  → temp mp4 deleted
```

Webhook payload sent to Make.com:

```json
{
  "listing_id": "#AD0004",
  "make": "Toyota",
  "model": "Corolla",
  "year": 2020,
  "price_etb": 1500000,
  "location": "Addis Ababa",
  "video_url": "https://br-damp-lab-bg6ehrr4.storage.c-9.eu-central-1.aws.neon.tech/delala-videos/AD0004.mp4",
  "caption": "🚗 Toyota Corolla (2020)\n💰 1,500,000 ETB\n📍 Addis Ababa\n📩 DM for details\n\n#AddisCars #Toyota",
  "hashtags": "#AddisCars #Toyota",
  "source": "telegram"
}
```

---

## 5. Current Production Numbers

Latest successful run (workflow `succeeded in 3m 31s`):

| Metric | Count |
|--------|-------|
| Telegram listings scraped | 23 |
| Jiji listings scraped | 0 (scraper finds nothing — broken) |
| Videos generated | 9 |
| Videos uploaded to Neon | 9 |
| Videos sent to Saved Messages | 9 |
| Webhooks sent to Make.com | 9 |
| Pipeline completion | 23/23 processed |

**Yield:** ~9 videos / 6 hours ≈ **~36 videos/day** potential.
Losses come from `video_maker` failures (`NoneType.__format__`, corrupt images).

---

## 6. Secrets / Configuration

### GitHub Secrets (repo → Settings → Secrets → Actions)

| Secret | Purpose |
|--------|---------|
| `TG_API_ID`, `TG_API_HASH` | Telegram API credentials |
| `TG_SESSION_STRING` | Telethon session (pre-generated, no SMS in CI) |
| `TG_BOT_TOKEN` | Bot token (legacy Bot API path) |
| `TG_OWNER_ID` | Your Telegram user ID |
| `GOOGLE_SERVICE_ACCOUNT_BASE64` | Base64 service-account JSON — **currently corrupted**, Sheets disabled |
| `MAKE_WEBHOOK_URL` | `https://hook.eu1.make.com/uoc2oqhry6nthiu00x3bqjhkmvuojjdi` |
| `NEON_STORAGE_ENDPOINT` | `https://br-damp-lab-bg6ehrr4.storage.c-9.eu-central-1.aws.neon.tech` |
| `NEON_STORAGE_ACCESS_KEY` | Neon S3 access key |
| `NEON_STORAGE_SECRET_KEY` | Neon S3 secret key |
| `NEON_STORAGE_BUCKET` | `delala-videos` |
| `AWS_REGION` | `eu-central-1` |

### External Services

| Service | Status | Notes |
|---------|--------|-------|
| Neon Project `addis-delala-n8n` | ✅ | Free plan, eu-central-1, branch `main` |
| Neon Bucket `delala-videos` | ✅ | Public visibility |
| Make.com org `9769457` | ✅ | Free plan, 865/1000 credits |
| Make.com webhook | ✅ | Connected to scenario |
| Telegram channel `@ShegermekinaCarMarket` | ⏳ | Needs bot admin rights |
| Google Sheets | ❌ | Base64 secret corrupted; made optional |
| Jiji scraper | ❌ | Returns 0 listings |
| TikTok posting | ⏳ | No Make.com module on free tier; deferred |

---

## 7. What Works vs What's Broken

### ✅ Working
- GitHub Actions cron every 6h
- Telethon scraping (~23 listings/run)
- Session-string auth (no interactive SMS)
- Video generation for ~40% of listings (9/23)
- Neon Storage public upload
- Make.com webhook delivery (HTTP 200)
- Telegram Saved Messages delivery
- Pipeline resilience (Google Sheets failure no longer crashes run)

### ⚠️ Degraded
- Video maker: `unsupported format string passed to NoneType.__format__` on listings with missing fields; `cannot identify image file` on corrupt downloads
- Jiji scraper: 0 listings found

### ❌ Not Working
- Google Sheets writes (corrupted base64 in secret — needs secure re-upload)
- Make.com → Telegram channel posting (module config in progress; test data accepted, real webhook delivery confirmed)
- TikTok/Instagram/Facebook auto-posting (no free Make.com modules for TikTok; IG/FB need Business accounts)

---

## 8. Security Notes

- **Exposed credentials** (pasted in chat earlier — should be rotated):
  - Google service-account private key → revoke key `6bb33787...` in Google Cloud, create new JSON, re-encode via `generate_secret_local.py`, update `GOOGLE_SERVICE_ACCOUNT_BASE64`.
  - Neon `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` → rotate in Neon console, update GitHub Secrets.
- `service_account.json` exists locally at repo root — do NOT commit (already blocked once by secret scanning).
- Seller phone numbers are masked in Sheets; never exposed in public posts.

---

## 9. How to Operate

### Trigger manually
GitHub → Actions → "Scraping pipeline" → **Run workflow** → Run workflow.

### Verify a run
Look for in logs:
```
INFO:storage:Uploaded video to storage: .../delala-videos/ADxxxx.mp4
INFO:__main__:Sent video for #ADxxxx to Saved Messages
INFO:httpx:HTTP Request: POST ... "HTTP/1.1 200 OK"
INFO:__main__:Sent webhook to Make.com for #ADxxxx
```

### Customer inquiry lookup
- Listing ID `#ADxxxx` → check Telegram Saved Messages caption or Make.com execution history
- Source channel → GitHub Actions logs (`Processing listing #ADxxxx from telegram`)
- Seller phone → stored in worker `listing` dict (unmasked); masked version in Sheets column L when Sheets is fixed

---

## 10. Remaining Roadmap

1. **Finish Make.com Telegram module** — map `video_url`/`caption`, ensure `@addisscraperbot` is admin of `@ShegermekinaCarMarket`, verify posts appear.
2. **Fix Google Sheets** — rotate service-account key, upload base64 via file-based method (avoid paste corruption).
3. **Fix video_maker** — handle `None` fields and corrupt images to raise yield from ~9 to ~20+/run.
4. **Fix Jiji scraper** — currently returns 0.
5. **TikTok posting** — options: TikTok Content Posting API (needs developer app + OAuth), third-party tool (e.g., InstantDM in Make.com), or manual repost from Telegram channel.
6. **Instagram/Facebook** — add Make.com modules once Business accounts are connected.
