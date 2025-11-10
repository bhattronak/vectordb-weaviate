# Search Guide - Two Ways to Find Images

Your API now supports **two complementary search methods**: visual similarity and metadata filtering.

## 🎯 Method 1: Visual Similarity Search

**Endpoint:** `POST /search`

**Use Case:** "Find images that **look like** this image"

**How it works:**
- Upload a query image
- CLIP generates 512-dimensional embedding
- Searches using cosine similarity
- Returns visually similar images with similarity scores

**Example:**
```bash
curl -X POST "http://localhost:8000/search" \
  -F "file=@query_image.jpg" \
  -F "limit=5"
```

**Response includes:**
- `similarity_score`: 0.999 = 99.9% similar
- Images ranked by visual similarity

---

## 📝 Method 2: Metadata Search

**Endpoint:** `GET /search-by-metadata`

**Use Case:** "Find images by **title, category, tags, description, or filename**"

**How it works:**
- GraphQL-based filtering on text fields
- No image upload needed
- Fast text-based search

### Supported Parameters

| Parameter | Type | Match Type | Example |
|-----------|------|------------|---------|
| `title` | string | Partial, case-insensitive | `?title=sunset` |
| `description` | string | Partial, case-insensitive | `?description=beach` |
| `category` | string | Exact match | `?category=photography` |
| `tags` | comma-separated | Any tag matches | `?tags=nature,landscape` |
| `filename` | string | Partial, case-insensitive | `?filename=IMG_` |
| `limit` | number | Max results | `?limit=20` |

### Examples

**Single parameter:**
```bash
# Search by title
curl "http://localhost:8000/search-by-metadata?title=sunset"

# Search by category
curl "http://localhost:8000/search-by-metadata?category=photography"

# Search by tags (finds images with ANY of these tags)
curl "http://localhost:8000/search-by-metadata?tags=nature,landscape,mountain"

# Search by description
curl "http://localhost:8000/search-by-metadata?description=beautiful"

# Search by filename
curl "http://localhost:8000/search-by-metadata?filename=IMG_2024"
```

**Combined search (AND logic):**
```bash
# Title AND category
curl "http://localhost:8000/search-by-metadata?title=mountain&category=vacation"

# Description AND tags
curl "http://localhost:8000/search-by-metadata?description=sunset&tags=beach,ocean"

# Multiple filters
curl "http://localhost:8000/search-by-metadata?title=red&category=test&limit=10"
```

**Python example:**
```python
import requests

# Search by metadata
response = requests.get(
    'http://localhost:8000/search-by-metadata',
    params={
        'title': 'sunset',
        'category': 'photography',
        'tags': 'nature,landscape',
        'limit': 10
    }
)
results = response.json()
for img in results:
    print(f"{img['filename']}: {img['title']}")
```

---

## 🔄 Comparison

| Feature | Visual Search | Metadata Search |
|---------|---------------|-----------------|
| **Endpoint** | `POST /search` | `GET /search-by-metadata` |
| **Input** | Image file | Query parameters |
| **Search basis** | Visual content | Text metadata |
| **Returns** | Similarity scores | No scores |
| **Speed** | Vector search | Text filtering |
| **Use case** | Similar looking images | Specific metadata |

---

## 💡 Pro Tips

1. **Combine both methods:**
   - Use metadata search to narrow down by category/tags
   - Then use visual search to find similar images within that subset

2. **Wildcard searches:**
   - All text searches support partial matching
   - Example: `title=sun` finds "Sunset", "Sunshine", "Sunny Day"

3. **Multiple tags:**
   - Comma-separated tags use OR logic
   - `tags=nature,landscape` finds images with EITHER tag

4. **Category is exact:**
   - Use exact category names for precision filtering
   - `category=photography` won't match "Photography" or "photo"

---

## 🚀 Quick Reference

```bash
# Visual similarity
POST /search (with image file)

# Text-based search by any field
GET /search-by-metadata?title=...
GET /search-by-metadata?description=...
GET /search-by-metadata?category=...
GET /search-by-metadata?tags=...
GET /search-by-metadata?filename=...

# Combined filters
GET /search-by-metadata?title=...&category=...&tags=...
```

**Interactive docs:** http://localhost:8000/docs

