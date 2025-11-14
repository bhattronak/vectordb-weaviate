"""
Quick test script to demonstrate fashion-related text embeddings.
This shows how the Qwen3-Embedding-8B model works with fashion descriptions.
"""

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

# Fashion sample data
fashion_descriptions = {
    "evening_gown": "Elegant evening gown with flowing silhouette, perfect for formal occasions",
    "denim_casual": "Casual denim jeans paired with comfortable t-shirt for everyday wear",
    "business_suit": "Professional blazer and tailored pants for polished business look",
    "bohemian_dress": "Bohemian style dress with flowing fabrics and earthy tones",
    "minimalist_outfit": "Minimalist outfit with clean lines and neutral colors",
    "streetwear": "Urban streetwear with bold graphics and oversized fit",
}

# Fashion queries
queries = {
    "formal_event": "Looking for outfit for wedding and formal event",
    "casual_weekend": "Need comfortable clothes for casual weekend",
    "office_wear": "Professional attire for corporate office",
    "trendy_style": "Modern trendy fashion with unique style",
}

print("="*80)
print("FASHION TEXT EMBEDDING TEST")
print("="*80)
print("\nLoading Qwen3-Embedding-8B model...")

# Load model
model = SentenceTransformer("Qwen/Qwen3-Embedding-8B", trust_remote_code=True)
print(f"✓ Model loaded")
print(f"  Embedding dimension: {model.get_sentence_embedding_dimension()}")

# Generate embeddings
print("\nGenerating embeddings...")
desc_texts = list(fashion_descriptions.values())
query_texts = list(queries.values())

desc_embeddings = model.encode(desc_texts)
query_embeddings = model.encode(query_texts)

print(f"✓ Generated {len(desc_embeddings)} description embeddings")
print(f"✓ Generated {len(query_embeddings)} query embeddings")

# Compute similarities
print("\n" + "="*80)
print("FASHION QUERY RESULTS")
print("="*80)

for query_idx, (query_name, query_text) in enumerate(queries.items()):
    print(f"\n📝 Query: {query_name}")
    print(f"   Text: \"{query_text}\"")
    print("\n   Top 3 Matches:")
    
    # Calculate cosine similarities
    query_emb = query_embeddings[query_idx].reshape(1, -1)
    similarities = cosine_similarity(query_emb, desc_embeddings)[0]
    
    # Get top 3
    top_3_indices = np.argsort(similarities)[::-1][:3]
    
    for rank, idx in enumerate(top_3_indices, 1):
        desc_name = list(fashion_descriptions.keys())[idx]
        desc_text = list(fashion_descriptions.values())[idx]
        score = similarities[idx]
        print(f"   {rank}. [{desc_name}] (score: {score:.4f})")
        print(f"      \"{desc_text[:60]}...\"")

print("\n" + "="*80)
print("✓ Fashion semantic search working perfectly!")
print("="*80)

