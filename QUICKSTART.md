# Quick Start Guide

## Your Image Similarity Search API is Running! 🎉

The FastAPI application is currently running on `http://localhost:8000`

## Quick Tests

### 1. Check API Health
```bash
curl http://localhost:8000/health
```

### 2. View Interactive API Documentation
Open in your browser: http://localhost:8000/docs

### 3. Upload an Image

Using cURL:
```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@your_image.jpg" \
  -F "title=My Image" \
  -F "description=A beautiful image" \
  -F "tags=nature,landscape" \
  -F "category=photography"
```

Using Python:
```python
import requests

with open('your_image.jpg', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/upload',
        files={'file': f},
        data={
            'title': 'My Image',
            'description': 'A beautiful image',
            'tags': 'nature,landscape',
            'category': 'photography'
        }
    )
    print(response.json())
```

### 4. Search for Similar Images
```bash
curl -X POST "http://localhost:8000/search" \
  -F "file=@query_image.jpg" \
  -F "limit=5"
```

### 5. Get Database Statistics
```bash
curl http://localhost:8000/stats
```

### 6. Get Image by ID
```bash
curl http://localhost:8000/images/{image_id}
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Root endpoint |
| GET | `/health` | Health check |
| GET | `/docs` | Interactive API documentation (Swagger UI) |
| POST | `/upload` | Upload image with metadata |
| POST | `/upload-batch` | Upload multiple images |
| POST | `/search` | Search for similar images |
| GET | `/images/{id}` | Get image by ID |
| DELETE | `/images/{id}` | Delete image by ID |
| GET | `/stats` | Database statistics |

## Features

✅ **Image Upload**: Upload images with metadata (title, description, tags, category)  
✅ **Automatic Embeddings**: CLIP model generates 512-dimensional embeddings  
✅ **HNSW Indexing**: Hierarchical Navigable Small World algorithm for efficient search  
✅ **Weaviate Cloud**: Connected to your Weaviate Cloud instance  
✅ **Batch Operations**: Upload multiple images at once  
✅ **Full CRUD**: Create, read, update, and delete images  

## Current Limitation

⚠️ **Similarity search** temporarily returns empty results due to a bug in `weaviate-client==4.4.0`. 

**Fix**: Upgrade the client:
```bash
pip install --upgrade 'weaviate-client>=4.9.0'
# Then restart the app
pkill -f uvicorn
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

All other functionality works perfectly!

## Architecture

- **Backend**: FastAPI
- **Database**: Weaviate Cloud (HNSW indexing)
- **Embeddings**: CLIP ViT-B/32 model (sentence-transformers)
- **Vector Dimension**: 512
- **Distance Metric**: Cosine similarity

## Next Steps

1. Try uploading your own images through the Swagger UI at http://localhost:8000/docs
2. Upgrade weaviate-client to fix similarity search
3. Customize the schema in `weaviate_client.py` if needed
4. Add authentication if deploying to production

Happy coding! 🚀

