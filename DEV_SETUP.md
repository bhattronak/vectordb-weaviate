# Development Environment Setup

This guide will help you set up your development environment for the Image Similarity Search API.

## Prerequisites

- Python 3.8 or higher
- pip or conda
- Git

## Quick Setup

### 1. Clone the Repository

```bash
cd /Users/ronakbhatt/d2s_ai/search-engine
```

### 2. Set Up Virtual Environment

Choose one of the following methods:

#### Option A: Using venv (Recommended)

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate  # On macOS/Linux
# or
venv\Scripts\activate  # On Windows
```

#### Option B: Using conda

```bash
# Create conda environment
conda create -n search-engine python=3.11 -y

# Activate it
conda activate search-engine
```

### 3. Install Dependencies

```bash
# Upgrade pip
pip install --upgrade pip

# Install project dependencies
pip install -r requirements.txt

# Install development tools
pip install pylint black pytest pytest-asyncio mypy isort flake8 autopep8
```

**Note:** If you encounter SSL certificate errors on macOS, use:

```bash
pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt
```

### 4. Configure Environment Variables

```bash
# Copy the example env file
cp .env.example .env

# Edit .env with your actual credentials
nano .env  # or use your preferred editor
```

### 5. Start Weaviate (Optional - for local development)

If you want to run Weaviate locally instead of using Weaviate Cloud:

```bash
docker-compose up -d
```

This will start:
- Weaviate server on `http://localhost:8080`
- CLIP model inference API
- Other transformer models

### 6. Run the Application

```bash
# Start the FastAPI server
python main.py

# Or with uvicorn directly
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- API: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Development Tools

### Code Formatting

```bash
# Format code with black
black .

# Sort imports with isort
isort .
```

### Linting

```bash
# Run pylint
pylint main.py weaviate_client.py models.py image_embedder.py

# Run flake8
flake8 .

# Run mypy for type checking
mypy main.py
```

### Auto-fix Code Style

```bash
# Auto-fix with autopep8
autopep8 --in-place --aggressive --aggressive -r .
```

### Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest tests/test_api.py

# Run with verbose output
pytest -v
```

## Project Structure

```
search-engine/
├── main.py                 # FastAPI application and routes
├── weaviate_client.py      # Weaviate database client
├── models.py               # Pydantic models
├── image_embedder.py       # CLIP model for image embeddings
├── requirements.txt        # Python dependencies
├── docker-compose.yml      # Docker setup for local Weaviate
├── .env.example            # Environment variables template
├── .gitignore              # Git ignore rules
├── pyproject.toml          # Tool configuration (black, isort, pytest, mypy)
├── .pylintrc               # Pylint configuration
├── README.md               # User documentation
├── SEARCH_GUIDE.md         # Search API guide
├── KNOWN_ISSUES.md         # Known issues and workarounds
├── QUICKSTART.md           # Quick start guide
└── DEV_SETUP.md            # This file
```

## Common Issues

### SSL Certificate Errors on macOS

If you encounter SSL errors when installing packages:

```bash
# Install certificates
/Applications/Python*/Install\ Certificates.command

# Or use trusted hosts
pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org <package>
```

### Docker Permission Errors

If Docker commands fail:

```bash
# Add your user to docker group
sudo usermod -aG docker $USER

# Log out and back in, then restart Docker
```

### Port Already in Use

If port 8000 is already in use:

```bash
# Use a different port
uvicorn main:app --reload --port 8001

# Or kill the process using port 8000
lsof -ti:8000 | xargs kill -9
```

### CLIP Model Download

The first time you run the application, it will download the CLIP model (~500MB). This is normal and only happens once. The model is cached in `~/.cache/torch/sentence_transformers/`.

## Contributing

### Before Committing

1. **Format your code:**
   ```bash
   black .
   isort .
   ```

2. **Run linters:**
   ```bash
   pylint main.py weaviate_client.py models.py image_embedder.py
   flake8 .
   ```

3. **Run tests:**
   ```bash
   pytest
   ```

4. **Check types:**
   ```bash
   mypy main.py
   ```

### Code Style Guidelines

- Follow PEP 8
- Use type hints where possible
- Write docstrings for functions and classes
- Keep functions focused and under 50 lines
- Maximum line length: 100 characters
- Use meaningful variable names

## Useful Commands

```bash
# Check Python version
python --version

# List installed packages
pip list

# Check for outdated packages
pip list --outdated

# Update a specific package
pip install --upgrade <package-name>

# Create requirements.txt from current environment
pip freeze > requirements.txt

# Clean up pycache
find . -type d -name "__pycache__" -exec rm -r {} +

# Clean up .pyc files
find . -type f -name "*.pyc" -delete
```

## Additional Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Weaviate Documentation](https://weaviate.io/developers/weaviate)
- [CLIP Model](https://github.com/openai/CLIP)
- [Sentence Transformers](https://www.sbert.net/)

## Getting Help

- Check `KNOWN_ISSUES.md` for common problems and solutions
- Review `README.md` for API usage
- See `SEARCH_GUIDE.md` for search functionality details
- Open an issue for bugs or feature requests

## Deactivating Environment

When you're done:

```bash
# If using venv
deactivate

# If using conda
conda deactivate
```

---

**Note:** This project uses Weaviate Cloud by default. If you want to use local Weaviate, update the connection settings in `weaviate_client.py` and start the Docker containers.

