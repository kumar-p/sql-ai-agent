import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import Depends, FastAPI, HTTPException, Request, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
# noinspection PyProtectedMember
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware

from agent import run_query
from db import close_pool, get_pool, get_schema
from llm import get_client
from settings import settings
from telemetry import configure_telemetry

# Configure logging immediately so import-time errors are captured
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

log = structlog.get_logger()


# ── Correlation ID middleware ─────────────────────────────────────────────────


class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """Stamps every request with a UUID, propagates it to logs and OTel spans."""

    async def dispatch(self, request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(correlation_id=correlation_id)

        from opentelemetry import trace

        span = trace.get_current_span()
        if span.is_recording():
            span.set_attribute("correlation_id", correlation_id)

        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        return response


# ── API key auth ──────────────────────────────────────────────────────────────

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(key: str | None = Security(_api_key_header)) -> None:
    if settings.api_key and key != settings.api_key:
        raise HTTPException(status_code=403, detail="Invalid or missing API key")


# ── Rate limiting ─────────────────────────────────────────────────────────────

limiter = Limiter(key_func=get_remote_address)


# ── Lifespan ──────────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_telemetry(
        service_name=settings.otel_service_name,
        exporter_type=settings.otel_exporter,
        applicationinsights_connection_string=settings.applicationinsights_connection_string,
    )
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(_app)
    log.info(
        "startup",
        otel_exporter=settings.otel_exporter,
        service=settings.otel_service_name,
    )
    yield
    await close_pool()
    log.info("shutdown")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(title="SQL Data Agent", lifespan=lifespan)

app.state.limiter = limiter
# noinspection PyTypeChecker
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(CorrelationIDMiddleware)
# noinspection PyTypeChecker
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_llm = get_client()


# ── Request / Response models ─────────────────────────────────────────────────


class QueryRequest(BaseModel):
    question: str
    table_context: list[str] | None = None


class QueryResponse(BaseModel):
    sql: str
    columns: list[str]
    rows: list[list[str | None]]
    summary: str


# ── Routes ────────────────────────────────────────────────────────────────────


@app.get("/health")
async def health():
    """Liveness + readiness probe — load balancers poll this to detect unhealthy instances."""
    try:
        pool = await get_pool()
        await pool.fetchval("SELECT 1", timeout=5)
        return {"status": "ok"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}")


# noinspection PyUnusedLocal
@app.get("/api/schema", dependencies=[Depends(verify_api_key)])
@limiter.limit(settings.rate_limit_schema)
async def schema_endpoint(request: Request):
    """Return all tables and their columns from the connected Postgres database."""
    try:
        tables = await get_schema()
        return {"tables": tables}
    except Exception as exc:
        log.error("schema_failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


# noinspection PyUnusedLocal
@app.post(
    "/api/query", response_model=QueryResponse, dependencies=[Depends(verify_api_key)]
)
@limiter.limit(settings.rate_limit_query)
async def query_endpoint(request: Request, body: QueryRequest):
    """Translate a natural-language question to SQL, execute it, and return results."""
    if not body.question.strip():
        raise HTTPException(status_code=422, detail="question must not be empty")
    try:
        result = await run_query(body.question, _llm, body.table_context)
        return result
    except Exception as exc:
        log.error("query_failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


# ── Static frontend (production) ──────────────────────────────────────────────

_here = Path(__file__).parent
# Docker: dist is copied alongside main.py → /app/frontend/dist
# Local dev: dist is built at repo root → backend/../frontend/dist
_DIST = _here / "frontend" / "dist"
if not _DIST.exists():
    _DIST = _here.parent / "frontend" / "dist"

if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="static-assets")

    # noinspection PyUnusedLocal
    @app.get("/{full_path:path}", include_in_schema=False)
    async def _spa_fallback(full_path: str):
        return FileResponse(_DIST / "index.html")
