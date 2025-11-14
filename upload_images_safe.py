#!/usr/bin/env python3
"""
Robust async image uploader with crash-safe progress tracking
- Never re-uploads images that are already in Weaviate
- Updates progress log after every upload
- Can resume safely after any crash
"""
import asyncio
import aiohttp
import os
import time
import json
import hashlib
from pathlib import Path
from typing import List, Tuple, Set
from collections import defaultdict
import logging
import fcntl

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upload_safe.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
API_URL = "http://localhost:8000/upload"
BASE_DIR = "/disk101/AKM_FILES/MyntraBackupImpetusML/MyntraDataPDP/MyntraData/myntra-products"
MAX_CONCURRENT = 50
PROGRESS_FILE = "upload_progress_safe.json"
STATS_FILE = "upload_stats_safe.json"
FAILED_FILES_LOG = "upload_failed_safe.log"

class ProgressTracker:
    """Thread-safe progress tracker with atomic writes"""
    
    def __init__(self, filename: str):
        self.filename = filename
        self.uploaded_hashes: Set[str] = set()
        self.filepath_to_hash = {}
        self.lock = asyncio.Lock()
        self._load()
    
    def _get_file_hash(self, filepath: str) -> str:
        """Get unique hash for a file path"""
        return hashlib.md5(filepath.encode()).hexdigest()
    
    def _load(self):
        """Load progress from file"""
        if os.path.exists(self.filename):
            try:
                with open(self.filename, 'r') as f:
                    data = json.load(f)
                    self.uploaded_hashes = set(data.get('uploaded_hashes', []))
                    self.filepath_to_hash = data.get('filepath_to_hash', {})
                logger.info(f"Loaded {len(self.uploaded_hashes)} uploaded files from progress")
            except Exception as e:
                logger.error(f"Error loading progress: {e}")
                self.uploaded_hashes = set()
                self.filepath_to_hash = {}
    
    async def save(self):
        """Save progress atomically"""
        async with self.lock:
            try:
                # Write to temporary file first
                temp_file = f"{self.filename}.tmp"
                with open(temp_file, 'w') as f:
                    json.dump({
                        'uploaded_hashes': list(self.uploaded_hashes),
                        'filepath_to_hash': self.filepath_to_hash,
                        'count': len(self.uploaded_hashes),
                        'last_updated': time.time()
                    }, f)
                
                # Atomic rename
                os.replace(temp_file, self.filename)
            except Exception as e:
                logger.error(f"Error saving progress: {e}")
    
    async def mark_uploaded(self, filepath: str):
        """Mark a file as uploaded"""
        async with self.lock:
            file_hash = self._get_file_hash(filepath)
            self.uploaded_hashes.add(file_hash)
            self.filepath_to_hash[filepath] = file_hash
        
        # Save immediately after each upload
        await self.save()
    
    def is_uploaded(self, filepath: str) -> bool:
        """Check if a file was already uploaded"""
        file_hash = self._get_file_hash(filepath)
        return file_hash in self.uploaded_hashes

class UploadStats:
    def __init__(self):
        self.total = 0
        self.uploaded = 0
        self.failed = 0
        self.skipped = 0
        self.start_time = time.time()
        self.category_stats = defaultdict(int)
        self.lock = asyncio.Lock()
    
    async def increment_uploaded(self, category: str = None):
        async with self.lock:
            self.uploaded += 1
            if category:
                self.category_stats[category] += 1
    
    async def increment_failed(self):
        async with self.lock:
            self.failed += 1
    
    async def increment_skipped(self):
        async with self.lock:
            self.skipped += 1
    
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
            'eta_minutes': eta / 60,
            'category_stats': dict(self.category_stats)
        }
    
    def print_progress(self):
        stats = self.get_stats()
        logger.info(
            f"Progress: {self.uploaded}/{self.total} uploaded, "
            f"{self.failed} failed, {self.skipped} skipped, "
            f"{stats['rate_per_second']:.2f} img/s, "
            f"ETA: {stats['eta_minutes']:.1f} min"
        )

def find_all_images(base_dir: str) -> List[Tuple[str, str, str]]:
    """Find all image files in the directory"""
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
    progress: ProgressTracker,
    semaphore: asyncio.Semaphore
) -> bool:
    """Upload a single image to the API"""
    
    # Skip if already uploaded
    if progress.is_uploaded(filepath):
        await stats.increment_skipped()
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
                    await stats.increment_uploaded(category)
                    await progress.mark_uploaded(filepath)
                    return True
                else:
                    error_text = await response.text()
                    logger.warning(f"Failed to upload {filepath}: {response.status}")
                    await stats.increment_failed()
                    
                    # Log failed file
                    with open(FAILED_FILES_LOG, 'a') as f:
                        f.write(f"{filepath}\t{response.status}\t{error_text[:100]}\n")
                    return False
                    
        except asyncio.TimeoutError:
            logger.warning(f"Timeout uploading {filepath}")
            await stats.increment_failed()
            with open(FAILED_FILES_LOG, 'a') as f:
                f.write(f"{filepath}\tTIMEOUT\n")
            return False
        except Exception as e:
            logger.error(f"Error uploading {filepath}: {str(e)}")
            await stats.increment_failed()
            with open(FAILED_FILES_LOG, 'a') as f:
                f.write(f"{filepath}\tERROR\t{str(e)}\n")
            return False

async def upload_batch(
    images: List[Tuple[str, str, str]],
    stats: UploadStats,
    progress: ProgressTracker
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
        
        for filepath, category, product_name in images:
            task = upload_image(
                session, filepath, category, product_name,
                stats, progress, semaphore
            )
            tasks.append(task)
        
        logger.info(f"Starting upload of {len(tasks)} images...")
        
        # Execute all uploads concurrently with progress updates
        for i, task in enumerate(asyncio.as_completed(tasks)):
            await task
            
            # Print progress every 100 images
            if (i + 1) % 100 == 0:
                stats.print_progress()

async def save_stats_periodically(stats: UploadStats, interval: int = 10):
    """Save statistics periodically"""
    while True:
        await asyncio.sleep(interval)
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(stats.get_stats(), f, indent=2)
        except Exception as e:
            logger.error(f"Error saving stats: {e}")

async def main():
    """Main upload function"""
    logger.info("=" * 80)
    logger.info("STARTING SAFE IMAGE UPLOAD")
    logger.info("=" * 80)
    
    # Initialize progress tracker
    progress = ProgressTracker(PROGRESS_FILE)
    
    # Find all images
    images = find_all_images(BASE_DIR)
    
    # Initialize stats
    stats = UploadStats()
    stats.total = len(images)
    
    # Count already uploaded
    already_uploaded = sum(1 for img in images if progress.is_uploaded(img[0]))
    stats.skipped = already_uploaded
    
    logger.info(f"Total images: {stats.total:,}")
    logger.info(f"Already uploaded: {already_uploaded:,}")
    logger.info(f"To upload: {stats.total - already_uploaded:,}")
    logger.info(f"Progress file: {PROGRESS_FILE}")
    logger.info(f"Failed files log: {FAILED_FILES_LOG}")
    logger.info("=" * 80)
    
    # Start periodic stats saving
    stats_task = asyncio.create_task(save_stats_periodically(stats))
    
    # Upload images
    try:
        await upload_batch(images, stats, progress)
    except KeyboardInterrupt:
        logger.info("Upload interrupted by user")
    except Exception as e:
        logger.error(f"Upload failed with error: {e}", exc_info=True)
    finally:
        # Cancel stats task
        stats_task.cancel()
        
        # Save final progress and stats
        await progress.save()
        with open(STATS_FILE, 'w') as f:
            json.dump(stats.get_stats(), f, indent=2)
        
        # Print final statistics
        logger.info("=" * 80)
        logger.info("UPLOAD SESSION ENDED")
        logger.info("=" * 80)
        stats.print_progress()
        logger.info(f"Progress saved to: {PROGRESS_FILE}")
        logger.info(f"Statistics saved to: {STATS_FILE}")
        logger.info(f"Failed files logged to: {FAILED_FILES_LOG}")
        logger.info("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())

