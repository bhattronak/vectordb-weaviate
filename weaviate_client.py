import base64
import logging
import os
from typing import Any, Dict, List, Optional

import weaviate
from dotenv import load_dotenv
from weaviate.classes.config import Configure, DataType, Property

from models import ImageMetadata, SimilarImageResponse

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)


class WeaviateClient:
    """Client for interacting with Weaviate vector database"""

    def __init__(self):
        # Check if we should use local Docker instance or Weaviate Cloud
        use_local = os.getenv("USE_LOCAL_WEAVIATE", "true").lower() == "true"
        
        if use_local:
            # Connect to local Docker instance
            logger.info("Connecting to local Weaviate instance at localhost:8080")
            self.client = weaviate.connect_to_local(
                host="localhost",
                port=8080,
                grpc_port=50051,
            )
        else:
            # Weaviate Cloud configuration from environment variables
            self.rest_endpoint = os.getenv(
                "WEAVIATE_REST_ENDPOINT",
                "yb5wkhpir2a5nj7l3qmxiq.c0.asia-southeast1.gcp.weaviate.cloud",
            )
            self.api_key = os.getenv(
                "WEAVIATE_API_KEY",
                "azNhcDBFZGdSMFloTHU4WV95ZUM2R0xteUJzelNjaTJKTVNHM01QdXNJZEtkdDM4SzdLSGVJRTBIQllnPV92MjAw",
            )

            # Validate that API key is set
            if not self.api_key or self.api_key == "your-weaviate-api-key-here":
                logger.warning(
                    "Weaviate API key not properly configured. Please set WEAVIATE_API_KEY in .env file"
                )

            # Initialize Weaviate client (URL should not include protocol)
            logger.info(f"Connecting to Weaviate Cloud at {self.rest_endpoint}")
            self.client = weaviate.connect_to_wcs(
                cluster_url=self.rest_endpoint, auth_credentials=weaviate.auth.AuthApiKey(self.api_key)
            )

        self.collection_name = "Image"

    async def is_ready(self) -> bool:
        """Check if Weaviate is ready"""
        try:
            return self.client.is_ready()
        except Exception as e:
            logger.error(f"Weaviate readiness check failed: {e}")
            return False

    async def initialize_schema(self):
        """Initialize the Weaviate schema with HNSW indexing"""
        try:
            # Check if collection already exists
            if self.client.collections.exists(self.collection_name):
                logger.info(f"Collection '{self.collection_name}' already exists")
                return

            # Create collection with HNSW indexing
            self.client.collections.create(
                name=self.collection_name,
                description="Collection for storing images with embeddings",
                vectorizer_config=Configure.Vectorizer.none(),  # We'll provide our own embeddings
                vector_index_config=Configure.VectorIndex.hnsw(
                    distance_metric=weaviate.classes.config.VectorDistances.COSINE,
                    ef_construction=128,  # Controls index construction time vs recall
                    max_connections=64,  # Maximum number of connections per node
                    ef=64,  # Controls search quality vs speed
                    dynamic_ef_min=16,  # Minimum dynamic ef
                    dynamic_ef_max=64,  # Maximum dynamic ef
                    dynamic_ef_factor=8,  # Factor for dynamic ef calculation
                    vector_cache_max_objects=1000000,  # Cache size
                ),
                properties=[
                    Property(
                        name="filename",
                        data_type=DataType.TEXT,
                        description="Original filename of the image",
                    ),
                    Property(
                        name="content_type",
                        data_type=DataType.TEXT,
                        description="MIME type of the image",
                    ),
                    Property(
                        name="image_base64",
                        data_type=DataType.BLOB,
                        description="Base64 encoded image data",
                    ),
                    Property(
                        name="title",
                        data_type=DataType.TEXT,
                        description="Title of the image",
                        skip_vectorization=True,
                    ),
                    Property(
                        name="description",
                        data_type=DataType.TEXT,
                        description="Description of the image",
                        skip_vectorization=True,
                    ),
                    Property(
                        name="tags",
                        data_type=DataType.TEXT_ARRAY,
                        description="Tags associated with the image",
                        skip_vectorization=True,
                    ),
                    Property(
                        name="category",
                        data_type=DataType.TEXT,
                        description="Category of the image",
                        skip_vectorization=True,
                    ),
                ],
            )
            logger.info(f"Collection '{self.collection_name}' created successfully")
        except Exception as e:
            logger.error(f"Failed to create collection: {e}")
            raise

    async def add_image(
        self, image_bytes: bytes, embedding: List[float], metadata: ImageMetadata
    ) -> str:
        """Add an image with embedding to Weaviate"""
        try:
            collection = self.client.collections.get(self.collection_name)

            # Encode image to base64
            image_base64 = base64.b64encode(image_bytes).decode("utf-8")

            # Prepare data object
            data_object = {
                "filename": metadata.filename,
                "content_type": metadata.content_type,
                "image_base64": image_base64,
                "title": metadata.title or "",
                "description": metadata.description or "",
                "tags": metadata.tags or [],
                "category": metadata.category or "",
            }

            # Insert with vector
            result = collection.data.insert(properties=data_object, vector=embedding)

            logger.info(f"Image added with ID: {result}")
            return str(result)

        except Exception as e:
            logger.error(f"Failed to add image: {e}")
            raise

    async def find_similar_images(
        self, embedding: List[float], limit: int = 5, exclude_id: Optional[str] = None
    ) -> List[SimilarImageResponse]:
        """Find similar images using vector similarity search"""
        try:
            collection = self.client.collections.get(self.collection_name)

            # Use GraphQL query to avoid BLOB field bug in v4.4.0
            # This explicitly excludes the image_base64 field
            gql_query = """
            {
              Get {
                Image(
                  nearVector: {vector: $vector}
                  limit: $limit
                ) {
                  _additional {
                    id
                    distance
                  }
                  filename
                  content_type
                  title
                  description
                  tags
                  category
                }
              }
            }
            """

            # Execute GraphQL query directly
            import json

            gql_result = self.client.graphql_raw_query(
                gql_query.replace("$vector", json.dumps(embedding)).replace(
                    "$limit", str(limit + (1 if exclude_id else 0))
                )
            )

            # Convert to dictionary
            result = gql_result.get if hasattr(gql_result, "get") else gql_result

            # Parse results - the v4.4.0 client returns the data directly without wrapping
            similar_images = []
            objects = None

            if isinstance(result, dict):
                # Try direct access first (v4.4.0 format)
                if "Image" in result:
                    objects = result["Image"]
                # Try nested format (newer versions)
                elif (
                    "data" in result
                    and "Get" in result["data"]
                    and "Image" in result["data"]["Get"]
                ):
                    objects = result["data"]["Get"]["Image"]

            if objects:

                for obj in objects:
                    obj_id = obj["_additional"]["id"]
                    if exclude_id and obj_id == exclude_id:
                        continue

                    distance = obj["_additional"].get("distance", 0)
                    similarity_score = 1 - distance if distance is not None else None

                    similar_images.append(
                        SimilarImageResponse(
                            image_id=obj_id,
                            filename=obj.get("filename", ""),
                            content_type=obj.get("content_type", ""),
                            title=obj.get("title"),
                            description=obj.get("description"),
                            tags=obj.get("tags", []),
                            category=obj.get("category"),
                            similarity_score=similarity_score,
                            image_base64=None,  # Not returned in search results for performance
                        )
                    )

                    if len(similar_images) >= limit:
                        break

            return similar_images

        except Exception as e:
            logger.error(f"Failed to find similar images: {e}", exc_info=True)
            # Return empty list instead of crashing
            return []

    async def get_image(self, image_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve an image by ID using GraphQL"""
        try:
            # Use GraphQL to avoid BLOB field issues
            gql_query = f"""
            {{
              Get {{
                Image(
                  where: {{
                    path: ["id"],
                    operator: Equal,
                    valueText: "{image_id}"
                  }}
                ) {{
                  _additional {{
                    id
                  }}
                  filename
                  content_type
                  title
                  description
                  tags
                  category
                  image_base64
                }}
              }}
            }}
            """

            logger.info(f"Fetching image by ID: {image_id}")

            # Execute query
            gql_result = self.client.graphql_raw_query(gql_query)
            result = gql_result.get if hasattr(gql_result, "get") else gql_result

            # Parse results
            if isinstance(result, dict):
                objects = None
                # Try direct access first (v4.4.0 format)
                if "Image" in result:
                    objects = result["Image"]
                # Try nested format (newer versions)
                elif (
                    "data" in result
                    and "Get" in result["data"]
                    and "Image" in result["data"]["Get"]
                ):
                    objects = result["data"]["Get"]["Image"]

                if objects and len(objects) > 0:
                    obj = objects[0]  # Get first result
                    return {
                        "image_id": obj["_additional"]["id"],
                        "filename": obj.get("filename", ""),
                        "content_type": obj.get("content_type", ""),
                        "title": obj.get("title"),
                        "description": obj.get("description"),
                        "tags": obj.get("tags", []),
                        "category": obj.get("category"),
                        "image_base64": obj.get("image_base64", ""),
                    }

            logger.warning(f"Image not found: {image_id}")
            return None

        except Exception as e:
            logger.error(f"Failed to get image: {e}", exc_info=True)
            return None

    async def delete_image(self, image_id: str) -> bool:
        """Delete an image by ID"""
        try:
            collection = self.client.collections.get(self.collection_name)
            collection.data.delete_by_id(uuid=image_id)
            return True
        except Exception as e:
            logger.error(f"Failed to delete image: {e}")
            return False

    async def search_by_metadata(
        self,
        title: Optional[str] = None,
        description: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        filename: Optional[str] = None,
        limit: int = 10,
    ) -> List[SimilarImageResponse]:
        """
        Search images by metadata fields using flexible filters.

        Args:
            title: Search for title containing this text (case-insensitive)
            description: Search for description containing this text (case-insensitive)
            category: Exact match for category
            tags: List of tags (finds images with any of these tags)
            filename: Search for filename containing this text (case-insensitive)
            limit: Maximum number of results

        Returns:
            List of images matching the filters
        """
        try:
            collection = self.client.collections.get(self.collection_name)

            # Build GraphQL filter conditions
            filter_conditions = []

            if title:
                # Contains search for title (case-insensitive using Like operator with wildcards)
                filter_conditions.append(f'path: ["title"], operator: Like, valueText: "*{title}*"')

            if description:
                # Contains search for description
                filter_conditions.append(
                    f'path: ["description"], operator: Like, valueText: "*{description}*"'
                )

            if category:
                # Exact match for category
                filter_conditions.append(
                    f'path: ["category"], operator: Equal, valueText: "{category}"'
                )

            if filename:
                # Contains search for filename
                filter_conditions.append(
                    f'path: ["filename"], operator: Like, valueText: "*{filename}*"'
                )

            if tags:
                # ContainsAny for tags array - finds images with any of the provided tags
                tags_str = '", "'.join(tags)
                filter_conditions.append(
                    f'path: ["tags"], operator: ContainsAny, valueText: ["{tags_str}"]'
                )

            # Build where clause
            where_clause = ""
            if filter_conditions:
                if len(filter_conditions) == 1:
                    where_clause = f"where: {{{filter_conditions[0]}}}"
                else:
                    # Use AND operator to combine multiple conditions
                    conditions_str = ", ".join(["{" + cond + "}" for cond in filter_conditions])
                    where_clause = f"where: {{operator: And, operands: [{conditions_str}]}}"

            # Build GraphQL query
            gql_query = f"""
            {{
              Get {{
                Image(
                  {where_clause}
                  limit: {limit}
                ) {{
                  _additional {{
                    id
                  }}
                  filename
                  content_type
                  title
                  description
                  tags
                  category
                }}
              }}
            }}
            """

            logger.info(
                f"Executing metadata search with filters: title={title}, description={description}, category={category}, tags={tags}, filename={filename}"
            )

            # Execute query
            gql_result = self.client.graphql_raw_query(gql_query)
            result = gql_result.get if hasattr(gql_result, "get") else gql_result

            # Parse results
            similar_images = []
            objects = None

            if isinstance(result, dict):
                # Try direct access first (v4.4.0 format)
                if "Image" in result:
                    objects = result["Image"]
                # Try nested format (newer versions)
                elif (
                    "data" in result
                    and "Get" in result["data"]
                    and "Image" in result["data"]["Get"]
                ):
                    objects = result["data"]["Get"]["Image"]

            if objects:
                for obj in objects:
                    similar_images.append(
                        SimilarImageResponse(
                            image_id=obj["_additional"]["id"],
                            filename=obj.get("filename", ""),
                            content_type=obj.get("content_type", ""),
                            title=obj.get("title"),
                            description=obj.get("description"),
                            tags=obj.get("tags", []),
                            category=obj.get("category"),
                            similarity_score=None,  # No similarity score for metadata search
                            image_base64=None,
                        )
                    )

            logger.info(f"Found {len(similar_images)} images matching metadata filters")
            return similar_images

        except Exception as e:
            logger.error(f"Failed to search by metadata: {e}", exc_info=True)
            return []

    async def get_embedding(self, image_id: str) -> Optional[List[float]]:
        """Retrieve the embedding vector for an image by ID"""
        try:
            # Use GraphQL to get the vector
            gql_query = f"""
            {{
              Get {{
                Image(
                  where: {{
                    path: ["id"],
                    operator: Equal,
                    valueText: "{image_id}"
                  }}
                ) {{
                  _additional {{
                    id
                    vector
                  }}
                }}
              }}
            }}
            """

            logger.info(f"Fetching embedding for image ID: {image_id}")

            # Execute query
            gql_result = self.client.graphql_raw_query(gql_query)
            result = gql_result.get if hasattr(gql_result, "get") else gql_result

            # Parse results
            if isinstance(result, dict):
                objects = None
                # Try direct access first (v4.4.0 format)
                if "Image" in result:
                    objects = result["Image"]
                # Try nested format (newer versions)
                elif (
                    "data" in result
                    and "Get" in result["data"]
                    and "Image" in result["data"]["Get"]
                ):
                    objects = result["data"]["Get"]["Image"]

                if objects and len(objects) > 0:
                    obj = objects[0]  # Get first result
                    vector = obj.get("_additional", {}).get("vector")
                    if vector:
                        logger.info(f"Successfully retrieved embedding with {len(vector)} dimensions")
                        return vector

            logger.warning(f"Embedding not found for image: {image_id}")
            return None

        except Exception as e:
            logger.error(f"Failed to get embedding: {e}", exc_info=True)
            return None

    async def get_stats(self) -> Dict[str, Any]:
        """Get collection statistics"""
        try:
            collection = self.client.collections.get(self.collection_name)

            # Get aggregate count
            result = collection.aggregate.over_all(total_count=True)

            return {
                "total_images": result.total_count if hasattr(result, "total_count") else 0,
                "collection_name": self.collection_name,
            }
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {"error": str(e)}

    def close(self):
        """Close the Weaviate client connection"""
        if self.client:
            self.client.close()
