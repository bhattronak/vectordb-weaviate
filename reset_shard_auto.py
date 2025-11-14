#!/usr/bin/env python3
"""
Automatically reset read-only shards without user prompt.
"""
import requests
import os
from dotenv import load_dotenv

load_dotenv()

WEAVIATE_URL = f"https://{os.getenv('WEAVIATE_REST_ENDPOINT')}"
API_KEY = os.getenv('WEAVIATE_API_KEY')

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

COLLECTION_NAME = "Image"
SHARD_NAME = "RPrXTHcjr0mb"  # The read-only shard

print("=" * 60)
print("Resetting Shard to READY Status")
print("=" * 60)
print(f"Target: {WEAVIATE_URL}")
print(f"Collection: {COLLECTION_NAME}")
print(f"Shard: {SHARD_NAME}\n")

url = f"{WEAVIATE_URL}/v1/schema/{COLLECTION_NAME}/shards/{SHARD_NAME}"
payload = {"status": "READY"}

try:
    print(f"Attempting to reset shard '{SHARD_NAME}' to READY...")
    response = requests.put(url, headers=headers, json=payload)
    
    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {response.text}\n")
    
    if response.status_code == 200:
        print("✅ SUCCESS! Shard reset to READY status")
        print("\nNow try uploading or deleting data again.")
    else:
        print("❌ FAILED to reset shard")
        print("\nPossible reasons:")
        print("1. Disk space still exceeds threshold (contact Weaviate support)")
        print("2. Insufficient permissions")
        print("3. Cloud instance configuration locked")
        
except Exception as e:
    print(f"❌ Error: {e}")
    
print("=" * 60)

