# Architecture Overview

SQL Data Agent translates natural-language questions into PostgreSQL queries and returns results with an AI-generated summary and automatic chart visualization.

## System Diagram

```mermaid
graph TB
    subgraph Client
        Browser["Browser (React + Vite)"]
    end

    subgraph Backend ["Backend (FastAPI)"]
        API["FastAPI\n/api/query\n/api/schema\n/health"]
        Agent["LangGraph Agent\ngraph/graph.py"]
    end

    subgraph Data
        PG["PostgreSQL\n(asyncpg pool)"]
    end

    subgraph External
        LLM["LLM\n(OpenAI-compatible API)"]
        OTel["Azure Monitor\n(OpenTelemetry)"]
    end

    Browser -->|"POST /api/query\nGET /api/schema\n(Vite proxy → :8000)"| API
    API --> Agent
    Agent -->|"get_schema_for_agent()\nexecute_query()"| PG
    Agent -->|"SQL_GENERATION\nSQL_FIX\nSUMMARIZE prompts"| LLM
    API -->|"structured logs\nOTel spans"| OTel
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, Vite, Chart.js |
| Backend | FastAPI 0.136+, Python 3.14+ |
| Agent orchestration | LangGraph 0.3+ |
| LLM client | OpenAI SDK (OpenAI-compatible endpoint) |
| Database driver | AsyncPG 0.31+ |
| Database | PostgreSQL |
| Observability | OpenTelemetry + Structlog |
| Secret management | Env vars (dev) / Azure Key Vault (prod) |
| Python tooling | uv (dependency management + virtualenv) |
| Containerization | Docker + docker-compose |

## Repository Layout

```
sql_data_agent/
├── frontend/              # React + Vite SPA
│   └── src/
│       ├── App.jsx        # Central state container
│       ├── api.js         # Fetch wrappers
│       └── components/    # UI components
├── backend/               # FastAPI service
│   ├── main.py            # Routes, middleware, app factory
│   ├── agent.py           # Public entry point for run_query
│   ├── db.py              # AsyncPG pool + schema/query helpers
│   ├── llm.py             # LLMClient wrapper
│   ├── settings.py        # Pydantic settings
│   ├── secret_store.py    # Env / Azure Key Vault
│   ├── telemetry.py       # OpenTelemetry setup
│   └── graph/             # LangGraph agent
│       ├── graph.py       # StateGraph definition
│       ├── state.py       # AgentState TypedDict
│       ├── nodes.py       # Node implementations
│       ├── routing.py     # Conditional routing
│       ├── runner.py      # run_query() orchestrator
│       └── prompts.py     # LLM prompt templates
├── docker-compose.yml
└── docs/                  # This documentation
```

## Deployment

- **Local dev**: `docker compose up` starts PostgreSQL; run FastAPI with `uvicorn main:app` and the frontend with `npm run dev`.
- **Production**: Single Docker image (`Dockerfile`). Set secrets via Azure Key Vault (`secret_store=azure`). Telemetry exports to Azure Application Insights.

See [data-flow.md](data-flow.md) for a request walkthrough and [backend.md](backend.md) for API and agent details.
