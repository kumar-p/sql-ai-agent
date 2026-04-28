# End-to-End Data Flow

## Happy Path

```mermaid
sequenceDiagram
    actor User
    participant Browser as Browser (React)
    participant FastAPI
    participant Agent as LangGraph Agent
    participant DB as PostgreSQL
    participant LLM as LLM API

    User->>Browser: Type question + press Enter
    Browser->>Browser: submit(question) — add loading stub to thread

    Browser->>FastAPI: POST /api/query\n{"question": "...", "table_context": [...]}
    Note over FastAPI: CorrelationIDMiddleware stamps UUID\nAPI key validated (if configured)\nRate limit checked (10/min)

    FastAPI->>Agent: run_query(question, llm, table_context)

    Agent->>DB: get_schema_for_agent()
    Note over DB: Checks 300 s in-memory cache
    DB-->>Agent: {table: [(col, type, samples)]}
    Agent->>Agent: fetch_schema node\nstores schema_raw + compact schema_desc

    Agent->>LLM: TABLE_SELECTION prompt\n(compact table list + question)
    LLM-->>Agent: ["ride_bookings"]
    Agent->>Agent: select_tables node\nfilters schema_raw → full schema_desc

    Agent->>LLM: SQL_GENERATION prompt\n(scoped schema_desc + question)
    LLM-->>Agent: Raw SQL string
    Agent->>Agent: generate_sql node\nStrip markdown fences & semicolons

    Agent->>DB: execute_query(sql)
    Note over DB: Read-only transaction\nQuery timeout: 30 s
    DB-->>Agent: (columns, rows)
    Agent->>Agent: execute_sql node\ndb_error = None

    Agent->>LLM: SUMMARIZE prompt\n(question + ≤20 sample rows as JSON)
    LLM-->>Agent: "There were 1,523 rides in April."
    Agent->>Agent: summarize node

    Agent-->>FastAPI: {sql, columns, rows, summary}
    FastAPI-->>Browser: 200 QueryResponse JSON

    Browser->>Browser: Render QueryCard\n(ChartView or ResultTable + SQLBlock + summary)
    Browser->>User: Display result
```

## SQL Error + Retry Path

```mermaid
sequenceDiagram
    participant Agent as LangGraph Agent
    participant DB as PostgreSQL
    participant LLM as LLM API

    Agent->>DB: execute_query(bad_sql)
    DB-->>Agent: asyncpg error

    Agent->>Agent: execute_sql node\ndb_error = "column X does not exist"
    Note over Agent: route_after_execute:\nretry_count (0) < max_retries (1)\n→ "fix_sql"

    Agent->>LLM: SQL_FIX prompt\n(original SQL + error + schema)
    LLM-->>Agent: Corrected SQL
    Agent->>Agent: fix_sql node\nretry_count = 1

    Agent->>DB: execute_query(fixed_sql)
    DB-->>Agent: (columns, rows)
    Note over Agent: route_after_execute:\ndb_error == None → "summarize"

    Agent->>LLM: SUMMARIZE prompt
    LLM-->>Agent: summary
```

## Fatal Error Path

```mermaid
sequenceDiagram
    participant Agent as LangGraph Agent
    participant DB as PostgreSQL
    participant FastAPI

    Agent->>DB: execute_query(sql)
    DB-->>Agent: error

    Note over Agent: retry_count (1) >= max_retries (1)\nroute → "fatal_error"

    Agent->>Agent: fatal_error node\nRaise RuntimeError

    Agent-->>FastAPI: RuntimeError propagates
    FastAPI-->>Browser: HTTP 500\n{"detail": "Query failed: ..."}
    Browser->>Browser: Attach error message to QueryCard
```

## State Transitions

| Agent State Field | Set by node | Consumed by node |
|-------------------|-------------|-----------------|
| `schema_raw` | `fetch_schema` | `select_tables` |
| `schema_desc` | `fetch_schema` (compact), `select_tables` (full detail) | `select_tables`, `generate_sql`, `fix_sql` |
| `sql` | `generate_sql`, `fix_sql` | `execute_sql`, response |
| `retry_count` | `generate_sql` (→0), `fix_sql` (→+1) | `route_after_execute` |
| `columns`, `rows` | `execute_sql` | `summarize`, response |
| `db_error` | `execute_sql` | `route_after_execute` |
| `summary` | `summarize` | response |

## Error Handling Summary

| Error condition | HTTP status | Handled by |
|----------------|------------|-----------|
| Empty question | 422 | FastAPI Pydantic validation |
| Missing / wrong API key | 403 | `verify_api_key` dependency |
| Rate limit exceeded | 429 | SlowAPI middleware |
| DB unavailable (health) | 503 | `/health` endpoint |
| SQL error, retries exhausted | 500 | `fatal_error` node → RuntimeError |
| Schema fetch failure | 500 | Exception propagates to FastAPI |
