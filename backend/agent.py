import json
import re
import time
from typing import Any

import structlog

from db import execute_query, get_schema_for_agent
from llm import LLMClient

log = structlog.get_logger()


def _schema_text(schema: dict[str, list[tuple[str, str, list[str]]]]) -> str:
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
    """Remove Markdown code fences and trailing semicolons from LLM output."""
    return re.sub(
        r"^```[a-zA-Z]*\n?|```$", "", text.strip(), flags=re.MULTILINE
    ).strip().rstrip(";")


def _elapsed_ms(t0: float) -> int:
    return round((time.monotonic() - t0) * 1000)


async def run_query(
    question: str,
    llm: LLMClient,
    table_context: list[str] | None = None,
) -> dict[str, Any]:
    """
    Full agent pipeline:
      1. Introspect schema (optionally filter to table_context)
      2. Ask LLM to generate SQL
      3. Execute SQL on Postgres
      4. Ask LLM to summarise the results in plain English
    Returns {sql, columns, rows, summary}.
    """
    full_schema = await get_schema_for_agent()

    schema = (
        ({t: c for t, c in full_schema.items() if t in table_context} or full_schema)
        if table_context
        else full_schema
    )

    schema_desc = _schema_text(schema)

    # ── Step 1: Generate SQL ─────────────────────────────────────────────────
    sql_prompt = f"""You are a PostgreSQL expert. Given the database schema below, write a single SQL query that answers the user's question.

Schema:
{schema_desc}

Question: {question}

Rules:
- Output ONLY the SQL query, no explanation, no markdown fences.
- Use only tables and columns that exist in the schema above.
- Write valid PostgreSQL syntax.
- Do not use SELECT *; always name columns explicitly.
- Add a LIMIT 100 unless the question specifically asks for all rows.
- When using UNION or UNION ALL, wrap each member query in parentheses if it contains ORDER BY or LIMIT."""

    t0 = time.monotonic()
    raw_sql = await llm.complete(sql_prompt)
    sql = _strip_fences(raw_sql)
    log.info("sql_generated", sql=sql, latency_ms=_elapsed_ms(t0))

    # ── Step 2: Execute SQL (with one self-correction retry) ─────────────────
    tables = list(schema.keys())
    columns: list[str] = []
    rows: list[list] = []
    for attempt in range(2):
        try:
            if not re.search(r"\bFROM\b", sql, re.IGNORECASE):
                raise ValueError(
                    f"SQL query is missing a FROM clause. "
                    f"You must specify a table, e.g. FROM {tables[0] if tables else '<table>'}."
                )
            t_db = time.monotonic()
            columns, rows = await execute_query(sql)
            log.info("db_executed", rows_returned=len(rows), latency_ms=_elapsed_ms(t_db))
            break
        except Exception as exc:
            if attempt == 1:
                log.error("query_failed", error=str(exc), sql=sql)
                raise
            log.warning("sql_retry", error=str(exc), attempt=attempt, sql=sql)
            fix_prompt = f"""The following PostgreSQL query failed with this error:

Error: {exc}

Failing query:
{sql}

Database schema for reference:
{schema_desc}

Rewrite the query to fix the error. Output ONLY the corrected SQL, no explanation, no markdown fences."""
            raw_sql = await llm.complete(fix_prompt)
            sql = _strip_fences(raw_sql)

    # ── Step 3: Summarise results ────────────────────────────────────────────
    sample_rows = rows[:20]
    rows_json = json.dumps({"columns": columns, "rows": sample_rows}, default=str)

    summary_prompt = f"""A user asked: "{question}"

The SQL query returned {len(rows)} row(s). Here is a sample of the data:
{rows_json}

Write 1–2 sentences in plain English that directly answer the user's question using the actual numbers and values from the data. Be specific and concise."""

    t_summary = time.monotonic()
    summary = await llm.complete(summary_prompt)
    log.info("summary_generated", latency_ms=_elapsed_ms(t_summary))

    return {
        "sql": sql,
        "columns": columns,
        "rows": [[str(v) if v is not None else None for v in row] for row in rows],
        "summary": summary.strip(),
    }
