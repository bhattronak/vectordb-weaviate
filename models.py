from typing import List, Optional

from pydantic import BaseModel, Field


class ImageMetadata(BaseModel):
    """Metadata for an uploaded image"""

    filename: str
    content_type: str
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = Field(default_factory=list)
    category: Optional[str] = None


class SimilarImageResponse(BaseModel):
    """Response model for similar image search"""

    image_id: str
    filename: str
    content_type: str
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = Field(default_factory=list)
    category: Optional[str] = None
    similarity_score: Optional[float] = Field(
        None, description="Similarity score (0-1, higher is more similar)"
    )
    image_base64: Optional[str] = Field(None, description="Base64 encoded image data")


class ImageUploadResponse(BaseModel):
    """Response model for image upload"""

    image_id: str
    filename: str
    message: str
    most_similar_image: Optional[SimilarImageResponse] = Field(
        None, description="Most similar image found in the database (if any)"
    )
