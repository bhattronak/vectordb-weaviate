#!/usr/bin/env python3
"""
Script to check and reset read-only status on Weaviate Cloud shards.
Based on: https://weaviate.io/developers/weaviate/manage-data/read-at-scale#shards-api
"""
import requests
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Weaviate Cloud configuration
WEAVIATE_URL = f"https://{os.getenv('WEAVIATE_REST_ENDPOINT', 'yb5wkhpir2a5nj7l3qmxiq.c0.asia-southeast1.gcp.weaviate.cloud')}"
API_KEY = os.getenv('WEAVIATE_API_KEY', 'azNhcDBFZGdSMFloTHU4WV95ZUM2R0xteUJzelNjaTJKTVNHM01QdXNJZEtkdDM4SzdLSGVJRTBIQllnPV92MjAw')

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

COLLECTION_NAME = "Image"


def check_shard_status():
    """Check the status of all shards for the Image collection"""
    print(f"Checking shard status for collection: {COLLECTION_NAME}")
    print("=" * 60)
    
    url = f"{WEAVIATE_URL}/v1/schema/{COLLECTION_NAME}/shards"
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        shards = response.json()
        print(f"Found {len(shards)} shard(s):\n")
        
        readonly_shards = []
        
        for shard in shards:
            shard_name = shard.get('name', 'unknown')
            status = shard.get('status', 'unknown')
            
            print(f"Shard: {shard_name}")
            print(f"  Status: {status}")
            print(f"  Object Count: {shard.get('objectCount', 'N/A')}")
            
            # Check if read-only
            if status == "READONLY":
                readonly_shards.append(shard_name)
                print(f"  ⚠️  WARNING: This shard is READ-ONLY!")
            
            print()
        
        return readonly_shards
        
    except requests.exceptions.RequestException as e:
        print(f"Error checking shard status: {e}")
        if hasattr(e.response, 'text'):
            print(f"Response: {e.response.text}")
        return []


def reset_shard_readonly_status(shard_name):
    """Reset a shard from read-only to ready status"""
    print(f"\nResetting shard '{shard_name}' to READY status...")
    
    url = f"{WEAVIATE_URL}/v1/schema/{COLLECTION_NAME}/shards/{shard_name}"
    
    payload = {
        "status": "READY"
    }
    
    try:
        response = requests.put(url, headers=headers, json=payload)
        response.raise_for_status()
        
        print(f"✅ Successfully reset shard '{shard_name}' to READY status!")
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error resetting shard '{shard_name}': {e}")
        if hasattr(e.response, 'text'):
            print(f"Response: {e.response.text}")
        return False


def main():
    print("=" * 60)
    print("Weaviate Shard Read-Only Status Reset Tool")
    print("=" * 60)
    print(f"Target: {WEAVIATE_URL}")
    print(f"Collection: {COLLECTION_NAME}\n")
    
    # Step 1: Check shard status
    readonly_shards = check_shard_status()
    
    if not readonly_shards:
        print("✅ No read-only shards found. All shards are operational!")
        return
    
    print("=" * 60)
    print(f"Found {len(readonly_shards)} read-only shard(s): {', '.join(readonly_shards)}")
    print("=" * 60)
    
    # Step 2: Ask for confirmation
    print("\n⚠️  WARNING: Only reset shards if disk space has been increased!")
    print("⚠️  Otherwise, shards will immediately return to read-only mode.\n")
    
    response = input("Do you want to reset these shards to READY status? (yes/no): ").strip().lower()
    
    if response not in ['yes', 'y']:
        print("Aborted. No changes made.")
        return
    
    # Step 3: Reset each read-only shard
    print("\nResetting shards...")
    print("=" * 60)
    
    success_count = 0
    for shard_name in readonly_shards:
        if reset_shard_readonly_status(shard_name):
            success_count += 1
    
    print("=" * 60)
    print(f"\nReset complete: {success_count}/{len(readonly_shards)} shards successfully reset")
    
    # Step 4: Verify status
    print("\nVerifying shard status...")
    print("=" * 60)
    check_shard_status()


if __name__ == "__main__":
    main()

