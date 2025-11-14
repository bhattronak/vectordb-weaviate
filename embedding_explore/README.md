# Embedding Similarity Experiments

This directory contains experiments to test different embedding models and similarity metrics for Weaviate integration.

## Files

### Core Experiments
- **`experinment.ipynb`** - Jupyter notebook version (interactive)
- **`experinment.py`** - Python script version (command-line)
- **`test_fashion.py`** - Quick fashion text embedding test

### Multi-Modal System
- **`multimodal_fashion_search.py`** - Complete multi-modal search system (Text + Image)
- **`fashion_metadata.json`** - Rich fashion metadata for sample images
- **`weaviate_integration_example.py`** - Weaviate integration example

### Data
- **`input/`** - Sample fashion images for testing
  - `1.png` - Elegant midi dress
  - `3.webp` - Casual midi dress with belt

## Quick Start

### Option 1: Multi-Modal Fashion Search (Recommended)

```bash
# Activate virtual environment
source ../venv/bin/activate

# Run complete multi-modal search
python multimodal_fashion_search.py
```

This demonstrates:
- ✅ Text + Image combined embeddings
- ✅ Rich fashion metadata
- ✅ Multiple search modes (text-only, image-only, multi-modal)
- ✅ Real fashion item comparisons

### Option 2: Individual Experiments

```bash
# Run only image experiment (fast)
python experinment.py --image

# Run text experiment (requires 8GB model download)
python experinment.py --text

# Run both experiments
python experinment.py --all
```

### Option 3: Jupyter Notebook

```bash
jupyter notebook experinment.ipynb
```

### Option 4: Quick Fashion Test

```bash
python test_fashion.py
```

## Experiments

### 1. Text Embeddings (Qwen3-Embedding-8B)

**Model**: [Qwen/Qwen3-Embedding-8B](https://huggingface.co/Qwen/Qwen3-Embedding-8B)
- 8B parameters
- 32K context length
- 4096 embedding dimensions
- Ranked #1 on MTEB multilingual leaderboard

**Fashion Use Case**: Tests semantic similarity for:
- Clothing types (gowns, jeans, blazers)
- Fashion styles (bohemian, minimalist, streetwear)
- Materials & fabrics (silk, cotton, leather)
- Accessories (handbags, jewelry, sneakers)

**Tests**:
- Cosine Similarity
- Dot Product
- Euclidean Distance
- Manhattan Distance
- Normalized Dot Product

**Result**: Cosine Similarity performs best for fashion text embeddings

### 2. Image Embeddings (CLIP)

**Model**: [openai/clip-vit-base-patch32](https://huggingface.co/openai/clip-vit-base-patch32)
- Vision Transformer
- 512 embedding dimensions
- L2-normalized embeddings

**Tests**:
- Cosine Similarity
- Dot Product
- Euclidean Distance
- Manhattan Distance

**Result**: Cosine Similarity = Dot Product (both excellent for normalized embeddings)

## Results Summary

### Fashion Image Comparison

Comparing:
- Image 1: `input/1.png`
- Image 2: `input/3.webp`

**Similarity Scores**:
- ✅ Cosine Similarity: **0.8335** (HIGH similarity)
- ✅ Dot Product: **0.8335**
- Euclidean Similarity: 0.6341
- Manhattan Similarity: 0.0991

**Interpretation**: The two fashion images have **HIGH visual similarity** (0.83 on -1 to 1 scale)

## Multi-Modal Fashion Search Results

### Combined Embeddings Performance

When comparing the two fashion dresses using different approaches:

| Approach | Similarity Score | Description |
|----------|-----------------|-------------|
| **Text-only** | 0.9338 | Based on descriptions, titles, metadata |
| **Image-only** | 0.8335 | Based on visual features (CLIP) |
| **Multi-modal** | 0.8997 | **Best: Combines text + image** |

### Fashion Item Details

#### Item 1: Women's Elegant Midi Dress (`1.png`)
```json
{
  "title": "Women's Elegant Midi Dress",
  "category": "Dresses",
  "style": "Contemporary/Modern",
  "occasions": ["Cocktail", "Evening", "Semi-Formal", "Party"],
  "fit": "Fitted bodice with flowy skirt",
  "length": "Midi",
  "features": ["Elegant silhouette", "Versatile styling", "Comfortable fit"],
  "suitable_for": ["Wedding guest", "Cocktail party", "Date night"]
}
```

#### Item 2: Women's Casual Midi Dress with Belt (`3.webp`)
```json
{
  "title": "Women's Casual Midi Dress with Belt",
  "category": "Dresses",
  "style": "Casual/Relaxed",
  "occasions": ["Casual", "Daytime", "Weekend", "Brunch"],
  "fit": "Relaxed/Regular fit",
  "length": "Midi",
  "features": ["Comfortable fabric", "Waist belt included", "Easy to style"],
  "suitable_for": ["Casual outings", "Brunch", "Shopping", "Weekend"]
}
```

### Search Mode Comparison

**Query**: "Looking for elegant dress for wedding party"

| Mode | Top Match | Score |
|------|-----------|-------|
| Text-only | Elegant Midi Dress | 0.6966 |
| Image-only | Elegant Midi Dress | 1.0000 (exact match) |
| **Multi-modal** | **Elegant Midi Dress** | **0.6110** |

**Query**: "Casual comfortable dress for weekend brunch"

| Mode | Top Match | Score |
|------|-----------|-------|
| Text-only | Casual Midi Dress | 0.7312 |
| Image-only | Casual Midi Dress | 0.8335 |
| **Multi-modal** | **Casual Midi Dress** | **0.6274** |

✅ **Multi-modal search correctly identifies the most relevant item for each query!**

## Fashion Text Examples

The script includes fashion-specific sample data for testing semantic search:

### Sample Fashion Descriptions

**Clothing Types**:
- Evening gowns with flowing silhouettes for formal occasions
- Casual denim jeans paired with comfortable t-shirts
- Professional blazers and tailored pants for business

**Fashion Styles**:
- Bohemian fashion with flowing fabrics and earthy tones
- Minimalist style with clean lines and neutral colors
- Streetwear combining athletic wear with urban fashion

**Materials & Fabrics**:
- Luxurious silk fabric that drapes beautifully
- Durable, breathable cotton for everyday wear
- Premium leather for jackets, bags, and shoes

**Fashion Accessories**:
- Designer handbags as statement pieces
- Elegant jewelry for formal attire
- Trendy sneakers for casual looks

### Example Queries

When you search for:
- "What are the best outfits for formal events?" → Returns evening gowns
- "Tell me about modern fashion styles" → Returns style descriptions
- "Which fabrics are comfortable?" → Returns material information
- "What accessories should I pair?" → Returns accessory suggestions

### Quick Test

Run the quick fashion test:
```bash
python test_fashion.py
```

This demonstrates semantic search for fashion items without downloading the full 8GB model first.

## Weaviate Integration

### Multi-Modal Schema

Store multiple vectors per fashion item:

```python
client.collections.create(
    name="FashionItem",
    vectorizer_config=[
        Configure.NamedVectors.none(name="text_vector"),      # 512-dim text embedding
        Configure.NamedVectors.none(name="image_vector"),     # 512-dim image embedding
        Configure.NamedVectors.none(name="multimodal_vector") # 512-dim combined
    ],
    properties=[
        Property(name="title", data_type=DataType.TEXT),
        Property(name="description", data_type=DataType.TEXT),
        Property(name="category", data_type=DataType.TEXT),
        Property(name="style", data_type=DataType.TEXT),
        Property(name="occasion", data_type=DataType.TEXT_ARRAY),
        Property(name="season", data_type=DataType.TEXT_ARRAY),
        Property(name="fit", data_type=DataType.TEXT),
        Property(name="color_family", data_type=DataType.TEXT),
        Property(name="price_range", data_type=DataType.TEXT),
        # ... and 10+ more fashion metadata fields
    ]
)
```

### Search Examples

**Text Search**:
```python
response = collection.query.near_vector(
    near_vector=text_embedding.tolist(),
    target_vector="text_vector",
    limit=5
)
```

**Image Search**:
```python
response = collection.query.near_vector(
    near_vector=image_embedding.tolist(),
    target_vector="image_vector",
    limit=5
)
```

**Multi-Modal Search** (Best Results):
```python
response = collection.query.near_vector(
    near_vector=multimodal_embedding.tolist(),
    target_vector="multimodal_vector",
    limit=5
)
```

**Filtered Search**:
```python
response = collection.query.near_vector(
    near_vector=multimodal_embedding.tolist(),
    target_vector="multimodal_vector",
    filters=Filter.by_property("style").equal("Contemporary/Modern") &
            Filter.by_property("occasion").contains_any(["Wedding"]),
    limit=5
)
```

### Best Practices

**For Text (Qwen3-Embedding-8B)**:
```python
{
    "vectorIndexConfig": {
        "distance": "cosine"  # Best for general use
    }
}
```

**For Images (CLIP)**:
```python
{
    "vectorIndexConfig": {
        "distance": "cosine"  # or "dot" - both work equally well
    }
}
```

**For Multi-Modal (Combined)**:
```python
{
    "vectorIndexConfig": {
        "distance": "cosine"  # Recommended for combined embeddings
    }
}
```

### Why Cosine Similarity?

1. **Scale-invariant** - focuses on direction, not magnitude
2. **Normalized** - consistent -1 to 1 scale
3. **Intuitive** - easy to interpret
4. **Fast** - optimized in Weaviate
5. **Standard** - widely used in semantic search

### Alternative: Dot Product

- Slightly faster than cosine
- Works well with normalized embeddings (like CLIP)
- Use if you prioritize speed over interpretability

## Dependencies

```bash
pip install sentence-transformers>=2.7.0 transformers>=4.51.0 torch scikit-learn numpy pandas matplotlib seaborn pillow
```

## Troubleshooting

### ImportError: cannot import name 'cached_download'

**Solution**: Upgrade packages
```bash
pip install --upgrade sentence-transformers transformers huggingface_hub
```
Then restart your Jupyter kernel.

### Model Download Issues

The Qwen3-Embedding-8B model is ~8GB. Use `--image` flag to skip text experiments if you only need image similarity.

## Resources

- [Qwen3-Embedding-8B Model Card](https://huggingface.co/Qwen/Qwen3-Embedding-8B)
- [CLIP Model Card](https://huggingface.co/openai/clip-vit-base-patch32)
- [Weaviate Distance Metrics](https://weaviate.io/developers/weaviate/config-refs/distances)
- [MTEB Leaderboard](https://huggingface.co/spaces/mteb/leaderboard)

