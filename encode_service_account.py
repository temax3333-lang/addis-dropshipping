#!/usr/bin/env python3
"""
Convert service_account.json to base64 for GitHub Secrets.

Usage:
1. Place your service_account.json in this directory
2. Run: python3 encode_service_account.py
3. Copy the output and add it as a GitHub Secret named: GOOGLE_SERVICE_ACCOUNT_BASE64
"""

import base64
import os
import sys

# Possible locations for service_account.json
possible_paths = [
    '/home/work/Dropshipping/service_account.json',
    '/home/work/Dropshipping/service_account.json',
    '~/Downloads/service_account.json',
    '~/Desktop/service_account.json',
    os.path.expanduser('~/Downloads/service_account.json'),
    os.path.expanduser('~/Desktop/service_account.json'),
]

# Try to find the file
file_path = None
for path in possible_paths:
    expanded = os.path.expanduser(path)
    if os.path.exists(expanded):
        file_path = expanded
        break

if not file_path:
    print("❌ service_account.json not found in standard locations.")
    print("\nPlease copy your service_account.json to one of these locations:")
    for path in possible_paths:
        print(f"  - {os.path.expanduser(path)}")
    print("\nOr provide the path as an argument:")
    print("  python3 encode_service_account.py /path/to/your/service_account.json")
    sys.exit(1)

# Read the service account JSON file
with open(file_path, 'r') as f:
    service_account_json = f.read()

# Encode to base64
encoded = base64.b64encode(service_account_json.encode('utf-8')).decode('utf-8')

print("✅ Found service_account.json at:", file_path)
print("\n" + "=" * 80)
print("Base64 encoded service account:")
print("=" * 80)
print(encoded)
print("=" * 80)
print("\n📋 Copy this value and add it as a GitHub Secret named:")
print("   GOOGLE_SERVICE_ACCOUNT_BASE64")
print("\n💡 Also add it to your .env file as:")
print("   GOOGLE_SERVICE_ACCOUNT_BASE64=" + encoded[:50] + "...")
