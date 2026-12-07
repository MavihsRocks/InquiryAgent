# InquiryAgent

A modular AI-powered inquiry agent built with FastAPI, LangChain, and SQLAlchemy.

## Installation

### Prerequisites
- Python 3.11+
- Git

### 1. Clone the repository
```bash
git clone https://github.com/MavihsRocks/InquiryAgent.git
cd InquiryAgent
```

### 2. Create a virtual environment (recommended)
```bash
python -m venv venv
source venv/Scripts/activate  # Windows
# or
source venv/bin/activate      # macOS/Linux
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up environment variables
Copy the example environment file and configure your settings:
```bash
copy .env.example .env
```
Edit `.env` with your configuration (database connection, API keys, etc.).

### 5. Initialize the database
```bash
cd src
alembic upgrade head
# or run migrations as defined in config/
```

## Running the project

### Start the FastAPI server
```bash
uvicorn src.main:app --reload
```
The API will be available at `http://127.0.0.1:8000`.

### Access the documentation
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### Frontend
Open `frontend/index.html` in your browser or serve it with a static file server.

## Project structure
- `src/app/` — Main application code (API routes, agents, RAG, DB)
- `src/config/` — Configuration and settings
- `src/data/` — Data files and schemas
- `src/scripts/` — Helper scripts
- `frontend/` — Frontend assets
- `requirements.txt` — Python dependencies

## Testing
```bash
pytest
```
