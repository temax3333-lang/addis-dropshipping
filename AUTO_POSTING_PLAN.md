# Delala Auto-Posting Architecture Plan

## Current State (Working)

```
┌─────────────────────────────────────────────────────────────────┐
│                     GitHub Actions (Every 6 hours)              │
│  - Schedule: 0 */6 * * * (every 6 hours)                        │
│  - Manual trigger: workflow_dispatch                            │
│  - Runner: ubuntu-latest, Python 3.11                           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Python Worker Pipeline                     │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  1. TELEGRAM SCRAPING (✅ WORKING)                       │  │
│  │     - Channels: ethiocar2, car_market_ethio, eyaddiscarm, │  │
│  │                EthioCarMarket, beshbeshcars, CarmaxMarket  │  │
│  │     - Auth: Session string (non-interactive)              │  │
│  │     - Recent run: 23 listings scraped                    │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  2. JIJI SCRAPING (⚠️ PARTIAL)                          │  │
│  │     - Status: Scrapes but finds 0 listings              │  │
│  │     - Needs: Selector/debugging                          │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  3. VIDEO GENERATION (✅ WORKING)                        │  │
│  │     - Format: 1080x1920 (9:16 vertical)                  │  │
│  │     - Duration: 3 seconds per slide                      │  │
│  │     - Output: /tmp/videos/AD0004.mp4, etc.               │  │
│  │     - Issues: Some listings have None values in fields    │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  4. TELEGRAM DELIVERY (✅ WORKING)                       │  │
│  │     - Target: Saved Messages (personal account)         │  │
│  │     - Method: Telethon session string                   │  │
│  │     - Recent run: 6 videos sent successfully             │  │
│  │     - Caption: ID, car, price, location, hashtags       │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  5. GOOGLE SHEETS (❌ BROKEN)                            │  │
│  │     - Error: invalid_grant: account not found           │  │
│  │     - Service account: sheets-bot@addisdropshipping...   │  │
│  │     - Status: Transferred ownership, but still failing   │  │
│  │     - API: Enabled (sheets.googleapis.com)               │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  6. AUTO-POSTING (⏳ NOT IMPLEMENTED)                   │  │
│  │     - Neon Storage: Code added, not configured          │  │
│  │     - Make.com webhook: Code added, not configured       │  │
│  │     - TikTok/IG/FB: Not set up yet                      │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Current Files & Status

| File | Status | Notes |
|------|--------|-------|
| `python_worker/tg_scraper.py` | ✅ Working | Scrapes 6 Telegram channels |
| `python_worker/jiji_scraper.py` | ⚠️ Partial | Finds 0 listings (needs debug) |
| `python_worker/video_maker.py` | ✅ Working | Generates 9:16 videos |
| `python_worker/main.py` | ✅ Working | Orchestrates pipeline |
| `python_worker/storage.py` | ⏳ Added | Neon storage (not configured) |
| `.github/workflows/pipeline.yml` | ✅ Working | Runs every 6 hours |
| `service_account.json` | ✅ Updated | New key generated |
| `TG_SESSION_STRING` | ✅ Working | Auth via session string |

### Environment Variables (Set in GitHub Secrets)

| Variable | Status | Purpose |
|----------|--------|---------|
| `TG_API_ID` | ✅ | Telegram API ID (35907261) |
| `TG_API_HASH` | ✅ | Telegram API hash |
| `TG_SESSION_STRING` | ✅ | Non-interactive auth |
| `TG_BOT_TOKEN` | ✅ | Bot API token |
| `TG_CHANNELS_TO_SCRAPE` | ✅ | Channel list |
| `GOOGLE_SHEET_ID` | ✅ | Sheet ID |
| `GOOGLE_SERVICE_ACCOUNT_BASE64` | ⚠️ | Base64 encoded (paste issues) |
| `JIJI_BASE_URL` | ✅ | Jiji Ethiopia URL |
| `MAKE_WEBHOOK_URL` | ⏳ | Not set yet |
| `NEON_STORAGE_ENDPOINT` | ⏳ | Not set yet |
| `NEON_STORAGE_ACCESS_KEY` | ⏳ | Not set yet |
| `NEON_STORAGE_SECRET_KEY` | ⏳ | Not set yet |

### Recent Workflow Results

**Latest successful run:**
- ✅ Scraped 23 listings from Telegram
- ✅ Generated videos for 6 listings
- ✅ Sent 6 videos to Telegram Saved Messages
- ❌ Google Sheets: invalid_grant error
- ⚠️ Jiji: 0 listings found
- ✅ No parse mode errors (fixed)

**Known Issues:**
1. Google Sheets auth failing despite service account transfer
2. Jiji scraper returns 0 listings
3. Video maker errors on None values in listing fields
4. Some listings have corrupted/broken images

### What's Working Right Now

**You can currently:**
1. ✅ Automatically scrape Telegram every 6 hours
2. ✅ Generate TikTok-ready videos (9:16 vertical)
3. ✅ Receive videos in Telegram Saved Messages for review
4. ✅ Manually post approved videos to TikTok/IG/FB from Telegram

**What's missing:**
1. ❌ Auto-posting to social platforms
2. ❌ Google Sheets inventory storage
3. ❌ Jiji Ethiopia scraping
4. ❌ Approval workflow (buttons in Telegram)

---

## Option A: Full Automatic (No Approval)

**Flow:**
```
Python Worker → Neon Storage → Make.com → TikTok + IG + FB + Telegram
                              ↓
                         (All listings auto-posted)
```

**Pros:**
- ✅ Completely hands-off
- ✅ Maximum posting volume
- ✅ Simple workflow

**Cons:**
- ❌ No quality control
- ❌ Can post incomplete/bad listings
- ❌ Risk of posting incorrect pricing/info
- ❌ No human review

**Platforms:**
- TikTok (requested)
- Instagram (original plan)
- Facebook (original plan)
- Telegram channel (original plan)

---

## Option B: Approval Required (Telegram Buttons)

**Flow:**
```
Python Worker → Telegram Saved Messages (with buttons)
                              ↓
                    ┌─────────┴─────────┐
                    │                   │
              [APPROVE]            [DISCARD]
                    │                   │
                    ▼                   (Delete)
              Make.com
                    ↓
         TikTok + IG + FB + Telegram Channel
```

**Implementation:**
```
┌─────────────────────────────────────────────────────────────────┐
│                      Python Worker                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   Telegram   │  │   Jiji       │  │  Video       │           │
│  │   Scraper    │  │   Scraper    │  │  Generator   │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
│                              │                                     │
│                              ▼                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   Neon       │  │   Telegram   │  │   Make.com   │           │
│  │   Storage    │  │   Messages   │  │   Webhook    │           │
│  │   (Video)    │  │   + Buttons  │  │   (Trigger)  │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
         ┌────────────────────┴────────────────────┐
         │                                         │
         ▼                                         ▼
    [User clicks]                           [Make.com]
    [APPROVE]                                      │
         │                                         ▼
         │                            ┌────────────────────┐
         └──────────────────────────→│   TikTok           │
                                      │   Instagram        │
                                      │   Facebook         │
                                      │   Telegram Channel │
                                      └────────────────────┘
```

**Pros:**
- ✅ Quality control - you approve each listing
- ✅ Can skip low-quality listings
- ✅ Can adjust caption/info before posting
- ✅ Brand protection

**Cons:**
- ❌ Requires manual review
- ❌ Slower posting (depends on your availability)
- ❌ May miss opportunities if you're busy

**Platforms:**
- TikTok (requested)
- Instagram (original plan)
- ✅ Facebook (original plan)
- ✅ Telegram channel (original plan)

---

## Option C: Hybrid (Auto for High Quality, Manual for Borderline)

**Flow:**
```
Python Worker → Score Listings
                              ↓
                    ┌─────────┴─────────┐
               High Score            Low Score
                    │                   │
                    ▼                   ▼
              Auto-Post        Telegram Review
                    │                   │
                    │              [APPROVE/DISCARD]
                    │                   │
                    └─────────┬─────────┘
                              ▼
                         Make.com
                              ↓
                    TikTok + IG + FB + TG
```

**Scoring Criteria:**
- Has price and location ✓
- Has 3+ images ✓
- Has make/model info ✓
- Price in reasonable range ✓

**Pros:**
- ✅ Best of both worlds
- ✅ Auto-posts good listings
- ✅ Manual review for questionable ones
- ✅ Efficient workflow

**Cons:**
- ❌ More complex to implement
- ❌ Need to tune scoring logic
- ❌ Edge cases

---

## Platform Comparison

| Platform | API Complexity | Content Format | Best For |
|----------|----------------|---------------|----------|
| **TikTok** | High (OAuth) | 9:16 Video | Viral reach, younger audience |
| **Instagram** | Medium (OAuth) | 9:16 Video/Reels | Visual branding, engagement |
| **Facebook** | Medium (OAuth) | Video/Image | Older demographic, marketplace |
| **Telegram** | Low (Bot API) | Video/Text | Local audience, direct DMs |

---

## Make.com Integration

**Why Make.com?**
- Pre-built integrations for all platforms
- No API key management in code
- Easy workflow visual editor
- Handles OAuth flows automatically
- Error handling and retry logic built-in

**Webhook Payload (Python → Make.com):**
```json
{
  "listing_id": "#AD0001",
  "make": "Toyota",
  "model": "Corolla",
  "year": 2020,
  "price_etb": 1500000,
  "location": "Addis Ababa",
  "video_url": "https://storage.example.com/AD0001.mp4",
  "caption": "🚗 Toyota Corolla (2020)\n💰 1,500,000 ETB\n📍 Addis Ababa\n📩 DM for details\n\n#AddisCars #Toyota #Ethiopia",
  "hashtags": "#AddisCars #Toyota #Ethiopia",
  "source": "telegram"
}
```

**Make.com Workflow:**
```
Webhook (Receive) → Parse Data → Branch by Platform
                                       ├→ TikTok Module
                                       ├→ Instagram Module
                                       ├→ Facebook Module
                                       └→ Telegram Channel Module
```

---

## Neon Object Storage

**Why Neon?**
- S3-compatible (standard API)
- Branches with your database (dev/test/prod copies)
- Built into your Neon account
- No additional infrastructure
- Automatic scaling

**Setup:**
```python
# .env
NEON_STORAGE_ENDPOINT=https://xxxxx.neon.tech
NEON_STORAGE_ACCESS_KEY=your_access_key
NEON_STORAGE_SECRET_KEY=your_secret_key
NEON_STORAGE_BUCKET=delala-videos
```

---

## Summary Table

| Option | Auto-Post | Approval | Complexity | Control | Speed |
|--------|-----------|----------|------------|--------|-------|
| A (Full Auto) | ✅ | ❌ | Low | Low | Fast |
| B (Approval) | ❌ | ✅ | Medium | High | Medium |
| C (Hybrid) | ⚠️ | ⚠️ | High | Medium | Fast |

---

## Recommendation

**For your use case (Addis Ababa car brokerage):**

**Option B (Approval Required)** is recommended because:
1. Car listings need accuracy (price, condition, location)
2. Brand reputation is critical
3. You can quickly approve good listings
4. Manual review prevents bad data from spreading

**Implementation Priority:**
1. ✅ Neon Storage integration (for video hosting)
2. ✅ Make.com webhook (for platform posting)
3. ✅ Telegram approval buttons (for control)
4. ⏳ TikTok module in Make.com
5. ⏳ Instagram module in Make.com
6. ⏳ Facebook module in Make.com
7. ⏳ Telegram channel module in Make.com

---

## Next Steps

**Choose an option:**
- **Option A**: I'll implement full automatic posting
- **Option B**: I'll implement approval buttons + Make.com
- **Option C**: I'll implement scoring + hybrid flow

**Or propose a different approach!**
