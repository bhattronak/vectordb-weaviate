"""
Weaviate Integration Example for Multi-Modal Fashion Search

This script demonstrates how to:
1. Create a Weaviate schema for fashion items
2. Upload fashion items with text, image, and multi-modal embeddings
3. Perform various types of searches
4. Use metadata for filtering
"""

import weaviate
from weaviate.classes.config import Configure, Property, DataType
from weaviate.classes.query import MetadataQuery
import json
import numpy as np
from multimodal_fashion_search import MultiModalFashionSearch


def create_fashion_schema(client):
    """Create Weaviate schema for fashion items."""
    
    # Delete collection if it exists (for clean start)
    if client.collections.exists("FashionItem"):
        client.collections.delete("FashionItem")
    
    # Create collection with multi-modal support
    client.collections.create(
        name="FashionItem",
        
        # Vector configuration - we'll store multiple vectors per object
        vectorizer_config=[
            Configure.NamedVectors.none(
                name="text_vector",
                # Text embeddings from CLIP text encoder (512 dim)
            ),
            Configure.NamedVectors.none(
                name="image_vector",
                # Image embeddings from CLIP vision encoder (512 dim)
            ),
            Configure.NamedVectors.none(
                name="multimodal_vector",
                # Combined text+image embeddings (512 dim)
            )
        ],
        
        # Properties - fashion metadata
        properties=[
            Property(name="item_id", data_type=DataType.TEXT),
            Property(name="title", data_type=DataType.TEXT),
            Property(name="description", data_type=DataType.TEXT),
            Property(name="image_path", data_type=DataType.TEXT),
            
            # Metadata fields
            Property(name="category", data_type=DataType.TEXT),
            Property(name="sub_category", data_type=DataType.TEXT),
            Property(name="clothing_type", data_type=DataType.TEXT),
            Property(name="style", data_type=DataType.TEXT),
            Property(name="occasion", data_type=DataType.TEXT_ARRAY),
            Property(name="season", data_type=DataType.TEXT_ARRAY),
            Property(name="fit", data_type=DataType.TEXT),
            Property(name="length", data_type=DataType.TEXT),
            Property(name="neckline", data_type=DataType.TEXT),
            Property(name="sleeve_type", data_type=DataType.TEXT),
            Property(name="color_family", data_type=DataType.TEXT),
            Property(name="pattern", data_type=DataType.TEXT),
            Property(name="material_type", data_type=DataType.TEXT),
            Property(name="brand_category", data_type=DataType.TEXT),
            Property(name="price_range", data_type=DataType.TEXT),
            Property(name="target_demographic", data_type=DataType.TEXT),
            Property(name="age_group", data_type=DataType.TEXT),
            Property(name="features", data_type=DataType.TEXT_ARRAY),
            Property(name="suitable_for", data_type=DataType.TEXT_ARRAY),
            Property(name="styling_suggestions", data_type=DataType.TEXT_ARRAY),
        ]
    )
    
    print("✓ Fashion schema created in Weaviate")


def upload_fashion_items(client, fashion_system):
    """Upload fashion items with embeddings to Weaviate."""
    
    collection = client.collections.get("FashionItem")
    
    for item in fashion_system.fashion_items:
        # Prepare data object
        data_object = {
            "item_id": item["id"],
            "title": item["title"],
            "description": item["description"],
            "image_path": item["image_path"],
            
            # Metadata
            "category": item["metadata"]["category"],
            "sub_category": item["metadata"]["sub_category"],
            "clothing_type": item["metadata"]["clothing_type"],
            "style": item["metadata"]["style"],
            "occasion": item["metadata"]["occasion"],
            "season": item["metadata"]["season"],
            "fit": item["metadata"]["fit"],
            "length": item["metadata"]["length"],
            "neckline": item["metadata"]["neckline"],
            "sleeve_type": item["metadata"]["sleeve_type"],
            "color_family": item["metadata"]["color_family"],
            "pattern": item["metadata"]["pattern"],
            "material_type": item["metadata"]["material_type"],
            "brand_category": item["metadata"]["brand_category"],
            "price_range": item["metadata"]["price_range"],
            "target_demographic": item["metadata"]["target_demographic"],
            "age_group": item["metadata"]["age_group"],
            "features": item["metadata"]["features"],
            "suitable_for": item["metadata"]["suitable_for"],
            "styling_suggestions": item["metadata"]["styling_suggestions"],
        }
        
        # Prepare vectors
        vectors = {
            "text_vector": item["text_embedding"].flatten().tolist(),
            "image_vector": item["image_embedding"].flatten().tolist(),
            "multimodal_vector": item["multimodal_embedding"].flatten().tolist(),
        }
        
        # Insert into Weaviate
        collection.data.insert(
            properties=data_object,
            vector=vectors
        )
        
        print(f"✓ Uploaded: {item['title']}")


def search_by_text(client, query_text: str, fashion_system):
    """Search using text embedding."""
    print(f"\n{'='*80}")
    print(f"TEXT SEARCH: \"{query_text}\"")
    print('='*80)
    
    # Generate query embedding
    query_embedding = fashion_system.get_text_embedding(query_text)
    
    # Search in Weaviate
    collection = client.collections.get("FashionItem")
    
    response = collection.query.near_vector(
        near_vector=query_embedding.flatten().tolist(),
        target_vector="text_vector",
        limit=2,
        return_metadata=MetadataQuery(distance=True)
    )
    
    # Display results
    for idx, obj in enumerate(response.objects, 1):
        print(f"\n{idx}. {obj.properties['title']}")
        print(f"   Distance: {obj.metadata.distance:.4f}")
        print(f"   Style: {obj.properties['style']}")
        print(f"   Occasions: {', '.join(obj.properties['occasion'][:3])}")


def search_by_image(client, image_path: str, fashion_system):
    """Search using image embedding."""
    print(f"\n{'='*80}")
    print(f"IMAGE SEARCH: {image_path.split('/')[-1]}")
    print('='*80)
    
    # Generate query embedding
    query_embedding = fashion_system.get_image_embedding(image_path)
    
    # Search in Weaviate
    collection = client.collections.get("FashionItem")
    
    response = collection.query.near_vector(
        near_vector=query_embedding.flatten().tolist(),
        target_vector="image_vector",
        limit=2,
        return_metadata=MetadataQuery(distance=True)
    )
    
    # Display results
    for idx, obj in enumerate(response.objects, 1):
        print(f"\n{idx}. {obj.properties['title']}")
        print(f"   Distance: {obj.metadata.distance:.4f}")
        print(f"   Style: {obj.properties['style']}")
        print(f"   Category: {obj.properties['category']}")


def search_multimodal(client, query_text: str, image_path: str, fashion_system):
    """Search using multi-modal embedding."""
    print(f"\n{'='*80}")
    print(f"MULTI-MODAL SEARCH")
    print(f"Text: \"{query_text}\"")
    print(f"Image: {image_path.split('/')[-1] if image_path else 'None'}")
    print('='*80)
    
    # Generate query embedding
    if image_path:
        query_embedding = fashion_system.create_multimodal_embedding(query_text, image_path)
    else:
        query_embedding = fashion_system.get_text_embedding(query_text)
    
    # Search in Weaviate
    collection = client.collections.get("FashionItem")
    
    response = collection.query.near_vector(
        near_vector=query_embedding.flatten().tolist(),
        target_vector="multimodal_vector",
        limit=2,
        return_metadata=MetadataQuery(distance=True)
    )
    
    # Display results
    for idx, obj in enumerate(response.objects, 1):
        print(f"\n{idx}. {obj.properties['title']}")
        print(f"   Distance: {obj.metadata.distance:.4f}")
        print(f"   Style: {obj.properties['style']}")
        print(f"   Suitable for: {', '.join(obj.properties['suitable_for'][:3])}")


def search_with_filters(client, query_text: str, fashion_system, filters: dict):
    """Search with metadata filters."""
    print(f"\n{'='*80}")
    print(f"FILTERED SEARCH: \"{query_text}\"")
    print(f"Filters: {filters}")
    print('='*80)
    
    # Generate query embedding
    query_embedding = fashion_system.get_text_embedding(query_text)
    
    # Build filter
    from weaviate.classes.query import Filter
    
    filter_conditions = []
    for key, value in filters.items():
        if isinstance(value, list):
            # Array contains
            for v in value:
                filter_conditions.append(Filter.by_property(key).contains_any([v]))
        else:
            filter_conditions.append(Filter.by_property(key).equal(value))
    
    # Combine filters
    combined_filter = filter_conditions[0]
    for f in filter_conditions[1:]:
        combined_filter = combined_filter & f
    
    # Search in Weaviate
    collection = client.collections.get("FashionItem")
    
    response = collection.query.near_vector(
        near_vector=query_embedding.flatten().tolist(),
        target_vector="multimodal_vector",
        filters=combined_filter,
        limit=2,
        return_metadata=MetadataQuery(distance=True)
    )
    
    # Display results
    if len(response.objects) == 0:
        print("\nNo results found with these filters.")
    else:
        for idx, obj in enumerate(response.objects, 1):
            print(f"\n{idx}. {obj.properties['title']}")
            print(f"   Distance: {obj.metadata.distance:.4f}")
            print(f"   Style: {obj.properties['style']}")
            print(f"   Occasion: {', '.join(obj.properties['occasion'][:3])}")


def main():
    """Main execution function."""
    print("\n" + "="*80)
    print("WEAVIATE MULTI-MODAL FASHION SEARCH INTEGRATION")
    print("="*80)
    
    # Initialize fashion system
    print("\n1. Initializing fashion search system...")
    fashion_system = MultiModalFashionSearch(text_weight=0.5, image_weight=0.5)
    fashion_system.load_models(load_text_model=False)
    
    json_path = "/disk106/ronakbhatt/vectordb-weaviate/embedding_explore/fashion_metadata.json"
    fashion_system.load_fashion_data(json_path)
    fashion_system.generate_all_embeddings()
    
    # Connect to Weaviate
    print("\n2. Connecting to Weaviate...")
    client = weaviate.connect_to_local()  # Adjust connection as needed
    print("✓ Connected to Weaviate")
    
    try:
        # Create schema
        print("\n3. Creating fashion schema...")
        create_fashion_schema(client)
        
        # Upload data
        print("\n4. Uploading fashion items...")
        upload_fashion_items(client, fashion_system)
        
        # Test different search modes
        print("\n\n" + "="*80)
        print("TESTING DIFFERENT SEARCH MODES")
        print("="*80)
        
        # Text search
        search_by_text(
            client, 
            "elegant dress for formal wedding", 
            fashion_system
        )
        
        # Image search
        search_by_image(
            client,
            "/disk106/ronakbhatt/vectordb-weaviate/embedding_explore/input/1.png",
            fashion_system
        )
        
        # Multi-modal search
        search_multimodal(
            client,
            "casual comfortable dress",
            None,
            fashion_system
        )
        
        # Filtered search
        search_with_filters(
            client,
            "dress for party",
            fashion_system,
            filters={
                "style": "Contemporary/Modern",
                "occasion": ["Cocktail"]
            }
        )
        
        print("\n\n" + "="*80)
        print("INTEGRATION SUMMARY")
        print("="*80)
        print("""
✓ Fashion items stored in Weaviate with:
  - Text embeddings (512-dim)
  - Image embeddings (512-dim)
  - Multi-modal embeddings (512-dim)
  - Rich metadata (20+ fields)

✓ Search capabilities:
  - Text-based search
  - Image-based search
  - Multi-modal search (best of both)
  - Filtered search with metadata

✓ Use Cosine distance for all vector searches
✓ Leverage metadata for filtering and recommendations
        """)
        
    finally:
        client.close()
        print("\n✓ Weaviate connection closed")


if __name__ == "__main__":
    # NOTE: This requires a running Weaviate instance
    # Start Weaviate with: docker-compose up -d
    print("\n⚠️  NOTE: This script requires a running Weaviate instance")
    print("Start Weaviate with: docker-compose up -d")
    print("\nUncomment the main() call below to run the integration")
    
    # Uncomment to run:
    # main()

