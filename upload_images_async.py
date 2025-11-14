#!/usr/bin/env python3
"""
Fast async image uploader for Weaviate
Uploads images from Myntra dataset to the FastAPI endpoint
"""
import asyncio
import aiohttp
import os
import time
import json
from pathlib import Path
from typing import List, Tuple
import logging
from collections import defaultdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
API_URL = "http://localhost:8000/upload"
BASE_DIR = "/disk101/AKM_FILES/MyntraBackupImpetusML/MyntraDataPDP/MyntraData/myntra-products"
MAX_CONCURRENT = 50  # Number of concurrent uploads
PROGRESS_FILE = "upload_progress.json"
STATS_FILE = "upload_stats.json"
CHUNK_SIZE = 1000  # Save progress every N images

class UploadStats:
    def __init__(self):
        self.total = 0
        self.uploaded = 0
        self.failed = 0
        self.skipped = 0
        self.start_time = time.time()
        self.failed_files = []
        self.category_stats = defaultdict(int)
        
    def update(self, success: bool, category: str = None, filepath: str = None):
        if success:
            self.uploaded += 1
            if category:
                self.category_stats[category] += 1
        else:
            self.failed += 1
            if filepath:
                self.failed_files.append(filepath)
    
    def get_stats(self):
        elapsed = time.time() - self.start_time
        rate = self.uploaded / elapsed if elapsed > 0 else 0
        remaining = self.total - self.uploaded - self.failed - self.skipped
        eta = remaining / rate if rate > 0 else 0
        
        return {
            'total': self.total,
            'uploaded': self.uploaded,
            'failed': self.failed,
            'skipped': self.skipped,
            'remaining': remaining,
            'elapsed_seconds': elapsed,
            'rate_per_second': rate,
            'eta_seconds': eta,
            'category_stats': dict(self.category_stats)
        }
    
    def print_progress(self):
        stats = self.get_stats()
        logger.info(
            f"Progress: {self.uploaded}/{self.total} uploaded, "
            f"{self.failed} failed, {self.skipped} skipped, "
            f"{stats['rate_per_second']:.2f} img/s, "
            f"ETA: {stats['eta_seconds']/60:.1f} min"
        )

def load_progress():
    """Load progress from file"""
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r') as f:
                return set(json.load(f))
        except:
            return set()
    return set()

def save_progress(uploaded_files: set):
    """Save progress to file"""
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(list(uploaded_files), f)

def save_stats(stats: UploadStats):
    """Save statistics to file"""
    with open(STATS_FILE, 'w') as f:
        json.dump(stats.get_stats(), f, indent=2)

def find_all_images(base_dir: str) -> List[Tuple[str, str, str]]:
    """
    Find all image files in the directory
    Returns: List of (filepath, category, product_name) tuples
    """
    logger.info(f"Scanning directory: {base_dir}")
    images = []
    
    for root, dirs, files in os.walk(base_dir):
        for file in files:
            if file.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                filepath = os.path.join(root, file)
                
                # Extract category and product name from path
                rel_path = os.path.relpath(filepath, base_dir)
                parts = rel_path.split(os.sep)
                
                category = parts[0] if len(parts) > 0 else "unknown"
                product_name = parts[-2] if len(parts) > 2 else os.path.splitext(file)[0]
                
                images.append((filepath, category, product_name))
    
    logger.info(f"Found {len(images)} images")
    return images

async def upload_image(
    session: aiohttp.ClientSession,
    filepath: str,
    category: str,
    product_name: str,
    stats: UploadStats,
    uploaded_files: set,
    semaphore: asyncio.Semaphore
) -> bool:
    """Upload a single image to the API"""
    
    # Skip if already uploaded
    if filepath in uploaded_files:
        stats.skipped += 1
        return True
    
    async with semaphore:
        try:
            # Read image file
            with open(filepath, 'rb') as f:
                image_data = f.read()
            
            # Prepare form data
            form = aiohttp.FormData()
            form.add_field('file',
                          image_data,
                          filename=os.path.basename(filepath),
                          content_type='image/jpeg')
            form.add_field('category', category)
            form.add_field('title', product_name)
            form.add_field('description', f"{category} - {product_name}")
            
            # Upload with timeout
            async with session.post(API_URL, data=form, timeout=aiohttp.ClientTimeout(total=30)) as response:
                if response.status == 200:
                    stats.update(True, category, filepath)
                    uploaded_files.add(filepath)
                    return True
                else:
                    error_text = await response.text()
                    logger.warning(f"Failed to upload {filepath}: {response.status} - {error_text[:200]}")
                    stats.update(False, category, filepath)
                    return False
                    
        except asyncio.TimeoutError:
            logger.warning(f"Timeout uploading {filepath}")
            stats.update(False, category, filepath)
            return False
        except Exception as e:
            logger.error(f"Error uploading {filepath}: {str(e)}")
            stats.update(False, category, filepath)
            return False

async def upload_batch(
    images: List[Tuple[str, str, str]],
    stats: UploadStats,
    uploaded_files: set
):
    """Upload a batch of images concurrently"""
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    
    # Configure connector for connection pooling
    connector = aiohttp.TCPConnector(
        limit=MAX_CONCURRENT,
        limit_per_host=MAX_CONCURRENT,
        ttl_dns_cache=300
    )
    
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = []
        
        for i, (filepath, category, product_name) in enumerate(images):
            task = upload_image(
                session, filepath, category, product_name,
                stats, uploaded_files, semaphore
            )
            tasks.append(task)
            
            # Save progress periodically
            if (i + 1) % CHUNK_SIZE == 0:
                logger.info(f"Created {i + 1} tasks...")
        
        # Execute all uploads concurrently with progress updates
        logger.info(f"Starting upload of {len(tasks)} images...")
        
        for i, task in enumerate(asyncio.as_completed(tasks)):
            await task
            
            # Print progress every 100 images
            if (i + 1) % 100 == 0:
                stats.print_progress()
            
            # Save progress every CHUNK_SIZE images
            if (i + 1) % CHUNK_SIZE == 0:
                save_progress(uploaded_files)
                save_stats(stats)

async def main():
    """Main upload function"""
    logger.info("Starting image upload process...")
    
    # Load previous progress
    uploaded_files = load_progress()
    logger.info(f"Loaded {len(uploaded_files)} already uploaded files")
    
    # Find all images
    images = find_all_images(BASE_DIR)
    
    # Initialize stats
    stats = UploadStats()
    stats.total = len(images)
    stats.skipped = len([img for img in images if img[0] in uploaded_files])
    
    logger.info(f"Total images: {stats.total}")
    logger.info(f"Already uploaded: {stats.skipped}")
    logger.info(f"To upload: {stats.total - stats.skipped}")
    
    # Upload images
    try:
        await upload_batch(images, stats, uploaded_files)
    except KeyboardInterrupt:
        logger.info("Upload interrupted by user")
    except Exception as e:
        logger.error(f"Upload failed with error: {e}")
    finally:
        # Save final progress and stats
        save_progress(uploaded_files)
        save_stats(stats)
        
        # Print final statistics
        logger.info("=" * 80)
        logger.info("UPLOAD COMPLETE")
        logger.info("=" * 80)
        stats.print_progress()
        logger.info(f"Failed files: {stats.failed}")
        if stats.failed_files:
            logger.info(f"First 10 failed files: {stats.failed_files[:10]}")
        logger.info(f"Progress saved to: {PROGRESS_FILE}")
        logger.info(f"Statistics saved to: {STATS_FILE}")

if __name__ == "__main__":
    asyncio.run(main())

