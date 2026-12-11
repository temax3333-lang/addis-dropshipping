# Make.com Social Publisher Blueprint

This document provides the exact setup instructions for the Make.com scenario that cross-posts approved car listings to social media channels.

## Overview

The Make.com scenario is triggered by the n8n workflow when you click `✅ Approve & Publish` on a listing. It receives the approved listing payload via webhook and publishes to:
- Instagram (via Instagram Graph API)
- Facebook Page (via Facebook Graph API)
- Telegram Channel (via Telegram Bot API)

## Scenario Setup

### Step 1: Create a New Scenario

1. Log in to Make.com (make.com)
2. Click **Create a new scenario**
3. Add a **Webhooks** module as the trigger

### Step 2: Configure Webhook Trigger

1. Select **Webhooks** → **Custom webhook**
2. Click **Add** → **Create a webhook**
3. Choose **POST** method
4. Copy the webhook URL and add it to your `.env` as `MAKE_WEBHOOK_URL`
5. Update the n8n workflow with this URL
6. Click **Save**

### Step 3: Parse JSON Payload

Add an **JSON → Parse JSON** module after the webhook:

1. Select **JSON** → **Parse JSON**
2. In the **JSON String** field, map from the Webhook module: `Data`
3. This will allow you to access individual fields

### Step 4: Instagram Post

Add an **Instagram** → **Create a photo** module:

1. Select **Instagram** → **Create a photo**
2. Connect your Instagram Business account
3. **Image URL**: Map from parsed JSON → `image_urls` (take the first URL using `first()`)
4. **Caption**:
   ```
   🚗 {{make}} {{model}} ({{year}})
   
   💰 {{price_etb}} ETB
   
   {{description}}
   
   📍 {{location}}
   
   {{hashtags}}
   
   DM for inquiries! #DelalaCars
   ```
5. **User ID**: Your Instagram Business account ID

### Step 5: Facebook Page Post

Add a **Facebook** → **Create a post** module:

1. Select **Facebook** → **Create a post**
2. Connect your Facebook Page
3. **Message** (same as Instagram caption):
   ```
   🚗 {{make}} {{model}} ({{year}})
   
   💰 {{price_etb}} ETB
   
   {{description}}
   
   📍 {{location}}
   
   {{hashtags}}
   
   DM for inquiries! #DelalaCars
   ```
4. **Attachments** → **Photos** → Add image URL from parsed JSON
5. **Page ID**: Your Facebook Page ID

### Step 6: Telegram Channel Post

Add a **Telegram** → **Send a photo** module:

1. Select **Telegram** → **Send a photo**
2. Connect your Telegram Bot (same bot used in n8n)
3. **Chat ID**: Your Telegram Channel ID (e.g., `-1001234567890`)
4. **File**: Map from parsed JSON → `image_urls` (first URL)
5. **Caption**:
   ```
   🚗 {{make}} {{model}} ({{year}})
   
   💰 {{price_etb}} ETB
   
   {{description}}
   
   📍 {{location}}
   
   {{hashtags}}
   
   DM for inquiries! #DelalaCars
   ```

### Step 7: Add Error Handling

Wrap each social media module in an **Error Handler**:

1. Click the module → **Add error handler**
2. Choose **Ignore** or **Continue** (so one platform failure doesn't stop others)
3. Optionally add a **Send an email** module to notify you of failures

### Step 8: Activate the Scenario

1. Click **On** in the top right
2. The scenario is now ready to receive webhooks from n8n

## Webhook Payload Schema

The n8n workflow sends the following JSON payload to the Make.com webhook:

```json
{
  "listing_id": "#AD0001",
  "make": "Toyota",
  "model": "Vitz",
  "year": 2020,
  "price_etb": 2650000,
  "image_urls": [
    "https://example.com/image1.jpg",
    "https://example.com/image2.jpg"
  ],
  "description": "Clean Toyota Vitz, well maintained, AC working",
  "hashtags": "#AddisAbaba #EthiopiaCars #ToyotaEthiopia #ToyotaVitzEthiopia"
}
```

## Field Mappings Reference

| Make.com Field | Source in Payload | Notes |
|----------------|-------------------|-------|
| Image URL | `image_urls[0]` | First image URL |
| Make | `make` | Car manufacturer |
| Model | `model` | Car model |
| Year | `year` | Model year |
| Price ETB | `price_etb` | Price as number |
| Description | `description` | Car description |
| Location | `location` | Location in Addis Ababa |
| Hashtags | `hashtags` | Pre-generated hashtags |

## Caption Template

Use this consistent caption across all platforms:

```
🚗 {{make}} {{model}} ({{year}})

💰 {{price_etb}} ETB

{{description}}

📍 {{location}}

{{hashtags}}

DM for inquiries! #DelalaCars
```

## Important Notes

### Image Handling
- Instagram requires a minimum image size of 1080x1080 pixels
- The Python worker generates 1080x1920 vertical videos, but for photo posts, ensure images meet platform requirements
- If image URLs are not publicly accessible, you may need to download and re-upload

### Rate Limits
- Instagram Graph API has rate limits (~200 posts per day for Business accounts)
- Facebook Page API has similar limits
- Telegram has no strict rate limits for channels

### Commission Protection
- **NEVER** include seller phone numbers, `@usernames`, or showroom names in captions
- Always reference the Listing ID (`#ADxxxx`) for buyer inquiries
- The Telegram Lead Bot handles all buyer-seller connections

### Compliance
- Ensure all posts comply with Instagram/Facebook commerce policies
- Do not post misleading information about vehicles
- Maintain transparency about your role as a digital broker

## Testing the Scenario

1. Go to n8n and manually trigger a test listing approval
2. Verify the webhook is received in Make.com (check the webhook's history)
3. Check if posts appear on all connected platforms
4. Verify captions and images are correctly formatted

## Troubleshooting

### Webhook Not Triggered
- Verify the webhook URL in n8n matches Make.com
- Check if the n8n workflow has the correct Make.com URL in environment variables

### Instagram Post Fails
- Verify Instagram Business account is properly connected
- Check image URL is publicly accessible
- Ensure image meets minimum size requirements

### Facebook Post Fails
- Verify Facebook Page has necessary permissions
- Check that your Page role allows posting

### Telegram Post Fails
- Verify bot is admin in the channel
- Check channel ID is correct (negative for channels, positive for groups)

## Alternative: Manual Posting

If automation fails, the Python worker already sends videos to your Telegram Saved Messages with:
- Listing ID
- Hashtags

You can manually post these to TikTok/Instagram Reels as a fallback.
