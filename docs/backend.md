# Backend Reference

## FastAPI Endpoints

| Method | Path | Auth | Rate Limit | Description |
|--------|------|------|-----------|-------------|
| `GET` | `/health` | None | None | Liveness probe; checks DB connectivity |
| `GET` | `/api/schema` | API Key | 60/min | Returns all tables and columns |
| `POST` | `/api/query` | API Key | 10/min | Natural-language → SQL → results |
| `GET` | `/{path}` | None | None | SPA fallback (serves `index.html`) |

**Request (`POST /api/query`):**
```json
{ "question": "How many rides last month?", "table_context": ["ride_bookings"] }
```

**Response:**
```json
{ "sql": "SELECT ...", "columns": ["cnt"], "rows": [[1523]], "summary": "There were 1,523 rides." }
```

Authentication uses the `X-API-Key` header. Set `api_key` in settings to enable it; leave unset to disable (dev mode).

---

## LangGraph Agent

> For full detail on nodes, prompts, routing, and extension patterns see [langgraph.md](langgraph.md).



### Agent State

Defined in `graph/state.py` as a `TypedDict`:

```
question        (input)  Natural-language question
table_context   (input)  Optional list of table names to scope schema
schema_desc     (node)   Formatted schema text passed to LLM
sql             (node)   Generated (or fixed) SQL string
retry_count     (node)   Number of fix attempts so far
columns         (node)   Column names from query result
rows            (node)   Result rows (list of lists)
db_error        (node)   None on success; error message string on failure
summary         (node)   1–2 sentence plain-English answer
```

### Agent Flow

```mermaid
flowchart TD
    START([START]) --> fetch_schema

    fetch_schema["fetch_schema\nnodes.py:61\nLoad schema from DB\n(cached 300 s)"]
    fetch_schema --> generate_sql

    generate_sql["generate_sql\nnodes.py:72\nLLM call: SQL_GENERATION\nTemperature = 0"]
    generate_sql --> execute_sql

    execute_sql["execute_sql\nnodes.py:81\nValidate FROM clause\nRead-only asyncpg txn\nTimeout: 30 s"]

    execute_sql -->|"db_error == None"| summarize
    execute_sql -->|"error AND retry_count < max_retries"| fix_sql
    execute_sql -->|"error AND retry_count >= max_retries"| fatal_error

    fix_sql["fix_sql\nnodes.py:99\nLLM call: SQL_FIX\nIncrement retry_count"]
    fix_sql --> execute_sql

    summarize["summarize\nnodes.py:110\nLLM call: SUMMARIZE\nSamples ≤ 20 rows"]
    summarize --> END([END])

    fatal_error["fatal_error\ngraph.py:14\nRaise RuntimeError\n→ HTTP 500"]
    fatal_error --> END
```

### Node Descriptions

| Node | File:Line | What it does |
|------|-----------|-------------|
| `fetch_schema` | `nodes.py:61` | Calls `get_schema_for_agent()` (cached). Filters by `table_context` if provided. Formats schema as human-readable text for the LLM. |
| `generate_sql` | `nodes.py:72` | Builds `SQL_GENERATION` prompt with schema + question. LLM call at temperature 0. Strips markdown fences and trailing semicolons. |
| `execute_sql` | `nodes.py:81` | Validates FROM clause presence. Executes in a read-only asyncpg transaction with a configurable timeout. Sets `db_error=None` on success. |
| `fix_sql` | `nodes.py:99` | Builds `SQL_FIX` prompt with original SQL + error message + schema. Gets corrected SQL from LLM. Increments `retry_count`. |
| `summarize` | `nodes.py:110` | Samples up to 20 rows. Calls `SUMMARIZE` prompt to produce a 1–2 sentence plain-English answer. |

### Routing (`graph/routing.py`)

```python
def route_after_execute(state: AgentState) -> str:
    if state.get("db_error") is None:
        return "summarize"
    if state.get("retry_count", 0) < settings.agent_max_retries:
        return "fix_sql"
    return "fatal_error"
```

`agent_max_retries` defaults to `1` (one fix attempt before giving up).

---

## Database Layer (`db.py`)

```mermaid
graph LR
    Agent -->|"get_schema_for_agent()"| Cache{"In-memory cache\n300 s TTL"}
    Cache -->|miss| PG[(PostgreSQL\ninformation_schema)]
    Cache -->|hit| Agent
    Agent -->|"execute_query(sql)"| Pool["asyncpg pool\nmin=1 max=10"]
    Pool -->|"read-only txn\ntimeout 30 s"| PG
```

- **`get_pool()`** — Lazy singleton. Creates the asyncpg connection pool on first call.
- **`get_schema_for_agent()`** — Returns `{table: [(col, type, sample_values)]}`. Samples up to 8 distinct values from text columns so the LLM has data examples. Results cached for 300 s.
- **`execute_query(sql)`** — Acquires a connection, opens a read-only transaction, prepares and fetches the query, and returns `(columns, rows)`. Read-only enforcement is the primary SQL injection mitigation.

---

## Configuration (`settings.py`)

All settings come from environment variables (or Azure Key Vault in production).

| Setting | Default | Description |
|---------|---------|-------------|
| `database_url` | — | PostgreSQL DSN |
| `db_query_timeout_seconds` | `30` | Max query execution time |
| `llm_api_key` | — | API key for LLM endpoint |
| `llm_model` | `gpt-4o` | Model name |
| `llm_base_url` | `None` | Override for non-OpenAI endpoints |
| `api_key` | `None` | HTTP API key (`None` = disabled) |
| `agent_max_retries` | `1` | Fix attempts before fatal error |
| `rate_limit_query` | `10/min` | Rate limit for `/api/query` |
| `rate_limit_schema` | `60/min` | Rate limit for `/api/schema` |
| `secret_store` | `env` | `env` or `azure` |
| `otel_exporter` | `console` | `console` or `azure` |

---

## Observability

- **Structured logs** (structlog): JSON lines with `correlation_id`, `latency_ms`, event name, and exception info.
- **OpenTelemetry spans**: Auto-instrumented for FastAPI and AsyncPG. Exportable to Azure Application Insights.
- **Correlation ID**: Every request stamped with a UUID by `CorrelationIDMiddleware` and propagated to all logs and child spans.

Key log events emitted by nodes: `sql_generated`, `db_executed`, `sql_error`, `sql_fixed`, `summary_generated`, `query_failed`.
