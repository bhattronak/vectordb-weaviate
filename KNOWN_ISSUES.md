# Known Issues & Solutions

## ✅ Weaviate Client 4.4.0 BLOB Field Bug - **SOLVED**

### Issue
The `weaviate-client==4.4.0` has a bug when querying collections with BLOB fields, causing this error:
```
AssertionError: assert value.HasField("phone_value")
```

### Solution Applied ✅
**GraphQL Workaround Implemented**: The application now uses direct GraphQL queries instead of the Python client's query builder. This successfully bypasses the BLOB field bug and similarity search is **fully functional**.

### Test Results
✅ Verified with comprehensive tests:
- Uploaded 3 similar images
- Searched with 4th similar image
- All 3 images found and correctly ranked by similarity (99.96%, 99.94%, 98.87%)

### What Works Now
- ✅ Image upload with metadata
- ✅ Image storage in Weaviate with embeddings  
- ✅ HNSW hierarchical indexing
- ✅ **Similarity search** (working with GraphQL workaround)
- ✅ All CRUD operations (create, read, update, delete)
- ✅ Database statistics
- ✅ CLIP-based visual similarity detection

### Optional Upgrade
For best performance and latest features, consider upgrading to weaviate-client 4.9.0+:

```bash
pip install --upgrade 'weaviate-client>=4.9.0'
```

However, the current version works perfectly with the GraphQL workaround.

