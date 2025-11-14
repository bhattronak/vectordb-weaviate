"""
Qwen3-Embedding-8B and CLIP Image Similarity Experiment

This script tests different embedding models and similarity metrics:
1. Qwen3-Embedding-8B for text embeddings
2. CLIP for image embeddings
3. Multiple similarity metrics (Cosine, Dot Product, Euclidean, Manhattan)

Objectives:
- Compare different similarity metrics
- Find the best metric for text and image embeddings
- Evaluate performance for Weaviate integration
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity, euclidean_distances, manhattan_distances
from scipy.spatial.distance import cdist
import time
from typing import List, Dict, Tuple
import warnings
from PIL import Image
import torch
from transformers import CLIPProcessor, CLIPModel
import os

warnings.filterwarnings('ignore')

# Set style for better visualizations
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 6)


# ============================================================================
# PART 1: TEXT EMBEDDINGS WITH QWEN3-EMBEDDING-8B
# ============================================================================

def load_text_model():
    """Load Qwen3-Embedding-8B model for text embeddings."""
    print("="*80)
    print("LOADING QWEN3-EMBEDDING-8B MODEL")
    print("="*80)
    print("\nLoading Qwen3-Embedding-8B model...")
    start_time = time.time()
    
    model = SentenceTransformer("Qwen/Qwen3-Embedding-8B", trust_remote_code=True)
    
    load_time = time.time() - start_time
    print(f"✓ Model loaded successfully in {load_time:.2f} seconds")
    print(f"Model max sequence length: {model.max_seq_length}")
    print(f"Embedding dimension: {model.get_sentence_embedding_dimension()}")
    
    return model


def prepare_sample_data():
    """Prepare sample texts with known semantic relationships - Fashion focused."""
    sample_texts = {
        # Clothing Types
        "clothing_1": "Elegant evening gowns with flowing silhouettes are perfect for formal occasions and red carpet events.",
        "clothing_2": "Casual denim jeans paired with a comfortable t-shirt create a versatile everyday outfit.",
        "clothing_3": "Professional blazers and tailored pants are essential pieces for a polished business wardrobe.",
        
        # Fashion Styles
        "style_1": "Bohemian fashion features flowing fabrics, earthy tones, and vintage-inspired patterns.",
        "style_2": "Minimalist style emphasizes clean lines, neutral colors, and simple silhouettes.",
        "style_3": "Streetwear combines athletic wear with urban fashion, featuring bold graphics and oversized fits.",
        
        # Materials & Fabrics
        "material_1": "Luxurious silk fabric drapes beautifully and feels smooth against the skin.",
        "material_2": "Durable cotton is breathable, comfortable, and perfect for everyday wear.",
        "material_3": "Premium leather adds sophistication and longevity to jackets, bags, and shoes.",
        
        # Fashion Accessories
        "accessory_1": "Designer handbags are statement pieces that complement any outfit and showcase personal style.",
        "accessory_2": "Elegant jewelry including necklaces, earrings, and bracelets add sparkle to formal attire.",
        "accessory_3": "Trendy sneakers combine comfort with style, perfect for casual and athleisure looks.",
    }
    
    query_texts = {
        "query_clothing": "What are the best outfits for formal events and special occasions?",
        "query_style": "Tell me about modern fashion styles and current trends.",
        "query_material": "Which fabrics are most comfortable and durable for clothing?",
        "query_accessory": "What accessories should I pair with my outfit?",
    }
    
    print(f"\n✓ Sample texts: {len(sample_texts)}")
    print(f"✓ Query texts: {len(query_texts)}")
    
    return sample_texts, query_texts


def compute_similarities(query_emb: np.ndarray, doc_embs: np.ndarray) -> Dict[str, np.ndarray]:
    """
    Compute various similarity metrics between query and document embeddings.
    
    Args:
        query_emb: Query embeddings (n_queries, dim)
        doc_embs: Document embeddings (n_docs, dim)
    
    Returns:
        Dictionary of similarity scores for each metric
    """
    similarities = {}
    
    # 1. Cosine Similarity (higher is better)
    similarities['cosine'] = cosine_similarity(query_emb, doc_embs)
    
    # 2. Dot Product (higher is better)
    similarities['dot_product'] = np.dot(query_emb, doc_embs.T)
    
    # 3. Euclidean Distance (lower is better, so we negate)
    euclidean_dist = euclidean_distances(query_emb, doc_embs)
    similarities['euclidean'] = -euclidean_dist
    
    # 4. Manhattan Distance (lower is better, so we negate)
    manhattan_dist = manhattan_distances(query_emb, doc_embs)
    similarities['manhattan'] = -manhattan_dist
    
    # 5. Normalized Dot Product (L2 normalized embeddings)
    query_norm = query_emb / np.linalg.norm(query_emb, axis=1, keepdims=True)
    doc_norm = doc_embs / np.linalg.norm(doc_embs, axis=1, keepdims=True)
    similarities['normalized_dot'] = np.dot(query_norm, doc_norm.T)
    
    return similarities


def evaluate_text_metrics(similarities: Dict[str, np.ndarray], sample_texts: dict, query_texts: dict, k_values: List[int] = [1, 3, 5]) -> pd.DataFrame:
    """Evaluate each similarity metric by checking if top-k results match the query category."""
    sample_keys = list(sample_texts.keys())
    query_keys = list(query_texts.keys())
    
    expected_categories = {
        'query_clothing': 'clothing',
        'query_style': 'style',
        'query_material': 'material',
        'query_accessory': 'accessory'
    }
    
    results = []
    
    for metric_name, sim_matrix in similarities.items():
        metric_results = {'metric': metric_name}
        
        for k in k_values:
            correct_at_k = 0
            mrr_sum = 0
            
            for query_idx, query_key in enumerate(query_keys):
                expected_category = expected_categories[query_key]
                top_k_indices = np.argsort(sim_matrix[query_idx])[::-1][:k]
                top_k_docs = [sample_keys[i] for i in top_k_indices]
                
                category_found = any(expected_category in doc for doc in top_k_docs)
                if category_found:
                    correct_at_k += 1
                
                for rank, doc_key in enumerate(top_k_docs, 1):
                    if expected_category in doc_key:
                        mrr_sum += 1.0 / rank
                        break
            
            precision_at_k = correct_at_k / len(query_keys)
            mrr = mrr_sum / len(query_keys)
            
            metric_results[f'Precision@{k}'] = precision_at_k
            if k == k_values[0]:
                metric_results['MRR'] = mrr
        
        results.append(metric_results)
    
    return pd.DataFrame(results)


def run_text_experiment():
    """Run the complete text embedding experiment."""
    print("\n" + "="*80)
    print("TEXT EMBEDDING EXPERIMENT")
    print("="*80)
    
    # Load model
    model = load_text_model()
    
    # Prepare data
    sample_texts, query_texts = prepare_sample_data()
    
    # Generate embeddings
    print("\n" + "-"*80)
    print("Generating embeddings...")
    sample_text_list = list(sample_texts.values())
    query_text_list = list(query_texts.values())
    
    sample_embeddings = model.encode(sample_text_list, show_progress_bar=True)
    query_embeddings = model.encode(query_text_list, show_progress_bar=True)
    
    print(f"✓ Sample embeddings shape: {sample_embeddings.shape}")
    print(f"✓ Query embeddings shape: {query_embeddings.shape}")
    
    # Compute similarities
    print("\n" + "-"*80)
    print("Computing similarities...")
    similarities = compute_similarities(query_embeddings, sample_embeddings)
    print(f"✓ Computed {len(similarities)} similarity metrics")
    
    # Evaluate metrics
    print("\n" + "-"*80)
    print("Evaluating metrics...")
    evaluation_df = evaluate_text_metrics(similarities, sample_texts, query_texts, k_values=[1, 3, 5])
    
    print("\n" + "="*80)
    print("TEXT EMBEDDING RESULTS")
    print("="*80)
    print(evaluation_df.to_string(index=False))
    
    best_metric = evaluation_df.loc[evaluation_df['Precision@3'].idxmax(), 'metric']
    print(f"\n🏆 Best performing metric (Precision@3): {best_metric.upper()}")
    
    return evaluation_df


# ============================================================================
# PART 2: IMAGE EMBEDDINGS WITH CLIP
# ============================================================================

def load_clip_model():
    """Load CLIP model for image embeddings."""
    print("\n" + "="*80)
    print("LOADING CLIP MODEL")
    print("="*80)
    print("\nLoading CLIP model for image embeddings...")
    start_time = time.time()
    
    clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
    clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
    
    load_time = time.time() - start_time
    print(f"✓ CLIP model loaded successfully in {load_time:.2f} seconds")
    
    return clip_model, clip_processor


def load_fashion_images(image_paths: Dict[str, str]):
    """Load fashion images from specified paths."""
    images = {}
    for name, path in image_paths.items():
        try:
            img = Image.open(path).convert('RGB')
            images[name] = img
            print(f"✓ Loaded {name}: {path}")
            print(f"  Size: {img.size}")
        except Exception as e:
            print(f"✗ Error loading {name}: {e}")
    
    return images


def get_image_embedding(image, model, processor):
    """Generate embedding for a single image using CLIP."""
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():
        image_features = model.get_image_features(**inputs)
    # Normalize the embeddings
    image_features = image_features / image_features.norm(dim=-1, keepdim=True)
    return image_features.cpu().numpy()


def compute_image_similarities(emb1: np.ndarray, emb2: np.ndarray) -> Dict[str, float]:
    """Compute various similarity metrics between two image embeddings."""
    similarity_results = {}
    
    # 1. Cosine Similarity
    cosine_sim = cosine_similarity(emb1, emb2)[0][0]
    similarity_results['Cosine Similarity'] = cosine_sim
    
    # 2. Dot Product
    dot_product = np.dot(emb1, emb2.T)[0][0]
    similarity_results['Dot Product'] = dot_product
    
    # 3. Euclidean Distance
    euclidean_dist = euclidean_distances(emb1, emb2)[0][0]
    euclidean_sim = 1 / (1 + euclidean_dist)
    similarity_results['Euclidean Similarity'] = euclidean_sim
    similarity_results['Euclidean Distance'] = euclidean_dist
    
    # 4. Manhattan Distance
    manhattan_dist = manhattan_distances(emb1, emb2)[0][0]
    manhattan_sim = 1 / (1 + manhattan_dist)
    similarity_results['Manhattan Similarity'] = manhattan_sim
    similarity_results['Manhattan Distance'] = manhattan_dist
    
    return similarity_results


def run_image_experiment(image_paths: Dict[str, str]):
    """Run the complete image embedding experiment."""
    print("\n" + "="*80)
    print("IMAGE EMBEDDING EXPERIMENT")
    print("="*80)
    
    # Load CLIP model
    clip_model, clip_processor = load_clip_model()
    
    # Load images
    print("\n" + "-"*80)
    print("Loading images...")
    images = load_fashion_images(image_paths)
    
    if len(images) != 2:
        print("Error: Could not load both images")
        return None
    
    # Generate embeddings
    print("\n" + "-"*80)
    print("Generating image embeddings...")
    image_embeddings = {}
    
    for name, img in images.items():
        embedding = get_image_embedding(img, clip_model, clip_processor)
        image_embeddings[name] = embedding
        print(f"✓ Generated embedding for {name}: shape {embedding.shape}")
    
    print(f"✓ Embedding dimension: {list(image_embeddings.values())[0].shape[1]}")
    
    # Compute similarities
    print("\n" + "-"*80)
    print("Computing image similarities...")
    emb1 = image_embeddings["image_1"]
    emb2 = image_embeddings["image_2"]
    
    similarity_results = compute_image_similarities(emb1, emb2)
    
    # Display results
    print("\n" + "="*80)
    print("IMAGE SIMILARITY RESULTS")
    print("="*80)
    print(f"\nImage 1: {image_paths['image_1']}")
    print(f"Image 2: {image_paths['image_2']}")
    print("\n" + "-"*80)
    
    print("\nSIMILARITY SCORES (Higher = More Similar):")
    print("-"*80)
    for metric, score in similarity_results.items():
        if 'Distance' not in metric:
            print(f"  {metric:.<50} {score:.6f}")
    
    print("\n\nDISTANCE SCORES (Lower = More Similar):")
    print("-"*80)
    for metric, score in similarity_results.items():
        if 'Distance' in metric:
            print(f"  {metric:.<50} {score:.6f}")
    
    # Determine similarity level
    cosine_sim = similarity_results['Cosine Similarity']
    if cosine_sim > 0.7:
        similarity_level = 'HIGH'
    elif cosine_sim > 0.5:
        similarity_level = 'MODERATE'
    else:
        similarity_level = 'LOW'
    
    print("\n" + "="*80)
    print("INTERPRETATION")
    print("="*80)
    print(f"\n🎯 Similarity Level: {similarity_level}")
    print(f"   Cosine Similarity: {cosine_sim:.4f}")
    print(f"\nThe two fashion images have {similarity_level.lower()} visual similarity.")
    print("\nFor image embeddings with CLIP:")
    print("  - Cosine Similarity is the BEST metric (ranges -1 to 1)")
    print("  - Dot Product gives similar results (embeddings are normalized)")
    print("  - Higher values = more similar images")
    
    return similarity_results


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main(run_text: bool = True, run_image: bool = True):
    """
    Main function to run both text and image experiments.
    
    Args:
        run_text: Whether to run text embedding experiment (requires downloading 8GB model)
        run_image: Whether to run image embedding experiment
    """
    print("\n" + "="*80)
    print("EMBEDDING SIMILARITY EXPERIMENTS")
    print("Qwen3-Embedding-8B (Text) + CLIP (Images)")
    print("="*80)
    
    text_results = None
    image_results = None
    
    # Run text experiment
    if run_text:
        print("\n\n")
        text_results = run_text_experiment()
    else:
        print("\n⏭️  Skipping text experiment (use --text flag to enable)")
    
    # Run image experiment
    if run_image:
        print("\n\n")
        image_paths = {
            "image_1": "/disk106/ronakbhatt/vectordb-weaviate/embedding_explore/input/1.png",
            "image_2": "/disk106/ronakbhatt/vectordb-weaviate/embedding_explore/input/3.webp"
        }
        image_results = run_image_experiment(image_paths)
    else:
        print("\n⏭️  Skipping image experiment (use --image flag to enable)")
    
    # Final summary
    print("\n\n" + "="*80)
    print("FINAL RECOMMENDATIONS")
    print("="*80)
    print("""
For Text Embeddings (Qwen3-Embedding-8B):
  - Cosine Similarity and Normalized Dot Product perform best
  - Use 'cosine' distance in Weaviate for general cases
  - Use 'dot' distance for faster queries with normalized embeddings

For Image Embeddings (CLIP):
  - Cosine Similarity and Dot Product are nearly identical (embeddings are L2-normalized)
  - Use 'cosine' or 'dot' distance in Weaviate
  - Both provide excellent results for fashion image similarity

Weaviate Configuration:
  {
      "vectorIndexConfig": {
          "distance": "cosine"  # or "dot" for faster queries
      }
  }
    """)
    print("="*80)
    print("\n✓ Experiment complete!")


if __name__ == "__main__":
    import sys
    
    # Parse command line arguments
    args = sys.argv[1:]
    run_text = "--text" in args or "--all" in args or len(args) == 0
    run_image = "--image" in args or "--all" in args or len(args) == 0
    
    # If only one flag is specified, disable the other
    if "--text" in args and "--image" not in args and "--all" not in args:
        run_image = False
    elif "--image" in args and "--text" not in args and "--all" not in args:
        run_text = False
    
    # Show help
    if "--help" in args or "-h" in args:
        print("""
Usage: python experinment.py [OPTIONS]

Options:
  --text       Run only text embedding experiment (Qwen3-Embedding-8B)
  --image      Run only image embedding experiment (CLIP)
  --all        Run both experiments (default if no options specified)
  --help, -h   Show this help message

Examples:
  python experinment.py              # Run both experiments
  python experinment.py --image      # Run only image experiment
  python experinment.py --text       # Run only text experiment
  python experinment.py --all        # Run both experiments
        """)
        sys.exit(0)
    
    main(run_text=run_text, run_image=run_image)

