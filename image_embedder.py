import io
import logging
from typing import List

import numpy as np
import torch
from PIL import Image

logger = logging.getLogger(__name__)


class ImageEmbedder:
    """Generate embeddings for images using CLIP model"""

    def __init__(self):
        # Determine device first
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        try:
            # Try to use CLIP from sentence-transformers
            from sentence_transformers import SentenceTransformer

            # Use CLIP model for image embeddings
            # This model can handle both images and text
            self.model = SentenceTransformer("clip-ViT-B-32")
            logger.info(f"Initialized CLIP model on device: {self.device}")
        except ImportError:
            try:
                # Fallback to transformers library
                from transformers import CLIPModel, CLIPProcessor

                self.model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
                self.processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
                self.model.to(self.device)
                self.model.eval()
                self.use_transformers = True
                logger.info(f"Initialized CLIP model (transformers) on device: {self.device}")
            except ImportError:
                logger.error("Neither sentence-transformers nor transformers library found")
                raise ImportError(
                    "Please install either 'sentence-transformers' or 'transformers' library. "
                    "Run: pip install sentence-transformers"
                )

    async def embed_image(self, image_bytes: bytes) -> List[float]:
        """
        Generate embedding for an image

        Args:
            image_bytes: Raw image bytes

        Returns:
            List of floats representing the image embedding
        """
        try:
            # Load image from bytes
            image = Image.open(io.BytesIO(image_bytes))

            # Convert to RGB if necessary
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Generate embedding
            if hasattr(self, "use_transformers") and self.use_transformers:
                # Using transformers library
                inputs = self.processor(images=image, return_tensors="pt").to(self.device)
                with torch.no_grad():
                    image_features = self.model.get_image_features(**inputs)
                    embedding = image_features.cpu().numpy()[0].tolist()
            else:
                # Using sentence-transformers
                embedding = self.model.encode(image, convert_to_numpy=True).tolist()

            return embedding

        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise

    async def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for text using the same CLIP model
        
        Args:
            text: Text string to embed
            
        Returns:
            List of floats representing the text embedding
        """
        try:
            # Generate embedding
            if hasattr(self, "use_transformers") and self.use_transformers:
                # Using transformers library
                inputs = self.processor(text=[text], return_tensors="pt", padding=True).to(self.device)
                with torch.no_grad():
                    text_features = self.model.get_text_features(**inputs)
                    embedding = text_features.cpu().numpy()[0].tolist()
            else:
                # Using sentence-transformers - encode text directly
                embedding = self.model.encode(text, convert_to_numpy=True).tolist()
            
            return embedding
            
        except Exception as e:
            logger.error(f"Failed to generate text embedding: {e}")
            raise

    def get_embedding_dimension(self) -> int:
        """Get the dimension of the embeddings"""
        # CLIP ViT-B/32 produces 512-dimensional embeddings
        return 512
