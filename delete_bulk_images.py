#!/usr/bin/env python3
"""
Script to delete 5% of images from Weaviate Cloud to free up disk space.
"""
import asyncio
import logging
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
os.environ['USE_LOCAL_WEAVIATE'] = 'false'  # Force cloud connection

from weaviate_client import WeaviateClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def delete_bulk_images(percentage: float = 0.05):
    """Delete a percentage of images from Weaviate"""
    
    weaviate_client = WeaviateClient()
    
    try:
        # Get current stats
        stats = await weaviate_client.get_stats()
        total_images = stats.get('total_images', 0)
        
        logger.info(f"Total images in Weaviate Cloud: {total_images}")
        
        # Calculate number to delete
        num_to_delete = int(total_images * percentage)
        logger.info(f"Will delete {num_to_delete} images ({percentage*100}%)")
        
        if num_to_delete == 0:
            logger.warning("No images to delete")
            return
        
        # Get image IDs to delete (fetch in batches)
        logger.info("Fetching image IDs...")
        collection = weaviate_client.client.collections.get(weaviate_client.collection_name)
        
        # Query to get IDs
        image_ids = []
        
        # Use GraphQL to fetch IDs efficiently
        gql_query = f"""
        {{
          Get {{
            Image(limit: {num_to_delete}) {{
              _additional {{
                id
              }}
            }}
          }}
        }}
        """
        
        logger.info("Executing GraphQL query to fetch image IDs...")
        result = weaviate_client.client.graphql_raw_query(gql_query)
        result_dict = result.get if hasattr(result, 'get') else result
        
        # Parse results
        if isinstance(result_dict, dict):
            objects = None
            if "Image" in result_dict:
                objects = result_dict["Image"]
            elif "data" in result_dict and "Get" in result_dict["data"] and "Image" in result_dict["data"]["Get"]:
                objects = result_dict["data"]["Get"]["Image"]
            
            if objects:
                image_ids = [obj["_additional"]["id"] for obj in objects]
        
        logger.info(f"Fetched {len(image_ids)} image IDs")
        
        if not image_ids:
            logger.error("Failed to fetch image IDs")
            return
        
        # Delete images in batches
        batch_size = 100
        deleted_count = 0
        failed_count = 0
        
        logger.info(f"Starting bulk deletion (batch size: {batch_size})...")
        
        for i in range(0, len(image_ids), batch_size):
            batch = image_ids[i:i+batch_size]
            logger.info(f"Deleting batch {i//batch_size + 1}/{(len(image_ids)-1)//batch_size + 1} ({len(batch)} images)...")
            
            for image_id in batch:
                try:
                    success = await weaviate_client.delete_image(image_id)
                    if success:
                        deleted_count += 1
                    else:
                        failed_count += 1
                except Exception as e:
                    logger.error(f"Failed to delete image {image_id}: {e}")
                    failed_count += 1
            
            # Log progress
            logger.info(f"Progress: {deleted_count}/{len(image_ids)} deleted, {failed_count} failed")
        
        # Final stats
        logger.info("=" * 60)
        logger.info(f"Deletion complete!")
        logger.info(f"Total deleted: {deleted_count}")
        logger.info(f"Total failed: {failed_count}")
        
        # Get updated stats
        final_stats = await weaviate_client.get_stats()
        final_total = final_stats.get('total_images', 0)
        logger.info(f"Images remaining: {final_total}")
        logger.info(f"Space freed: {total_images - final_total} images ({((total_images - final_total) / total_images * 100):.2f}%)")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Error during bulk deletion: {e}", exc_info=True)
    finally:
        weaviate_client.close()


if __name__ == "__main__":
    asyncio.run(delete_bulk_images(percentage=0.05))

