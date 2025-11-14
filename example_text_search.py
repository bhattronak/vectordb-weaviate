"""
Example script demonstrating text-based and hybrid image search using CLIP embeddings.

This shows how to use the new search endpoints that leverage the same CLIP model
for both text and image embeddings.
"""

import requests
from pathlib import Path

# API base URL
BASE_URL = "http://localhost:8002"


def search_semantic(query: str, limit: int = 5):
    """
    Search for images using a text description.
    
    Example queries:
    - "a dog playing in the park"
    - "sunset over mountains"
    - "red sports car"
    - "person wearing a hat"
    """
    url = f"{BASE_URL}/search-semantic"
    data = {
        "query": query,
        "limit": limit
    }
    
    response = requests.post(url, data=data)
    
    if response.status_code == 200:
        results = response.json()
        print(f"\n🔍 Semantic Search Results for: '{query}'")
        print(f"Found {len(results)} similar images:\n")
        
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['filename']}")
            print(f"   Similarity: {result.get('similarity_score', 'N/A'):.4f}")
            if result.get('title'):
                print(f"   Title: {result['title']}")
            if result.get('description'):
                print(f"   Description: {result['description']}")
            print()
        
        return results
    else:
        print(f"❌ Error: {response.status_code}")
        print(response.text)
        return None


def search_by_image(image_path: str, limit: int = 5):
    """
    Search for similar images using an image file.
    """
    url = f"{BASE_URL}/search"
    
    with open(image_path, 'rb') as f:
        files = {'file': (Path(image_path).name, f, 'image/jpeg')}
        data = {'limit': limit}
        response = requests.post(url, files=files, data=data)
    
    if response.status_code == 200:
        results = response.json()
        print(f"\n🖼️  Image Search Results for: {image_path}")
        print(f"Found {len(results)} similar images:\n")
        
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['filename']}")
            print(f"   Similarity: {result.get('similarity_score', 'N/A'):.4f}")
            print()
        
        return results
    else:
        print(f"❌ Error: {response.status_code}")
        print(response.text)
        return None


def hybrid_search(query: str = None, image_path: str = None, 
                 image_weight: float = 0.5, limit: int = 5,
                 title: str = None, tags: str = None, category: str = None):
    """
    Perform hybrid search using both text and image.
    If an image is provided, it will be uploaded to the database first.
    
    Parameters:
    - query: Text description (optional)
    - image_path: Path to image file to upload and search with (optional)
    - image_weight: Weight for image embedding (0.0-1.0). Default 0.5 means equal weight.
    - limit: Number of results
    - title: Optional title for uploaded image
    - tags: Optional comma-separated tags for uploaded image
    - category: Optional category for uploaded image
    
    At least one of query or image_path must be provided.
    """
    if not query and not image_path:
        print("❌ Error: At least one of query or image_path must be provided")
        return None
    
    url = f"{BASE_URL}/search-hybrid"
    
    data = {
        'limit': limit,
        'image_weight': image_weight
    }
    
    if query:
        data['query'] = query
    
    if title:
        data['title'] = title
    if tags:
        data['tags'] = tags
    if category:
        data['category'] = category
    
    files = {}
    if image_path:
        with open(image_path, 'rb') as f:
            files['file'] = (Path(image_path).name, f.read(), 'image/jpeg')
    
    if files:
        response = requests.post(url, files=files, data=data)
    else:
        response = requests.post(url, data=data)
    
    if response.status_code == 200:
        results = response.json()
        print(f"\n🔮 Hybrid Search Results")
        if image_path:
            print(f"   📤 Uploaded: {image_path}")
        if query:
            print(f"   Text: '{query}'")
        if image_path:
            print(f"   Image weight: {image_weight}, Text weight: {1-image_weight}")
        print(f"\nFound {len(results)} similar images:\n")
        
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['filename']}")
            print(f"   Similarity: {result.get('similarity_score', 'N/A'):.4f}")
            if result.get('title'):
                print(f"   Title: {result['title']}")
            print()
        
        return results
    else:
        print(f"❌ Error: {response.status_code}")
        print(response.text)
        return None


def main():
    """Run example searches"""
    
    print("=" * 70)
    print("CLIP Multi-Modal Image Search Examples")
    print("=" * 70)
    
    # Example 1: Text-only search
    print("\n📝 Example 1: Search by text description")
    search_by_text("a beautiful sunset", limit=3)
    
    # Example 2: Image-only search (if you have an image)
    # Uncomment and provide a valid image path:
    # print("\n📝 Example 2: Search by image")
    # search_by_image("path/to/your/image.jpg", limit=3)
    
    # Example 3: Hybrid search with text only (no image upload)
    print("\n📝 Example 3: Hybrid search with text only")
    hybrid_search(query="mountain landscape", limit=3)
    
    # Example 4: Upload image and find similar ones
    # Uncomment and provide a valid image path:
    # print("\n📝 Example 4: Upload image and find similar ones")
    # hybrid_search(
    #     image_path="path/to/your/image.jpg",
    #     title="My Test Image",
    #     category="test",
    #     tags="nature,landscape",
    #     limit=3
    # )
    
    # Example 5: Upload image with text query (hybrid)
    # print("\n📝 Example 5: Upload image and find similar ones matching text")
    # hybrid_search(
    #     query="red car at sunset",
    #     image_path="path/to/car.jpg",
    #     image_weight=0.5,  # Equal weight to both
    #     title="My Car Photo",
    #     tags="car,sunset",
    #     limit=3
    # )
    
    # Example 6: Hybrid search with more weight on text
    # print("\n📝 Example 6: Upload with text priority")
    # hybrid_search(
    #     query="sports car with mountains",
    #     image_path="path/to/car.jpg",
    #     image_weight=0.3,  # 30% image, 70% text
    #     title="Mountain Sports Car",
    #     limit=3
    # )


if __name__ == "__main__":
    main()

