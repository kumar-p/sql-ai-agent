import json
import re
import time
from typing import Any

import structlog
from langchain_core.runnables import RunnableConfig

from db import execute_query, get_schema_for_agent
from graph.prompts import SQL_FIX, SQL_GENERATION, SUMMARIZE, TABLE_SELECTION
from graph.state import AgentState
from llm import LLMClient

log = structlog.get_logger()

_FENCE_RE = re.compile(r"^```[a-zA-Z]*\n?|```$", re.MULTILINE)


# ── Helpers ───────────────────────────────────────────────────────────────────


def _get_llm(config: RunnableConfig) -> LLMClient:
    return config["configurable"]["llm"]


def _schema_text(schema: dict) -> str:
    lines = []
    for table, cols in schema.items():
        col_defs = []
        for name, dtype, samples in cols:
            defn = f"{name} {dtype}"
            if samples:
                defn += f" -- values: {samples}"
            col_defs.append(defn)
        lines.append(f"{table}(\n  " + ",\n  ".join(col_defs) + "\n)")
    return "\n".join(lines)


def _strip_fences(text: str) -> str:
    return _FENCE_RE.sub("", text.strip()).strip().rstrip(";")


async def _timed_llm_complete(
    config: RunnableConfig,
    prompt: str,
    *,
    strip_fences: bool = False,
) -> tuple[str, int]:
    """Call the LLM and return (result_text, elapsed_ms)."""
    llm = _get_llm(config)
    t0 = time.monotonic()
    raw = await llm.complete(prompt)
    text = _strip_fences(raw) if strip_fences else raw.strip()
    elapsed = round((time.monotonic() - t0) * 1000)
    return text, elapsed


# ── Nodes ─────────────────────────────────────────────────────────────────────


async def fetch_schema(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    full_schema = await get_schema_for_agent()
    tc = state.get("table_context")
    schema = (
        ({t: c for t, c in full_schema.items() if t in tc} or full_schema)
        if tc
        else full_schema
    )
    # Compact listing — table(col, col, ...) — fed to TABLE_SELECTION prompt
    minimal_lines = [
        f"{table}({', '.join(c[0] for c in cols)})"
        for table, cols in schema.items()
    ]
    return {
        "schema_raw": schema,
        "schema_desc": "\n".join(minimal_lines),
    }


async def select_tables(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    prompt = TABLE_SELECTION.format(
        table_list=state["schema_desc"],
        question=state["question"],
    )
    raw, elapsed = await _timed_llm_complete(config, prompt)
    try:
        selected = json.loads(raw)
        if not isinstance(selected, list):
            raise ValueError("expected a JSON array")
    except (json.JSONDecodeError, ValueError):
        selected = list(state["schema_raw"].keys())

    filtered = {t: c for t, c in state["schema_raw"].items() if t in selected}
    if not filtered:
        filtered = state["schema_raw"]

    log.info("tables_selected", selected=selected, latency_ms=elapsed)
    return {"schema_desc": _schema_text(filtered)}


async def generate_sql(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    prompt = SQL_GENERATION.format(
        schema_desc=state["schema_desc"], question=state["question"]
    )
    sql, elapsed = await _timed_llm_complete(config, prompt, strip_fences=True)
    log.info("sql_generated", sql=sql, latency_ms=elapsed)
    return {"sql": sql, "retry_count": 0}


async def execute_sql(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    sql = state["sql"]
    try:
        if not re.search(r"\bFROM\b", sql, re.IGNORECASE):
            raise ValueError(
                "SQL query is missing a FROM clause. "
                "You must specify a table name after FROM."
            )
        t0 = time.monotonic()
        columns, rows = await execute_query(sql)
        elapsed = round((time.monotonic() - t0) * 1000)
        log.info("db_executed", rows_returned=len(rows), latency_ms=elapsed)
        return {"columns": columns, "rows": rows, "db_error": None}
    except Exception as exc:
        log.warning("sql_error", error=str(exc), sql=sql)
        return {"db_error": str(exc)}


async def fix_sql(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    prompt = SQL_FIX.format(
        error=state["db_error"],
        sql=state["sql"],
        schema_desc=state["schema_desc"],
    )
    sql, elapsed = await _timed_llm_complete(config, prompt, strip_fences=True)
    log.info("sql_fixed", sql=sql, latency_ms=elapsed)
    return {"sql": sql, "retry_count": state["retry_count"] + 1}


async def summarize(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    sample = state["rows"][:20]
    rows_json = json.dumps({"columns": state["columns"], "rows": sample}, default=str)
    prompt = SUMMARIZE.format(
        question=state["question"],
        row_count=len(state["rows"]),
        rows_json=rows_json,
    )
    text, elapsed = await _timed_llm_complete(config, prompt)
    log.info("summary_generated", latency_ms=elapsed)
    return {"summary": text}
