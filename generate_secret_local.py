#!/usr/bin/env python3
"""
Run this locally on your machine to generate the base64 string for GitHub.
Place your service_account.json in the same directory first.
"""
import base64
import json

with open('service_account.json', 'r') as f:
    data = f.read()

encoded = base64.b64encode(data.encode()).decode()
print(encoded)
