# Environment Variables Setup

## Overview

All API keys and configuration are now stored in the `.env` file for security and ease of management. This prevents sensitive credentials from being committed to version control.

## Files Updated

### 1. `.env` (CREATED)
Contains all API keys and configuration:
- `WEAVIATE_REST_ENDPOINT` - Your Weaviate Cloud endpoint
- `WEAVIATE_API_KEY` - Your Weaviate API key
- `OPENAI_API_KEY` - Your OpenAI API key (for docker-compose modules)
- Application settings (host, port, debug mode)
- Model configuration
- HNSW index parameters

**⚠️ IMPORTANT: Never commit `.env` to git! It's already in `.gitignore`**

### 2. `weaviate_client.py` (UPDATED)
Now reads configuration from environment variables:
```python
from dotenv import load_dotenv
import os

load_dotenv()  # Loads .env file

self.rest_endpoint = os.getenv("WEAVIATE_REST_ENDPOINT", "default-value")
self.api_key = os.getenv("WEAVIATE_API_KEY", "default-value")
```

### 3. `main.py` (UPDATED)
Loads environment variables at startup:
```python
from dotenv import load_dotenv

load_dotenv()  # Loads .env file at app startup
```

### 4. `docker-compose.yml` (UPDATED)
Now reads OpenAI API key from environment:
```yaml
environment:
  OPENAI_APIKEY: ${OPENAI_API_KEY}
```

## How It Works

1. **On Application Startup:**
   - `main.py` loads `.env` file using `python-dotenv`
   - All environment variables become available to the application
   - `weaviate_client.py` reads `WEAVIATE_REST_ENDPOINT` and `WEAVIATE_API_KEY`

2. **With Docker Compose:**
   - Docker Compose reads `.env` file automatically
   - `OPENAI_API_KEY` is passed to Weaviate container
   - No hardcoded secrets in docker-compose.yml

## Setup Instructions

### For New Setup

1. Copy the example file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your actual credentials:
   ```bash
   nano .env
   # or
   code .env
   ```

3. Update the values:
   ```env
   WEAVIATE_REST_ENDPOINT=your-endpoint.weaviate.cloud
   WEAVIATE_API_KEY=your-actual-api-key
   OPENAI_API_KEY=your-openai-key
   ```

### Existing Setup (Already Done)

Your `.env` file is already created with your current credentials! You can verify:
```bash
cat .env
```

## Running the Application

### Python Application
Just run as normal - environment variables are loaded automatically:
```bash
python main.py
# or
make run
```

### Docker Compose
Docker Compose automatically reads `.env`:
```bash
docker-compose up -d
```

## Security Best Practices

### ✅ DO:
- Keep `.env` file in `.gitignore` (already done)
- Use different `.env` files for development, staging, and production
- Share `.env.example` with your team (no sensitive data)
- Use strong, unique API keys
- Rotate API keys periodically

### ❌ DON'T:
- Commit `.env` to version control
- Share `.env` file in public channels
- Hardcode API keys in source code
- Use production keys in development

## Environment Variables Reference

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `WEAVIATE_REST_ENDPOINT` | Weaviate Cloud endpoint | `abc123.weaviate.cloud` |
| `WEAVIATE_API_KEY` | Weaviate API authentication key | `your-api-key-here` |
| `OPENAI_API_KEY` | OpenAI API key (for modules) | `sk-proj-...` |

### Optional Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `HOST` | API server host | `0.0.0.0` |
| `PORT` | API server port | `8000` |
| `DEBUG` | Debug mode | `False` |
| `CLIP_MODEL_NAME` | CLIP model to use | `clip-ViT-B-32` |
| `HNSW_EF_CONSTRUCTION` | HNSW construction param | `128` |
| `HNSW_MAX_CONNECTIONS` | HNSW max connections | `64` |
| `HNSW_EF` | HNSW search param | `64` |

## Troubleshooting

### "API key not properly configured" Warning

If you see this warning:
```
WARNING - Weaviate API key not properly configured
```

**Solution:**
1. Check `.env` file exists: `ls -la .env`
2. Verify API key is set: `grep WEAVIATE_API_KEY .env`
3. Ensure no quotes around the value in `.env`
4. Restart the application

### Environment Variables Not Loading

**Solution:**
```bash
# Check if python-dotenv is installed
pip list | grep dotenv

# If not installed
pip install python-dotenv

# Verify .env file location
pwd  # Should be in project root
ls -la .env
```

### Docker Compose Can't Find Variables

**Solution:**
```bash
# Ensure .env is in the same directory as docker-compose.yml
ls -la docker-compose.yml .env

# Test variable substitution
docker-compose config | grep OPENAI_APIKEY
```

## Advanced Configuration

### Multiple Environments

Create separate env files:
```bash
.env.development
.env.staging
.env.production
```

Load specific file:
```python
from dotenv import load_dotenv
load_dotenv('.env.production')
```

### Override Environment Variables

Environment variables in your shell take precedence:
```bash
export WEAVIATE_API_KEY="different-key"
python main.py  # Uses "different-key"
```

## Verification

Test that environment variables are loaded correctly:

```bash
# Run Python and check
python3 << EOF
from dotenv import load_dotenv
import os

load_dotenv()
print("Weaviate Endpoint:", os.getenv("WEAVIATE_REST_ENDPOINT"))
print("API Key Set:", bool(os.getenv("WEAVIATE_API_KEY")))
print("OpenAI Key Set:", bool(os.getenv("OPENAI_API_KEY")))
EOF
```

## Migration Complete ✅

All API keys have been successfully moved from source code to `.env`:

- ✅ Weaviate credentials removed from `weaviate_client.py`
- ✅ OpenAI key removed from `docker-compose.yml`
- ✅ `.env` file created with all credentials
- ✅ Code updated to use `python-dotenv`
- ✅ `.env` is in `.gitignore`

**Your credentials are now secure and manageable!**

