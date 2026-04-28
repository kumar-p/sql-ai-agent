# SQL Data Agent

Ask questions in plain English, get answers from your PostgreSQL database. The agent generates SQL, executes it in a read-only transaction, and returns results with an AI-generated summary and automatic chart visualization.

## How it works

```mermaid
graph LR
    User -->|natural language question| Frontend
    Frontend -->|POST /api/query| Backend
    Backend -->|SQL_GENERATION prompt| LLM
    LLM -->|SQL| Backend
    Backend -->|read-only query| PostgreSQL
    PostgreSQL -->|rows| Backend
    Backend -->|SUMMARIZE prompt| LLM
    LLM -->|summary| Backend
    Backend -->|sql + rows + summary| Frontend
    Frontend -->|chart / table + summary| User
```

## Quick Start

**Prerequisites**: Docker, Node.js 20+

```bash
# 1. Start PostgreSQL (seeds sample ride-bookings data)
docker compose up -d

# 2. Configure the backend
cp backend/.env.example backend/.env   # then fill in LLM credentials

# 3. Start the backend
cd backend
pip install -e .
uvicorn main:app --reload

# 4. Start the frontend (new terminal)
cd frontend
npm install
npm run dev
# → open http://localhost:5173
```

## Configuration

Set these environment variables (or populate `.env` in `backend/`):

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes | PostgreSQL DSN e.g. `postgresql://user:pass@localhost/db` |
| `LLM_API_KEY` | Yes | API key for your LLM provider |
| `LLM_MODEL` | No | Model name (default: `gpt-4o`) |
| `LLM_BASE_URL` | No | Override for non-OpenAI endpoints |
| `API_KEY` | No | Require `X-API-Key` header on all requests |
| `AGENT_MAX_RETRIES` | No | SQL fix attempts before giving up (default: `1`) |

For production deployment (Azure Key Vault, OpenTelemetry, Docker), see `backend/PRODUCTION_CHECKLIST.md`.

## Documentation

| Doc | Description |
|-----|-------------|
| [docs/architecture.md](docs/architecture.md) | System diagram, tech stack, repo layout |
| [docs/backend.md](docs/backend.md) | API endpoints, LangGraph agent, DB layer, config |
| [docs/frontend.md](docs/frontend.md) | Component tree, state management, chart detection |
| [docs/data-flow.md](docs/data-flow.md) | End-to-end request sequence, retry logic, error handling |

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, Vite, Chart.js |
| Backend | FastAPI, Python 3.12+ |
| Agent | LangGraph (StateGraph) |
| LLM | OpenAI-compatible API |
| Database | PostgreSQL via AsyncPG |
| Observability | OpenTelemetry + Structlog |
