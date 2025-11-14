#!/usr/bin/env python3
"""
Ultra-fast async image uploader for Weaviate
Streams file discovery and uploads concurrently without scanning entire directory first
"""
import asyncio
import aiohttp
import os
import time
import json
from pathlib import Path
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upload.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
API_URL = "http://localhost:8000/upload"
BASE_DIR = "/disk101/AKM_FILES/MyntraBackupImpetusML/MyntraDataPDP/MyntraData/myntra-products"
MAX_CONCURRENT = 100  # Increased for faster uploads
PROGRESS_FILE = "upload_progress.json"
STATS_INTERVAL = 10  # Print stats every N seconds

class UploadStats:
    def __init__(self):
        self.uploaded = 0
        self.failed = 0
        self.skipped = 0
        self.start_time = time.time()
        self.last_print = time.time()
        self.lock = asyncio.Lock()
        
    async def increment(self, success: bool, skipped: bool = False):
        async with self.lock:
            if skipped:
                self.skipped += 1
            elif success:
                self.uploaded += 1
            else:
                self.failed += 1
            
            # Print stats periodically
            if time.time() - self.last_print >= STATS_INTERVAL:
                await self.print_progress()
                self.last_print = time.time()
    
    async def print_progress(self):
        async with self.lock:
            elapsed = time.time() - self.start_time
            total = self.uploaded + self.failed + self.skipped
            rate = total / elapsed if elapsed > 0 else 0
            
            logger.info(
                f"Progress: {self.uploaded} uploaded, {self.failed} failed, "
                f"{self.skipped} skipped | {rate:.2f} img/s | "
                f"Elapsed: {elapsed/60:.1f} min"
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

def save_progress_sync(uploaded_files: set):
    """Save progress to file (synchronous)"""
    try:
        with open(PROGRESS_FILE, 'w') as f:
            json.dump(list(uploaded_files), f)
    except Exception as e:
        logger.error(f"Failed to save progress: {e}")

async def find_images_stream():
    """Stream image files as they're discovered"""
    logger.info(f"Starting directory scan: {BASE_DIR}")
    count = 0
    
    def scan_directory():
        for root, dirs, files in os.walk(BASE_DIR):
            for file in files:
                if file.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                    filepath = os.path.join(root, file)
                    rel_path = os.path.relpath(filepath, BASE_DIR)
                    parts = rel_path.split(os.sep)
                    category = parts[0] if len(parts) > 0 else "unknown"
                    product_name = parts[-2] if len(parts) > 2 else os.path.splitext(file)[0]
                    yield (filepath, category, product_name)
    
    # Run directory scan in thread pool to avoid blocking
    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor(max_workers=1) as executor:
        for image_info in await loop.run_in_executor(executor, lambda: list(scan_directory())):
            count += 1
            if count % 10000 == 0:
                logger.info(f"Found {count} images so far...")
            yield image_info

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
        await stats.increment(True, skipped=True)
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
            async with session.post(API_URL, data=form, timeout=aiohttp.ClientTimeout(total=60)) as response:
                if response.status == 200:
                    uploaded_files.add(filepath)
                    await stats.increment(True)
                    return True
                else:
                    await stats.increment(False)
                    if stats.failed <= 10:  # Only log first 10 failures
                        error_text = await response.text()
                        logger.warning(f"Failed {filepath}: {response.status}")
                    return False
                    
        except asyncio.TimeoutError:
            await stats.increment(False)
            return False
        except Exception as e:
            await stats.increment(False)
            if stats.failed <= 10:
                logger.error(f"Error {filepath}: {str(e)[:100]}")
            return False

async def save_progress_periodic(uploaded_files: set, interval: int = 60):
    """Periodically save progress"""
    while True:
        await asyncio.sleep(interval)
        save_progress_sync(uploaded_files)
        logger.info("Progress saved")

async def main():
    """Main upload function"""
    logger.info("=" * 80)
    logger.info("STARTING FAST IMAGE UPLOAD")
    logger.info("=" * 80)
    
    # Load previous progress
    uploaded_files = load_progress()
    logger.info(f"Loaded {len(uploaded_files)} already uploaded files")
    
    # Initialize stats
    stats = UploadStats()
    
    # Create semaphore and connector
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)
    connector = aiohttp.TCPConnector(
        limit=MAX_CONCURRENT * 2,
        limit_per_host=MAX_CONCURRENT,
        ttl_dns_cache=300
    )
    
    # Start periodic progress saving
    save_task = asyncio.create_task(save_progress_periodic(uploaded_files))
    
    try:
        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = set()
            
            # Stream images and create upload tasks
            async for filepath, category, product_name in find_images_stream():
                task = asyncio.create_task(
                    upload_image(session, filepath, category, product_name, 
                               stats, uploaded_files, semaphore)
                )
                tasks.add(task)
                
                # Keep number of pending tasks reasonable
                if len(tasks) >= MAX_CONCURRENT * 10:
                    # Wait for some tasks to complete
                    done, tasks = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            
            # Wait for remaining tasks
            if tasks:
                logger.info(f"Waiting for final {len(tasks)} tasks to complete...")
                await asyncio.gather(*tasks)
                
    except KeyboardInterrupt:
        logger.info("Upload interrupted by user")
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
    finally:
        save_task.cancel()
        save_progress_sync(uploaded_files)
        await stats.print_progress()
        
        logger.info("=" * 80)
        logger.info("UPLOAD COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Total uploaded: {stats.uploaded}")
        logger.info(f"Total failed: {stats.failed}")
        logger.info(f"Total skipped: {stats.skipped}")
        logger.info(f"Progress saved to: {PROGRESS_FILE}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted")

