# Make.com Setup Guide for Delala Auto-Posting

## Overview

This guide walks you through setting up Make.com to automatically post car listing videos to TikTok, Instagram, Facebook, and Telegram channels.

---

## Prerequisites

1. **Make.com Account** (Free tier available)
2. **Neon Storage Account** (for video hosting)
3. **Social Media Accounts** with API access:
   - TikTok (Business account)
   - Instagram (Business account)
   - Facebook (Page)
   - Telegram (Channel)

---

## Step 1: Set Up Neon Object Storage

### 1.1 Create Neon Storage Bucket

1. Go to your Neon Console: https://console.neon.tech
2. Select your project: `addisdropshipping`
3. Go to **Storage** → **Buckets**
4. Click **Create Bucket**
5. Name: `delala-videos`
6. Click **Create**

### 1.2 Get Storage Credentials

1. In Neon Console, go to **Storage** → **Access Keys**
2. Click **Create Access Key**
3. Copy the **Endpoint URL**, **Access Key**, and **Secret Key**

### 1.3 Add to GitHub Secrets

Go to: https://github.com/temax3333-lang/addis-dropshipping/settings/secrets/actions

Add these secrets:

| Secret Name | Value |
|-------------|-------|
| `NEON_STORAGE_ENDPOINT` | Your Neon storage endpoint URL |
| `NEON_STORAGE_ACCESS_KEY` | Your access key |
| `NEON_STORAGE_SECRET_KEY` | Your secret key |
| `NEON_STORAGE_BUCKET` | `delala-videos` |

---

## Step 2: Create Make.com Webhook

### 2.1 Create Webhook

1. Go to https://www.make.com/en/signup (create account if needed)
2. Click **Create** → **Webhook**
3. Name: `Delala Listings Webhook`
4. Click **Save**
5. Copy the **Webhook URL** (looks like: `https://hook.us1.make.com/xxxxx`)

### 2.2 Add Webhook URL to GitHub

Add to GitHub Secrets:
- Secret Name: `MAKE_WEBHOOK_URL`
- Value: Your webhook URL from Step 2.1

---

## Step 3: Create Make.com Scenario

### 3.1 Create New Scenario

1. In Make.com, click **Create** → **Scenario**
2. Name: `Delala Auto-Post to Social Media`
3. Click **Add module** → Search **Webhooks** → **Custom Webhook**
4. Select your webhook from Step 2
5. Click **OK**

### 3.2 Parse Webhook Data

Add **JSON Parse** module:
1. Click **Add module** → Search **JSON** → **Parse JSON**
2. Connect to Webhook output
3. **Data to parse**: Select the entire webhook body
4. Click **OK**

### 3.3 Branch by Platform

Add **Router** module:
1. Click **Add module** → Search **Flow Control** → **Router**
2. Create 4 routes:
   - Route 1: TikTok
   - Route 2: Instagram
   - Route 3: Facebook
   - Route 4: Telegram Channel

---

## Step 4: Set Up TikTok Module

### 4.1 Connect TikTok Account

1. On TikTok route, click **Add module** → Search **TikTok** → **Create a video**
2. Click **Connect** → Authorize your TikTok Business account
3. Follow OAuth flow

### 4.2 Configure Video Upload

1. **Video URL**: Map from webhook `video_url`
2. **Caption**: Map from webhook `caption`
3. **Hashtags**: Map from webhook `hashtags`
4. Click **OK**

---

## Step 5: Set Up Instagram Module

### 5.1 Connect Instagram Account

1. On Instagram route, click **Add module** → Search **Instagram** → **Publish a photo/video**
2. Click **Connect** → Authorize your Instagram Business account
3. Follow OAuth flow

### 5.2 Configure Post

1. **Media URL**: Map from webhook `video_url`
2. **Caption**: Map from webhook `caption`
3. Click **OK**

---

## Step 6: Set Up Facebook Module

### 6.1 Connect Facebook Page

1. On Facebook route, click **Add module** → Search **Facebook** → **Publish a post**
2. Click **Connect** → Authorize your Facebook Page
3. Follow OAuth flow

### 6.2 Configure Post

1. **Page**: Select your Facebook Page
2. **Message**: Map from webhook `caption`
3. **Attachment URL**: Map from webhook `video_url`
4. Click **OK**

---

## Step 7: Set Up Telegram Channel Module

### 7.1 Connect Telegram Bot

1. On Telegram route, click **Add module** → Search **Telegram** → **Send a video**
2. Click **Connect** → Enter your bot token (from @BotFather)
3. Authorize

### 7.2 Configure Message

1. **Chat ID**: Your Telegram channel ID (numeric)
2. **Video URL**: Map from webhook `video_url`
3. **Caption**: Map from webhook `caption**
4. Click **OK**

---

## Step 8: Activate Scenario

1. Click **Save** on your scenario
2. Click **On** (toggle switch) to activate
3. The scenario will now listen for webhooks from GitHub Actions

---

## Step 9: Test the Integration

### 9.1 Trigger a Manual Workflow Run

1. Go to: https://github.com/temax3333-lang/addis-dropshipping/actions/workflows/pipeline.yml
2. Click **Run workflow** → **Run workflow**
3. Wait for completion

### 9.2 Check Make.com Logs

1. In Make.com, go to your scenario
2. Click **History** to see incoming webhooks
3. Verify data is being received correctly

### 9.3 Verify Social Media Posts

Check each platform for the posted video:
- TikTok
- Instagram
- Facebook
- Telegram Channel

---

## Webhook Payload Reference

The Python worker sends this JSON to Make.com:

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

---

## Troubleshooting

### Issue: Webhook not receiving data

**Check:**
1. GitHub Secret `MAKE_WEBHOOK_URL` is set correctly
2. Make.com scenario is activated (On)
3. GitHub Actions workflow completed successfully

### Issue: Neon Storage upload failing

**Check:**
1. Neon Storage credentials are correct
2. Bucket `delala-videos` exists
3. GitHub Secrets are set correctly

### Issue: TikTok/Instagram posting failing

**Check:**
1. Business account is connected (not personal)
2. OAuth tokens are valid
3. Video URL is publicly accessible
4. Caption length is within platform limits

### Issue: Facebook posting failing

**Check:**
1. Facebook Page is connected (not profile)
2. Page has permissions to post
3. Video URL is publicly accessible

### Issue: Telegram posting failing

**Check:**
1. Bot is admin of the channel
2. Chat ID is correct (numeric, not username)
3. Bot token is valid

---

## Advanced: Filter Listings

To add quality filtering in Make.com:

1. Add **Filter** module after JSON Parse
2. Condition: `price_etb > 100000` (minimum price)
3. Only listings meeting criteria will be posted

---

## Next Steps

After setup is complete:

1. ✅ Videos auto-upload to Neon Storage
2. ✅ Webhook triggers Make.com
3. ✅ Make.com posts to all platforms
4. ✅ Pipeline runs every 6 hours automatically

**Monitor your social media accounts** for the first few runs to ensure quality and proper formatting.

---

## Support

- Make.com Documentation: https://www.make.com/en/help
- Neon Storage Docs: https://neon.tech/docs/serverless-drive
- TikTok API: https://developers.tiktok.com
- Instagram Graph API: https://developers.facebook.com/docs/instagram
