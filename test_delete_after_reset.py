#!/usr/bin/env python3
"""
Test deletion after resetting shard to READY status
"""
import asyncio
import logging
import os
from dotenv import load_dotenv

load_dotenv()
os.environ['USE_LOCAL_WEAVIATE'] = 'false'

from weaviate_client import WeaviateClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_deletion():
    """Test deleting 10 images to verify write access is restored"""
    
    weaviate_client = WeaviateClient()
    
    try:
        # Get stats
        stats = await weaviate_client.get_stats()
        logger.info(f"Current total images: {stats.get('total_images', 0)}")
        
        # Fetch 10 image IDs
        logger.info("Fetching 10 image IDs to delete...")
        collection = weaviate_client.client.collections.get(weaviate_client.collection_name)
        
        gql_query = """
        {
          Get {
            Image(limit: 10) {
              _additional {
                id
              }
              filename
            }
          }
        }
        """
        
        result = weaviate_client.client.graphql_raw_query(gql_query)
        result_dict = result.get if hasattr(result, 'get') else result
        
        image_ids = []
        if isinstance(result_dict, dict):
            objects = None
            if "Image" in result_dict:
                objects = result_dict["Image"]
            elif "data" in result_dict and "Get" in result_dict["data"]:
                objects = result_dict["data"]["Get"]["Image"]
            
            if objects:
                image_ids = [(obj["_additional"]["id"], obj.get("filename", "unknown")) for obj in objects]
        
        logger.info(f"Found {len(image_ids)} images to test deletion")
        
        if not image_ids:
            logger.error("No images found to delete")
            return
        
        # Try deleting them
        success_count = 0
        failed_count = 0
        
        for image_id, filename in image_ids:
            try:
                logger.info(f"Deleting image: {filename} ({image_id})")
                success = await weaviate_client.delete_image(image_id)
                if success:
                    success_count += 1
                    logger.info(f"  ✅ Deleted successfully")
                else:
                    failed_count += 1
                    logger.error(f"  ❌ Delete failed (returned False)")
            except Exception as e:
                failed_count += 1
                logger.error(f"  ❌ Delete failed with error: {e}")
        
        # Final stats
        logger.info("=" * 60)
        logger.info(f"Test Results:")
        logger.info(f"  Successfully deleted: {success_count}/10")
        logger.info(f"  Failed: {failed_count}/10")
        
        if success_count > 0:
            logger.info("\n✅ SUCCESS! Write access restored on Weaviate Cloud!")
            logger.info("You can now upload and delete data normally.")
        else:
            logger.error("\n❌ FAILED! Shard may have returned to read-only mode.")
            logger.error("This likely means disk space still exceeds threshold.")
            logger.error("Contact Weaviate Cloud support to increase storage.")
        
        # Check updated stats
        final_stats = await weaviate_client.get_stats()
        logger.info(f"\nFinal total images: {final_stats.get('total_images', 0)}")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Error during test: {e}", exc_info=True)
    finally:
        weaviate_client.close()


if __name__ == "__main__":
    asyncio.run(test_deletion())


