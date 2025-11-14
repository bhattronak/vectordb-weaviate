#!/usr/bin/env python3
"""
Ultra-fast streaming image uploader - no upfront directory scan
"""
import asyncio
import aiohttp
import os
import time
import json
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('upload_ultra.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

API_URL = "http://localhost:8000/upload"
BASE_DIR = "/disk101/AKM_FILES/MyntraBackupImpetusML/MyntraDataPDP/MyntraData/myntra-products"
MAX_CONCURRENT = 50  # Reduced to prevent API overload
PROGRESS_FILE = "upload_progress.json"
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}

class Stats:
    def __init__(self):
        self.uploaded = 0
        self.failed = 0
        self.skipped = 0
        self.total_found = 0
        self.start_time = time.time()
        self.last_update = time.time()
        
    def update(self, success=None, skipped=False, found=False):
        if found:
            self.total_found += 1
        if skipped:
            self.skipped += 1
        elif success is not None:
            if success:
                self.uploaded += 1
            else:
                self.failed += 1
        
        # Print every 10 seconds
        if time.time() - self.last_update > 10:
            self.print_stats()
            self.last_update = time.time()
    
    def print_stats(self):
        elapsed = time.time() - self.start_time
        rate = self.uploaded / elapsed if elapsed > 0 else 0
        logger.info(
            f"Found: {self.total_found} | Uploaded: {self.uploaded} | "
            f"Failed: {self.failed} | Skipped: {self.skipped} | "
            f"Rate: {rate:.1f} img/s | Time: {elapsed/60:.1f}m"
        )

def load_uploaded():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r') as f:
                return set(json.load(f))
        except:
            pass
    return set()

def save_uploaded(uploaded):
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(list(uploaded), f)

async def upload_one(session, semaphore, filepath, category, product, stats, uploaded):
    """Upload a single image"""
    if filepath in uploaded:
        stats.update(skipped=True)
        return
    
    async with semaphore:
        try:
            with open(filepath, 'rb') as f:
                data = f.read()
            
            form = aiohttp.FormData()
            form.add_field('file', data, filename=os.path.basename(filepath), 
                          content_type='image/jpeg')
            form.add_field('category', category)
            form.add_field('title', product)
            
            async with session.post(API_URL, data=form, 
                                   timeout=aiohttp.ClientTimeout(total=60)) as resp:
                if resp.status == 200:
                    uploaded.add(filepath)
                    stats.update(success=True)
                else:
                    stats.update(success=False)
                    
        except Exception as e:
            stats.update(success=False)
            if stats.failed < 5:
                logger.warning(f"Upload error: {e}")

async def discover_and_upload():
    """Discover files and upload them in real-time"""
    logger.info("Starting upload process...")
    
    stats = Stats()
    uploaded = load_uploaded()
    logger.info(f"Loaded {len(uploaded)} previously uploaded files")
    
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    connector = aiohttp.TCPConnector(
        limit=MAX_CONCURRENT * 2,
        limit_per_host=MAX_CONCURRENT
    )
    
    pending_tasks = set()
    save_counter = 0
    
    try:
        async with aiohttp.ClientSession(connector=connector) as session:
            # Walk directory
            logger.info(f"Scanning: {BASE_DIR}")
            
            for root, dirs, files in os.walk(BASE_DIR):
                # Log progress through directories
                if stats.total_found % 1000 == 0 and stats.total_found > 0:
                    logger.info(f"Scanned {stats.total_found} images...")
                
                for filename in files:
                    ext = Path(filename).suffix.lower()
                    if ext not in IMAGE_EXTENSIONS:
                        continue
                    
                    filepath = os.path.join(root, filename)
                    stats.update(found=True)
                    
                    # Extract metadata from path
                    rel_path = os.path.relpath(filepath, BASE_DIR)
                    parts = rel_path.split(os.sep)
                    category = parts[0] if parts else "unknown"
                    product = parts[-2] if len(parts) > 2 else Path(filename).stem
                    
                    # Create upload task
                    task = asyncio.create_task(
                        upload_one(session, semaphore, filepath, category, 
                                 product, stats, uploaded)
                    )
                    pending_tasks.add(task)
                    task.add_done_callback(pending_tasks.discard)
                    
                    # Limit pending tasks
                    while len(pending_tasks) >= MAX_CONCURRENT * 20:
                        await asyncio.sleep(0.1)
                    
                    # Save progress periodically
                    save_counter += 1
                    if save_counter >= 1000:
                        save_uploaded(uploaded)
                        save_counter = 0
            
            # Wait for remaining tasks
            if pending_tasks:
                logger.info(f"Waiting for {len(pending_tasks)} remaining tasks...")
                await asyncio.gather(*pending_tasks, return_exceptions=True)
            
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        save_uploaded(uploaded)
        stats.print_stats()
        logger.info("DONE!")

if __name__ == "__main__":
    asyncio.run(discover_and_upload())

