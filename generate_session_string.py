"""
Generate Telegram Session String for GitHub Actions
Run this locally to generate a session string that can be used in GitHub Actions.
"""

import os
from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession

load_dotenv()

API_ID = int(os.getenv('TG_API_ID'))
API_HASH = os.getenv('TG_API_HASH')
PHONE = os.getenv('TG_PHONE')

print("Connecting to Telegram...")
client = TelegramClient(StringSession(), API_ID, API_HASH)

with client:
    client.start(PHONE)
    session_string = client.session.save()
    print("\n" + "="*60)
    print("YOUR SESSION STRING:")
    print("="*60)
    print(session_string)
    print("="*60)
    print("\nCopy this string and add it to GitHub Secrets as:")
    print("Secret Name: TG_SESSION_STRING")
    print(f"Value: {session_string}")
    print("="*60)
