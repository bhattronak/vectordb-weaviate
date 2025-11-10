import base64
import logging
import os
from typing import List, Optional

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response

from image_embedder import ImageEmbedder
from models import ImageMetadata, ImageUploadResponse, SimilarImageResponse
from weaviate_client import WeaviateClient

# Load environment variables from .env file
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Image Similarity Search API",
    description="Upload images and find similar images using Weaviate vector database",
    version="1.0.0",
)

# Initialize clients (will be initialized on startup)
weaviate_client = None
image_embedder = None


@app.on_event("startup")
async def startup_event():
    """Initialize clients and Weaviate schema on startup"""
    global weaviate_client, image_embedder
    try:
        logger.info("Initializing Weaviate client...")
        weaviate_client = WeaviateClient()
        logger.info("Weaviate client initialized")
        await weaviate_client.initialize_schema()
        logger.info("Weaviate schema initialized successfully")
        logger.info(
            "Initializing image embedder (this may take a moment to download CLIP model)..."
        )
        image_embedder = ImageEmbedder()
        logger.info("Image embedder initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize: {e}", exc_info=True)
        raise


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Image Similarity Search API is running"}


@app.get("/health")
async def health():
    """Health check endpoint"""
    try:
        if weaviate_client is None:
            return {"status": "initializing", "weaviate_ready": False}
        is_ready = await weaviate_client.is_ready()
        return {"status": "healthy" if is_ready else "unhealthy", "weaviate_ready": is_ready}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


@app.post("/upload", response_model=ImageUploadResponse)
async def upload_image(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
):
    """
    Upload an image with optional metadata.
    The image will be embedded and stored in Weaviate.
    Returns the most similar image from the database.
    """
    if weaviate_client is None or image_embedder is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        # Validate file type
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="File must be an image")

        # Read image file
        image_bytes = await file.read()

        # Generate embedding
        logger.info(f"Generating embedding for image: {file.filename}")
        embedding = await image_embedder.embed_image(image_bytes)

        # Prepare metadata
        metadata = ImageMetadata(
            filename=file.filename,
            content_type=file.content_type,
            title=title,
            description=description,
            tags=tags.split(",") if tags else [],
            category=category,
        )

        # Store in Weaviate
        logger.info("Storing image in Weaviate")
        image_id = await weaviate_client.add_image(
            image_bytes=image_bytes, embedding=embedding, metadata=metadata
        )

        # Find most similar image (excluding the one we just uploaded)
        logger.info("Searching for similar images")
        similar_images = await weaviate_client.find_similar_images(
            embedding=embedding, limit=1, exclude_id=image_id
        )

        return ImageUploadResponse(
            image_id=image_id,
            filename=file.filename,
            message="Image uploaded successfully",
            most_similar_image=similar_images[0] if similar_images else None,
        )

    except Exception as e:
        logger.error(f"Error uploading image: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to upload image: {str(e)}")


@app.post("/upload-batch")
async def upload_images_batch(
    files: List[UploadFile] = File(...), metadata: Optional[str] = Form(None)
):
    """
    Upload multiple images at once with optional metadata.
    Metadata should be a JSON string with keys matching filenames.
    """
    if weaviate_client is None or image_embedder is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    results = []

    for file in files:
        try:
            # Read image file
            image_bytes = await file.read()

            # Generate embedding
            embedding = await image_embedder.embed_image(image_bytes)

            # Parse metadata if provided
            import json

            file_metadata = {}
            if metadata:
                try:
                    metadata_dict = json.loads(metadata)
                    file_metadata = metadata_dict.get(file.filename, {})
                except json.JSONDecodeError:
                    pass

            # Prepare metadata object
            image_metadata = ImageMetadata(
                filename=file.filename,
                content_type=file.content_type,
                title=file_metadata.get("title"),
                description=file_metadata.get("description"),
                tags=file_metadata.get("tags", []),
                category=file_metadata.get("category"),
            )

            # Store in Weaviate
            image_id = await weaviate_client.add_image(
                image_bytes=image_bytes, embedding=embedding, metadata=image_metadata
            )

            results.append({"filename": file.filename, "image_id": image_id, "status": "success"})

        except Exception as e:
            logger.error(f"Error uploading {file.filename}: {e}")
            results.append({"filename": file.filename, "status": "error", "error": str(e)})

    return {"results": results, "total": len(results)}


@app.post("/search", response_model=List[SimilarImageResponse])
async def search_similar_images(file: UploadFile = File(...), limit: int = Form(5)):
    """
    Search for similar images by uploading a query image.
    Returns the most similar images from the database.
    """
    if weaviate_client is None or image_embedder is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        # Validate file type
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="File must be an image")

        # Read image file
        image_bytes = await file.read()

        # Generate embedding
        embedding = await image_embedder.embed_image(image_bytes)

        # Find similar images
        similar_images = await weaviate_client.find_similar_images(embedding=embedding, limit=limit)

        return similar_images

    except Exception as e:
        logger.error(f"Error searching for similar images: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to search images: {str(e)}")


@app.get("/images/{image_id}")
async def get_image(image_id: str):
    """Retrieve image metadata and base64 data by ID"""
    if weaviate_client is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        image_data = await weaviate_client.get_image(image_id)
        if not image_data:
            raise HTTPException(status_code=404, detail="Image not found")
        return image_data
    except Exception as e:
        logger.error(f"Error retrieving image: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve image: {str(e)}")


@app.get("/download/{image_id}")
async def download_image(image_id: str):
    """
    Download the actual image file by its ID.

    Returns the image file directly (not JSON) that can be saved or displayed.
    The filename and content type are preserved from the original upload.

    Example:
    - Browser: http://localhost:8000/download/{image_id}
    - curl: curl -O -J "http://localhost:8000/download/{image_id}"
    - Python:
      ```python
      response = requests.get(f"http://localhost:8000/download/{image_id}")
      with open("downloaded_image.png", "wb") as f:
          f.write(response.content)
      ```
    """
    if weaviate_client is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        # Get image data
        image_data = await weaviate_client.get_image(image_id)
        if not image_data:
            raise HTTPException(status_code=404, detail="Image not found")

        # Decode base64 image
        image_base64 = image_data.get("image_base64", "")
        if not image_base64:
            raise HTTPException(status_code=404, detail="Image data not found")

        try:
            image_bytes = base64.b64decode(image_base64)
        except Exception as e:
            logger.error(f"Failed to decode base64 image: {e}")
            raise HTTPException(status_code=500, detail="Failed to decode image data")

        # Get metadata
        content_type = image_data.get("content_type", "image/png")
        filename = image_data.get("filename", f"image_{image_id}.png")

        # Return image file
        return Response(
            content=image_bytes,
            media_type=content_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading image: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to download image: {str(e)}")


@app.delete("/images/{image_id}")
async def delete_image(image_id: str):
    """Delete an image by its ID"""
    if weaviate_client is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        success = await weaviate_client.delete_image(image_id)
        if not success:
            raise HTTPException(status_code=404, detail="Image not found")
        return {"message": "Image deleted successfully", "image_id": image_id}
    except Exception as e:
        logger.error(f"Error deleting image: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to delete image: {str(e)}")


@app.get("/search-by-metadata", response_model=List[SimilarImageResponse])
async def search_by_metadata(
    title: Optional[str] = None,
    description: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[str] = None,
    filename: Optional[str] = None,
    limit: int = 10,
):
    """
    Search images by metadata fields (title, description, category, tags, filename).
    All parameters are optional - provide any combination to filter results.

    Parameters:
    - title: Search for images with title containing this text (case-insensitive, partial match)
    - description: Search for images with description containing this text (case-insensitive, partial match)
    - category: Filter by exact category match
    - tags: Comma-separated tags to search for (finds images with any of these tags)
    - filename: Search for images with filename containing this text (case-insensitive, partial match)
    - limit: Maximum number of results (default: 10)

    Examples:
    - /search-by-metadata?title=sunset
    - /search-by-metadata?category=photography
    - /search-by-metadata?tags=nature,landscape
    - /search-by-metadata?filename=IMG_001
    - /search-by-metadata?title=beach&category=vacation&limit=20
    - /search-by-metadata?description=mountain&tags=hiking

    Note: Multiple parameters are combined with AND logic.
    """
    if weaviate_client is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")

    # Check if at least one search parameter is provided
    if not any([title, description, category, tags, filename]):
        raise HTTPException(
            status_code=400,
            detail="At least one search parameter (title, description, category, tags, or filename) is required",
        )

    try:
        # Parse tags if provided
        tags_list = [t.strip() for t in tags.split(",")] if tags else None

        # Execute search
        results = await weaviate_client.search_by_metadata(
            title=title,
            description=description,
            category=category,
            tags=tags_list,
            filename=filename,
            limit=limit,
        )

        logger.info(f"Metadata search returned {len(results)} results")
        return results

    except Exception as e:
        logger.error(f"Error searching by metadata: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to search by metadata: {str(e)}")


@app.get("/stats")
async def get_stats():
    """Get database statistics"""
    if weaviate_client is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        stats = await weaviate_client.get_stats()
        return stats
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
