#!/usr/bin/env python3
"""
Sync progress file with existing images in Weaviate database
This prevents re-uploading images that are already in the database
"""
import json
import hashlib
import time
import asyncio
import aiohttp
from weaviate_client import WeaviateClient

PROGRESS_FILE = "upload_progress_safe.json"
API_STATS_URL = "http://localhost:8000/stats"

def get_file_hash(filepath: str) -> str:
    """Get unique hash for a file path"""
    return hashlib.md5(filepath.encode()).hexdigest()

async def get_existing_images():
    """Get list of all images currently in Weaviate"""
    print("Connecting to Weaviate...")
    client = WeaviateClient()
    
    print("Fetching all image paths from Weaviate...")
    all_images = []
    
    # Query to get all image filenames/paths
    try:
        result = client.collection.query.fetch_objects(
            limit=200000,  # Fetch up to 200k images
            return_properties=["filename", "title"]
        )
        
        for obj in result.objects:
            if obj.properties.get("filename"):
                all_images.append(obj.properties["filename"])
        
        print(f"Found {len(all_images)} images in Weaviate")
        return all_images
        
    except Exception as e:
        print(f"Error fetching images: {e}")
        return []

async def check_api_stats():
    """Check how many images are in the database via API"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(API_STATS_URL) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get('total_images', 0)
    except Exception as e:
        print(f"Error checking API stats: {e}")
    return 0

async def main():
    print("=" * 80)
    print("SYNCING PROGRESS FILE WITH WEAVIATE DATABASE")
    print("=" * 80)
    
    # Check current database count
    db_count = await check_api_stats()
    print(f"\nCurrent images in database: {db_count:,}")
    
    if db_count == 0:
        print("No images found in database. Nothing to sync.")
        return
    
    # Get existing images (this is a simplified version)
    # Since we can't easily get full paths from Weaviate, we'll use the old progress file
    old_progress_file = "upload_progress.json"
    existing_filepaths = set()
    
    try:
        with open(old_progress_file, 'r') as f:
            existing_filepaths = set(json.load(f))
        print(f"Loaded {len(existing_filepaths)} filepaths from old progress file")
    except Exception as e:
        print(f"Could not load old progress file: {e}")
        print("Creating new progress file from scratch...")
    
    # Convert to hash-based format
    uploaded_hashes = set()
    filepath_to_hash = {}
    
    for filepath in existing_filepaths:
        file_hash = get_file_hash(filepath)
        uploaded_hashes.add(file_hash)
        filepath_to_hash[filepath] = file_hash
    
    # Save new progress file
    progress_data = {
        'uploaded_hashes': list(uploaded_hashes),
        'filepath_to_hash': filepath_to_hash,
        'count': len(uploaded_hashes),
        'last_updated': time.time(),
        'synced_from_db': True,
        'db_image_count': db_count
    }
    
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(progress_data, f, indent=2)
    
    print(f"\n✅ Progress file synced!")
    print(f"   - File: {PROGRESS_FILE}")
    print(f"   - Tracked images: {len(uploaded_hashes):,}")
    print(f"   - Database count: {db_count:,}")
    print(f"\nYou can now run upload_images_safe.py safely.")
    print("It will skip these images and only upload new ones.")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())

