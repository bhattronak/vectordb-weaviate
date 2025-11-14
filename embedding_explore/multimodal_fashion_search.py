"""
Multi-Modal Fashion Search System
Combines text and image embeddings for comprehensive fashion similarity search.

Features:
- Text embeddings from fashion descriptions
- Image embeddings from CLIP
- Combined multi-modal embeddings
- Rich fashion metadata
- Multiple similarity metrics comparison
"""

import numpy as np
import json
from PIL import Image
import torch
from transformers import CLIPProcessor, CLIPModel
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity, euclidean_distances
import time
from typing import Dict, List, Tuple
import warnings

warnings.filterwarnings('ignore')


class MultiModalFashionSearch:
    """Multi-modal fashion search combining text and image embeddings."""
    
    def __init__(self, text_weight: float = 0.5, image_weight: float = 0.5):
        """
        Initialize the multi-modal search system.
        
        Args:
            text_weight: Weight for text embeddings (0-1)
            image_weight: Weight for image embeddings (0-1)
        """
        self.text_weight = text_weight
        self.image_weight = image_weight
        self.clip_model = None
        self.clip_processor = None
        self.text_model = None
        self.fashion_items = []
        
    def load_models(self, load_text_model: bool = False):
        """Load CLIP and optionally text embedding models."""
        print("="*80)
        print("LOADING MODELS")
        print("="*80)
        
        # Load CLIP for images
        print("\n1. Loading CLIP model for image embeddings...")
        start_time = time.time()
        self.clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        self.clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        print(f"   ✓ CLIP loaded in {time.time() - start_time:.2f}s")
        
        # Load text model (optional, uses CLIP text encoder by default)
        if load_text_model:
            print("\n2. Loading Qwen3-Embedding-8B for text embeddings...")
            start_time = time.time()
            self.text_model = SentenceTransformer("Qwen/Qwen3-Embedding-8B", trust_remote_code=True)
            print(f"   ✓ Text model loaded in {time.time() - start_time:.2f}s")
        else:
            print("\n2. Using CLIP text encoder for text embeddings (faster)")
            self.text_model = None
    
    def load_fashion_data(self, json_path: str):
        """Load fashion items from JSON metadata."""
        print("\n" + "-"*80)
        print("LOADING FASHION DATA")
        print("-"*80)
        
        with open(json_path, 'r') as f:
            data = json.load(f)
        
        self.fashion_items = data['fashion_items']
        print(f"✓ Loaded {len(self.fashion_items)} fashion items")
        
        for item in self.fashion_items:
            print(f"\n  • {item['id']}: {item['title']}")
            print(f"    Category: {item['metadata']['category']}")
            print(f"    Style: {item['metadata']['style']}")
    
    def get_image_embedding(self, image_path: str) -> np.ndarray:
        """Generate CLIP embedding for an image."""
        image = Image.open(image_path).convert('RGB')
        inputs = self.clip_processor(images=image, return_tensors="pt")
        
        with torch.no_grad():
            image_features = self.clip_model.get_image_features(**inputs)
        
        # Normalize
        image_features = image_features / image_features.norm(dim=-1, keepdim=True)
        return image_features.cpu().numpy()
    
    def get_text_embedding(self, text: str) -> np.ndarray:
        """Generate text embedding using CLIP text encoder or separate model."""
        if self.text_model is None:
            # Use CLIP text encoder
            inputs = self.clip_processor(text=[text], return_tensors="pt", padding=True)
            with torch.no_grad():
                text_features = self.clip_model.get_text_features(**inputs)
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            return text_features.cpu().numpy()
        else:
            # Use dedicated text model (Qwen3)
            embedding = self.text_model.encode([text])
            # Normalize
            embedding = embedding / np.linalg.norm(embedding, axis=1, keepdims=True)
            return embedding
    
    def create_multimodal_embedding(self, text: str, image_path: str) -> np.ndarray:
        """
        Create combined multi-modal embedding.
        
        Args:
            text: Fashion item description
            image_path: Path to fashion item image
            
        Returns:
            Combined embedding vector
        """
        text_emb = self.get_text_embedding(text)
        image_emb = self.get_image_embedding(image_path)
        
        # Ensure same dimensionality (both CLIP outputs are 512-dim)
        # Weighted average
        combined = (self.text_weight * text_emb + self.image_weight * image_emb)
        
        # Normalize combined embedding
        combined = combined / np.linalg.norm(combined, axis=1, keepdims=True)
        
        return combined
    
    def generate_all_embeddings(self):
        """Generate embeddings for all fashion items."""
        print("\n" + "-"*80)
        print("GENERATING EMBEDDINGS")
        print("-"*80)
        
        for item in self.fashion_items:
            print(f"\nProcessing: {item['title']}")
            
            # Create full text description
            full_description = f"{item['title']}. {item['description']}"
            if 'occasion' in item['metadata']:
                full_description += f" Suitable for: {', '.join(item['metadata']['occasion'])}."
            if 'style' in item['metadata']:
                full_description += f" Style: {item['metadata']['style']}."
            
            # Generate embeddings
            print("  • Generating text embedding...")
            item['text_embedding'] = self.get_text_embedding(full_description)
            
            print("  • Generating image embedding...")
            item['image_embedding'] = self.get_image_embedding(item['image_path'])
            
            print("  • Creating multi-modal embedding...")
            item['multimodal_embedding'] = self.create_multimodal_embedding(
                full_description, item['image_path']
            )
            
            print(f"  ✓ Text embedding shape: {item['text_embedding'].shape}")
            print(f"  ✓ Image embedding shape: {item['image_embedding'].shape}")
            print(f"  ✓ Multi-modal embedding shape: {item['multimodal_embedding'].shape}")
    
    def search(self, query_text: str, query_image_path: str = None, 
               mode: str = 'multimodal', top_k: int = 2) -> List[Dict]:
        """
        Search for similar fashion items.
        
        Args:
            query_text: Text description of what you're looking for
            query_image_path: Optional image path for visual search
            mode: 'text', 'image', or 'multimodal'
            top_k: Number of results to return
            
        Returns:
            List of matching items with similarity scores
        """
        print("\n" + "="*80)
        print(f"FASHION SEARCH - Mode: {mode.upper()}")
        print("="*80)
        
        # Generate query embedding based on mode
        if mode == 'text':
            query_emb = self.get_text_embedding(query_text)
            item_embeddings = np.vstack([item['text_embedding'] for item in self.fashion_items])
        elif mode == 'image' and query_image_path:
            query_emb = self.get_image_embedding(query_image_path)
            item_embeddings = np.vstack([item['image_embedding'] for item in self.fashion_items])
        elif mode == 'multimodal':
            if query_image_path:
                query_emb = self.create_multimodal_embedding(query_text, query_image_path)
            else:
                # Text only for query
                query_emb = self.get_text_embedding(query_text)
            item_embeddings = np.vstack([item['multimodal_embedding'] for item in self.fashion_items])
        else:
            raise ValueError(f"Invalid mode: {mode}")
        
        # Compute similarities
        similarities = cosine_similarity(query_emb, item_embeddings)[0]
        
        # Get top-k results
        top_indices = np.argsort(similarities)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            item = self.fashion_items[idx]
            results.append({
                'item': item,
                'similarity': similarities[idx],
                'rank': len(results) + 1
            })
        
        return results
    
    def display_results(self, results: List[Dict], query_text: str):
        """Display search results in a formatted way."""
        print(f"\n📝 Query: \"{query_text}\"")
        print("\n" + "-"*80)
        print("RESULTS")
        print("-"*80)
        
        for result in results:
            item = result['item']
            similarity = result['similarity']
            rank = result['rank']
            
            print(f"\n{rank}. {item['title']}")
            print(f"   Similarity Score: {similarity:.4f}")
            print(f"   Category: {item['metadata']['category']} - {item['metadata']['sub_category']}")
            print(f"   Style: {item['metadata']['style']}")
            print(f"   Occasions: {', '.join(item['metadata']['occasion'][:3])}")
            print(f"   Description: {item['description'][:100]}...")
            
            if 'features' in item['metadata']:
                print(f"   Features: {', '.join(item['metadata']['features'][:3])}")
    
    def compare_modes(self, query_text: str, query_image_path: str = None):
        """Compare results across different search modes."""
        print("\n" + "="*80)
        print("COMPARING SEARCH MODES")
        print("="*80)
        
        modes = ['text', 'multimodal']
        if query_image_path:
            modes.append('image')
        
        all_results = {}
        
        for mode in modes:
            print(f"\n{'='*80}")
            print(f"MODE: {mode.upper()}")
            print('='*80)
            
            results = self.search(query_text, query_image_path, mode=mode, top_k=2)
            all_results[mode] = results
            self.display_results(results, query_text)
        
        return all_results


def main():
    """Main execution function."""
    print("\n" + "="*80)
    print("MULTI-MODAL FASHION SEARCH SYSTEM")
    print("Text + Image Embeddings with Rich Metadata")
    print("="*80)
    
    # Initialize system
    system = MultiModalFashionSearch(text_weight=0.5, image_weight=0.5)
    
    # Load models
    system.load_models(load_text_model=False)  # Set to True for Qwen3
    
    # Load fashion data
    json_path = "/disk106/ronakbhatt/vectordb-weaviate/embedding_explore/fashion_metadata.json"
    system.load_fashion_data(json_path)
    
    # Generate embeddings
    system.generate_all_embeddings()
    
    # Test queries
    print("\n\n" + "="*80)
    print("TESTING FASHION SEARCH")
    print("="*80)
    
    test_queries = [
        {
            "text": "Looking for elegant dress for wedding party",
            "image": None
        },
        {
            "text": "Casual comfortable dress for weekend brunch",
            "image": None
        },
        {
            "text": "Find similar dresses to this style",
            "image": "/disk106/ronakbhatt/vectordb-weaviate/embedding_explore/input/1.png"
        }
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n\n{'#'*80}")
        print(f"TEST QUERY {i}")
        print('#'*80)
        
        system.compare_modes(query['text'], query['image'])
    
    # Compare items directly
    print("\n\n" + "="*80)
    print("DIRECT ITEM COMPARISON")
    print("="*80)
    print("\nComparing the two fashion items in database:")
    
    item1 = system.fashion_items[0]
    item2 = system.fashion_items[1]
    
    # Compare using different embeddings
    print(f"\n1. {item1['title']}")
    print(f"2. {item2['title']}")
    print("\nSimilarity Scores:")
    
    # Text similarity
    text_sim = cosine_similarity(item1['text_embedding'], item2['text_embedding'])[0][0]
    print(f"  • Text-only similarity: {text_sim:.4f}")
    
    # Image similarity
    image_sim = cosine_similarity(item1['image_embedding'], item2['image_embedding'])[0][0]
    print(f"  • Image-only similarity: {image_sim:.4f}")
    
    # Multi-modal similarity
    multimodal_sim = cosine_similarity(item1['multimodal_embedding'], item2['multimodal_embedding'])[0][0]
    print(f"  • Multi-modal similarity: {multimodal_sim:.4f}")
    
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print("""
Multi-Modal Fashion Search combines:
✓ Text descriptions (product titles, descriptions, metadata)
✓ Image visual features (from CLIP)
✓ Rich fashion metadata (categories, styles, occasions, etc.)

Benefits:
• More accurate search results
• Handles text OR image queries
• Combines both for best results
• Rich metadata for filtering and recommendations

For Weaviate Integration:
• Store multi-modal embeddings as vectors
• Use metadata as filterable properties
• Leverage hybrid search capabilities
• Enable both text and image queries
    """)
    
    print("="*80)
    print("✓ Multi-Modal Fashion Search Complete!")
    print("="*80)


if __name__ == "__main__":
    main()

