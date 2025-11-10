# Quick Reference Guide

## Activate Environment

```bash
cd /Users/ronakbhatt/d2s_ai/search-engine
source venv/bin/activate
```

## Environment Variables

All API keys are stored in `.env` file:
```bash
# View your .env file
cat .env

# API keys are loaded automatically when app starts
# See ENV_SETUP.md for details
```

## Run Application

```bash
# Simple run
python main.py

# With auto-reload
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Or using make
make run
```

## Development Commands

```bash
# Format code
make format         # or: black . && isort .

# Lint code
make lint          # or: pylint *.py

# Run tests
make test          # or: pytest -v

# Clean cache
make clean

# See all commands
make help
```

## Common Tasks

### Before Committing
```bash
make format        # Format code
make lint          # Check for issues
pytest tests/test_models.py -v  # Run tests
```

### Check Package Versions
```bash
pip list | grep -E "fastapi|weaviate|torch|pylint"
```

### Update Dependencies
```bash
pip install --upgrade <package-name>
pip freeze > requirements.txt
```

## API Endpoints

- **http://localhost:8000** - API root
- **http://localhost:8000/docs** - Swagger UI
- **http://localhost:8000/redoc** - ReDoc

## Important Files

- `main.py` - FastAPI application
- `weaviate_client.py` - Database client
- `models.py` - Data models
- `image_embedder.py` - CLIP model
- `requirements.txt` - Dependencies
- `pyproject.toml` - Tool configs
- `.pylintrc` - Pylint settings

## Troubleshooting

### Virtual environment not working?
```bash
deactivate
source venv/bin/activate
```

### Port 8000 in use?
```bash
lsof -ti:8000 | xargs kill -9
```

### Import errors?
```bash
source venv/bin/activate
pip install -r requirements.txt
```

## Documentation

- `README.md` - User guide
- `DEV_SETUP.md` - Setup instructions
- `SETUP_COMPLETE.md` - What was installed
- `SEARCH_GUIDE.md` - Search functionality
- `KNOWN_ISSUES.md` - Known issues

---

**Note:** If you see numpy segfault errors when running tests with the full app, this is a known macOS ARM issue. The app itself runs fine; it's just a testing environment issue. Run tests with: `pytest tests/test_models.py -v`

