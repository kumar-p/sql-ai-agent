# Production Readiness Checklist

Items are ordered by priority. Check each off as it is completed.

---

## P0 — Security & Stability (must ship with these)

- [x] **Read-only database user**
  - `scripts/create_readonly_user.sql` — run once as superuser against prod DB
  - Then update `DATABASE_URL` in secrets to use the new role

- [x] **API key authentication**
  - `X-API-Key` header checked on `/api/schema` and `/api/query` via FastAPI `Security` dependency
  - Set `API_KEY` in `.env`; leave blank to disable (local dev only)

- [x] **Query timeout**
  - `db_query_timeout_seconds` (default 30s) applied to `pool.acquire()`, `conn.prepare()`, and `stmt.fetch()` in `db.py`

- [x] **Rate limiting**
  - `slowapi` — `/api/query` limited to `RATE_LIMIT_QUERY` (default 10/minute), `/api/schema` to `RATE_LIMIT_SCHEMA` (default 60/minute)

---

## P1 — Observability (needed to debug prod issues)

- [x] **Structured JSON logging**
  - `structlog` configured at startup in `main.py` — all output is JSON
  - `graph/nodes.py` logs `sql_generated`, `db_executed`, `sql_error`, `sql_fixed`, `summary_generated` with latency; `main.py` logs `query_failed` on unhandled exceptions

- [x] **Correlation ID middleware**
  - `CorrelationIDMiddleware` in `main.py` — generates UUID per request, binds to structlog context, returns as `X-Correlation-ID` header, and sets as OTel span attribute

- [x] **Distributed tracing & error tracking — OpenTelemetry**
  - `telemetry.py` — `configure_telemetry()` + `_build_exporter()` called at startup
  - FastAPI and asyncpg auto-instrumented
  - Switch backend by changing `OTEL_EXPORTER` env var:
    - `console` (default) — stdout, no extra packages
    - `azure` — Azure Application Insights (`uv sync --group azure`)

---

## P2 — Reliability & Deployment

- [x] **Health check endpoint**
  - `GET /health` in `main.py` — pings DB with `SELECT 1`, returns `{"status":"ok"}` or HTTP 503

- [x] **Containerise (Docker)**
  - `Dockerfile` — multi-stage uv build, `--timeout-graceful-shutdown 30`
  - `docker-compose.yml` — backend + postgres for local dev

- [x] **Secret store — pluggable abstraction**
  - `secret_store.py` — `SecretStore` Protocol + `EnvSecretStore`, `AzureKeyVaultSecretStore`
  - Switch backend by changing `SECRET_STORE` env var (`env` | `azure`)
  - Integrated into `settings.py` via `settings_customise_sources`
  - Azure uses managed identity — no credentials in code

- [x] **Graceful shutdown**
  - `close_pool()` in lifespan + `--timeout-graceful-shutdown 30` in Dockerfile CMD

---

## P3 — CI / Continuous Quality

- [ ] **CI pipeline**
  - `.github/workflows/ci.yml` — runs on push/PR to main (file not yet created)
  - Steps: `ruff check`, `ty check`, `pytest tests/test_agent_eval.py -v`
  - Add `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` to GitHub repo secrets

---

## Log fields reference

Every log line carries these fields automatically:

| Field | Source | Purpose |
|---|---|---|
| `correlation_id` | `CorrelationIDMiddleware` | Tie all log lines and OTel traces for one request together |
| `event` | `graph/nodes.py`, `main.py` | `sql_generated`, `db_executed`, `sql_error`, `sql_fixed`, `summary_generated`, `query_failed` |
| `sql` | Agent output | Debug bad SQL |
| `rows_returned` | DB result | Spot zero-result or oversized queries |
| `latency_ms` | Timed per step | Identify slow steps (LLM vs DB) |
| `error` | Exception | Full error message on failure |

## Optional dependency groups

```bash
uv sync --group azure   # Azure Key Vault + Application Insights
uv sync --group dev     # pytest, ruff, deepeval
```
