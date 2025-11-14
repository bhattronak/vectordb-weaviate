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

        return ImageUploadResponse(
            image_id=image_id,
            filename=file.filename,
            message="Image uploaded successfully",
            most_similar_image=None,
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


@app.post("/search-semantic", response_model=List[SimilarImageResponse])
async def search_semantic(query: str = Form(...), limit: int = Form(5)):
    """
    Semantic search for images using a text description.
    Uses the same CLIP model to embed text and find semantically similar images.
    
    Example queries:
    - "a dog playing in the park"
    - "sunset over mountains"
    - "red car"
    """
    if weaviate_client is None or image_embedder is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        # Generate text embedding using CLIP
        logger.info(f"Generating text embedding for query: {query}")
        embedding = await image_embedder.embed_text(query)

        # Find similar images using text embedding
        similar_images = await weaviate_client.find_similar_images(embedding=embedding, limit=limit)

        return similar_images

    except Exception as e:
        logger.error(f"Error in semantic search: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to perform semantic search: {str(e)}")


@app.post("/search-hybrid", response_model=List[SimilarImageResponse])
async def search_hybrid(
    file: UploadFile = File(...),
    query: Optional[str] = Form(None),
    limit: int = Form(5),
    image_weight: float = Form(0.5),
):
    """
    Hybrid search that combines both image and text embeddings.
    
    If an image is provided, it will be uploaded to the database first,
    then used for similarity search.
    
    Parameters:
    - file: Optional image to upload and search with
    - query: Optional text query
    - limit: Number of results to return
    - image_weight: Weight for image embedding (0.0-1.0). Text weight = 1 - image_weight
    
    At least one of file or query must be provided.
    If both are provided, their embeddings are combined using the specified weights.
    The uploaded image will be excluded from search results.
    """
    if weaviate_client is None or image_embedder is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    
    # Check if file is actually provided (has filename) or query is provided
    has_file = file and file.filename and file.filename.strip()
    has_query = query and query.strip()
    
    if not has_file and not has_query:
        raise HTTPException(
            status_code=400, 
            detail="At least one of 'file' or 'query' must be provided"
        )
    
    if image_weight < 0 or image_weight > 1:
        raise HTTPException(
            status_code=400,
            detail="image_weight must be between 0.0 and 1.0"
        )
    
    try:
        embeddings = []
        weights = []
        uploaded_image_id = None
        
        # Upload and get image embedding if provided
        if has_file:
            # Validate file type
            if not file.content_type or not file.content_type.startswith("image/"):
                raise HTTPException(status_code=400, detail="File must be an image")

            # Read image file
            image_bytes = await file.read()
            logger.info(f"Uploading image: {file.filename}")
            
            # Generate embedding
            embedding = await image_embedder.embed_image(image_bytes)
            
            # Prepare minimal metadata for uploaded image
            metadata = ImageMetadata(
                filename=file.filename or "uploaded_image.jpg",
                content_type=file.content_type,
                title=None,
                description=None,
                tags=[],
                category=None,
            )
            
            # Upload image to database
            uploaded_image_id = await weaviate_client.add_image(
                image_bytes=image_bytes, 
                embedding=embedding, 
                metadata=metadata
            )
            logger.info(f"Image uploaded with ID: {uploaded_image_id}")
            
            embeddings.append(embedding)
            weights.append(image_weight)
        
        # Get text embedding if provided
        if has_query:
            logger.info(f"Generating text embedding for query: {query}")
            text_embedding = await image_embedder.embed_text(query)
            embeddings.append(text_embedding)
            weights.append(1.0 - image_weight if has_file else 1.0)
        
        # Combine embeddings with weights
        import numpy as np
        combined_embedding = np.zeros(len(embeddings[0]))
        
        for emb, weight in zip(embeddings, weights):
            combined_embedding += np.array(emb) * weight
        
        # Normalize the combined embedding
        norm = np.linalg.norm(combined_embedding)
        if norm > 0:
            combined_embedding = combined_embedding / norm
        
        # Find similar images (exclude the uploaded image if present)
        similar_images = await weaviate_client.find_similar_images(
            embedding=combined_embedding.tolist(), 
            limit=limit + (1 if uploaded_image_id else 0),  # Get extra if we need to exclude one
            exclude_id=uploaded_image_id
        )
        
        # Ensure we return the requested number of results
        if uploaded_image_id and len(similar_images) > limit:
            similar_images = similar_images[:limit]

        return similar_images

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in hybrid search: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to perform hybrid search: {str(e)}")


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


@app.get("/embeddings/{image_id}")
async def get_embedding(image_id: str):
    """
    Retrieve the embedding vector for an image by its ID.
    
    Returns the embedding as a list of floats along with metadata about the vector.
    
    Parameters:
    - image_id: The unique identifier of the image
    
    Returns:
    - image_id: The ID of the image
    - embedding: The embedding vector (list of floats)
    - dimensions: The number of dimensions in the embedding
    
    Example:
    - GET /embeddings/{image_id}
    - Response: {"image_id": "...", "embedding": [0.1, 0.2, ...], "dimensions": 512}
    """
    if weaviate_client is None:
        raise HTTPException(status_code=503, detail="Service is still initializing")
    try:
        embedding = await weaviate_client.get_embedding(image_id)
        if embedding is None:
            raise HTTPException(status_code=404, detail="Image or embedding not found")
        
        return {
            "image_id": image_id,
            "embedding": embedding,
            "dimensions": len(embedding)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving embedding: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve embedding: {str(e)}")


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
    uvicorn.run(app, host="0.0.0.0", port=8002)
