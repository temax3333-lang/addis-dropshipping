#!/bin/bash
# Encode service_account.json and update .env

SERVICE_ACCOUNT_FILE="/home/work/Dropshipping/service_account.json"
ENV_FILE="/home/work/Dropshipping/.env"

if [ ! -f "$SERVICE_ACCOUNT_FILE" ]; then
    echo "❌ service_account.json not found at: $SERVICE_ACCOUNT_FILE"
    echo "Please save the file first, then run this script again."
    exit 1
fi

# Encode to base64
ENCODED=$(base64 -w 0 "$SERVICE_ACCOUNT_FILE")

echo "✅ Base64 encoded service account generated"
echo ""
echo "Updating .env file..."

# Update the .env file
sed -i "s|^GOOGLE_SERVICE_ACCOUNT_BASE64=.*|GOOGLE_SERVICE_ACCOUNT_BASE64=$ENCODED|" "$ENV_FILE"

echo "✅ .env updated with GOOGLE_SERVICE_ACCOUNT_BASE64"
echo ""
echo "Add this to GitHub Secrets as well:"
echo "GOOGLE_SERVICE_ACCOUNT_BASE64=$ENCODED"
