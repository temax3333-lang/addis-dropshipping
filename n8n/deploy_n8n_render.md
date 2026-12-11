# Deploy n8n on Render Free Tier + Neon Postgres

This guide walks you through deploying n8n on Render's free tier with Neon Postgres for database persistence.

## Prerequisites

- A Render account (free at https://render.com)
- A Neon account (free at https://neon.tech)
- GitHub account (for Render deployment)

---

## Step 1: Set Up Neon Postgres Database

1. **Create Neon Account**
   - Go to https://neon.tech and sign up
   - Verify your email

2. **Create a New Project**
   - Click **"New Project"**
   - Name it: `delala-n8n-db`
   - Region: Choose the closest to you (e.g., `AWS us-east-1`)
   - Click **"Create Project"**

3. **Get Connection Details**
   - After creation, you'll see a connection string like:
     ```
     postgresql://username:password@ep-xxx.aws.neon.tech/neondb?sslmode=require
     ```
   - Copy this connection string - you'll need it for Render

---

## Step 2: Prepare n8n for Render Deployment

1. **Create a GitHub Repository** (if not already)
   - Push your Delala project to GitHub
   - The n8n workflows are already in `n8n/` folder

2. **Create a Render deployment config**

Create a file `render.yaml` in your project root:

```yaml
services:
  - type: web
    name: delala-n8n
    env: docker
    plan: free
    region: oregon
    dockerfilePath: ./Dockerfile
    dockerContext: .
    envVars:
      - key: N8N_PORT
        value: "5678"
      - key: N8N_PROTOCOL
        value: https
      - key: N8N_HOST
        value: delala-n8n.onrender.com
      - key: WEBHOOK_URL
        value: https://delala-n8n.onrender.com/
      - key: DB_TYPE
        value: postgresdb
      - key: DB_POSTGRESDB_HOST
        fromDatabase:
          name: delala-n8n-db
          property: host
      - key: DB_POSTGRESDB_PORT
        fromDatabase:
          name: delala-n8n-db
          property: port
      - key: DB_POSTGRESDB_DATABASE
        fromDatabase:
          name: delala-n8n-db
          property: database
      - key: DB_POSTGRESDB_USER
        fromDatabase:
          name: delala-n8n-db
          property: user
      - key: DB_POSTGRESDB_PASSWORD
        fromDatabase:
          name: delala-n8n-db
          property: password
      - key: N8N_ENCRYPTION_KEY
        generateValue: true
      - key: NODE_ENV
        value: production
      - key: N8N_EMAIL_MODE
        value: smtp
      - key: N8N_SMTP_HOST
        value: smtp.gmail.com
      - key: N8N_SMTP_PORT
        value: "587"
      - key: N8N_SMTP_USER
        sync: false
      - key: N8N_SMTP_PASS
        sync: false
      - key: N8N_SMTP_SENDER
        sync: false

databases:
  - name: delala-n8n-db
    databaseName: n8n
    user: n8n_user
```

3. **Create Dockerfile for n8n**

Create a file `Dockerfile` in your project root:

```dockerfile
FROM n8nio/n8n:latest

# Set working directory
WORKDIR /home/node

# Create data directory for persistence
RUN mkdir -p /home/node/.n8n

# Set environment variables
ENV N8N_PORT=5678
ENV N8N_PROTOCOL=https
ENV NODE_ENV=production

# Expose port
EXPOSE 5678

# Start n8n
CMD ["n8n"]
```

4. **Create .n8n folder configuration**

Create a file `.n8n/config` (optional, for custom settings):

```json
{
  "endpointWebhook": "/webhook",
  "webhookTunnel": false
}
```

---

## Step 3: Deploy to Render

1. **Connect Render to GitHub**
   - Log in to https://render.com
   - Click **"New +"** → **"Web Service"**
   - Connect your GitHub account
   - Select your Delala repository

2. **Configure Deployment**
   - **Name**: `delala-n8n`
   - **Region**: Oregon (free tier)
   - **Branch**: `main`
   - **Runtime**: Docker
   - **Root Directory**: `.` (leave empty)
   - **Dockerfile Path**: `./Dockerfile`

3. **Add Environment Variables**

Add these manually (or use the `render.yaml` approach):

| Key | Value |
|-----|-------|
| `N8N_PORT` | `5678` |
| `N8N_PROTOCOL` | `https` |
| `N8N_HOST` | `delala-n8n.onrender.com` (replace with your actual Render URL) |
| `WEBHOOK_URL` | `https://delala-n8n.onrender.com/` |
| `DB_TYPE` | `postgresdb` |
| `DB_POSTGRESDB_HOST` | Your Neon host (e.g., `ep-xxx.aws.neon.tech`) |
| `DB_POSTGRESDB_PORT` | `5432` |
| `DB_POSTGRESDB_DATABASE` | `neondb` |
| `DB_POSTGRESDB_USER` | Your Neon username |
| `DB_POSTGRESDB_PASSWORD` | Your Neon password |
| `N8N_ENCRYPTION_KEY` | Generate a random string (use: `openssl rand -hex 32`) |
| `NODE_ENV` | `production` |

4. **Deploy**
   - Click **"Create Web Service"**
   - Wait for deployment (takes 5-10 minutes on first run)
   - Render will provide a URL like: `https://delala-n8n.onrender.com`

---

## Step 4: Import Workflows

1. **Access n8n Dashboard**
   - Go to your Render URL: `https://delala-n8n.onrender.com`
   - You'll see the n8n login screen

2. **Create Admin Account**
   - Click **"Sign up"**
   - Enter your email and create a password
   - This becomes your n8n admin account

3. **Import Workflows**
   - Click **"Workflows"** in the left sidebar
   - Click **"Add workflow"** → **"Import from File"**
   - Select `n8n/ingest_and_parse.json`
   - Click **"Import"**
   - Repeat for `n8n/telegram_lead_bot.json`

---

## Step 5: Configure Credentials

### Google Sheets OAuth2

1. In n8n, go to **Credentials** (left sidebar)
2. Click **"Add Credential"** → **Google Sheets OAuth2 API**
3. Follow the OAuth2 flow:
   - Click **"Sign in with Google"**
   - Authorize n8n to access your Google Sheets
   - Save the credential

### Telegram Bot API

1. Click **"Add Credential"** → **Telegram API**
2. Enter your bot token: `9133827778:AAFR8bXdfmeHV1ALEVy-gOdvcYuSQ4dwCU4`
3. Name it: `Telegram Bot API`
4. Click **"Save"**

### Gemini API

1. Click **"Add Credential"** → **Google Gemini API**
2. Enter your API key from https://makersuite.google.com/app/apikey
3. Name it: `Gemini API`
4. Click **"Save"**

---

## Step 6: Get Webhook URLs

### For `ingest_and_parse.json` workflow:

1. Open the **"Webhook - Receive Listing"** node
2. Click **"Webhook URLs"** at the top
3. Copy the **Production URL** (will look like: `https://delala-n8n.onrender.com/webhook/ingest-listings`)
4. Add this to your `.env` as `N8N_INGEST_WEBHOOK`

### For `telegram_lead_bot.json` workflow:

1. Open the **"Telegram Bot - Receive Message"** node
2. Click **"Webhook URLs"**
3. Copy the **Production URL**
4. This is handled automatically by Telegram - no need to add to .env

---

## Step 7: Activate Workflows

1. For each workflow:
   - Open the workflow
   - Toggle the **Active** switch (top right) to **ON** (green)
2. Verify webhooks are accepting requests by clicking **"Test"** on the webhook node

---

## Step 8: Update Your .env

Add the webhook URL to your `.env`:

```bash
N8N_INGEST_WEBHOOK=https://delala-n8n.onrender.com/webhook/ingest-listings
```

Also add these for n8n environment variables (used in the workflows):

```bash
GOOGLE_SHEET_ID=1-CtgoPu3lE8DZpxygpWsrtql_QS6549aSID_SZ7Ko8o
TG_OWNER_ID=35907261
MAKE_WEBHOOK_URL=https://hook.us1.make.com/your-webhook-id
```

---

## Important Notes

### Free Tier Limitations

- **Render Free Tier**: Spins down after 15 minutes of inactivity, cold start takes ~30 seconds
- **Neon Free Tier**: 0.5 GB storage, auto-suspend after 5 hours of inactivity (wakes on request)
- **n8n Workflows**: May need to handle cold starts gracefully

### Keeping Services Alive

To prevent frequent cold starts, you can:
1. Set up a cron job to ping your n8n instance every 10 minutes
2. Upgrade to Render Starter ($7/month) for always-on
3. Use a service like UptimeRobot to ping your webhook

### Data Persistence

- All workflows and credentials are stored in Neon Postgres
- They persist even after Render spins down

---

## Troubleshooting

### Webhook 404 Errors

- Make sure the workflow is **Active** (green toggle)
- Use the **Production URL**, not Test URL
- Check the webhook path matches exactly

### Database Connection Errors

- Verify Neon connection string is correct
- Check Render environment variables match Neon credentials
- Ensure Neon database is not suspended

### Workflow Import Errors

- Ensure JSON files are valid
- Check n8n version compatibility (using latest in Dockerfile)

---

## Next Steps

After n8n is deployed:
1. Get the webhook URL and add to `.env`
2. Add the same URL to GitHub Secrets for GitHub Actions
3. Set up Make.com scenario with the webhook URL
4. Test the full pipeline end-to-end
