from typing import Any, TypedDict


class AgentState(TypedDict):
    # ── Inputs ────────────────────────────────────────────────────────────────
    question: str
    table_context: list[str] | None

    # ── Populated by fetch_schema ─────────────────────────────────────────────
    schema_raw: dict   # {table: [(col, dtype, samples)]} — full detail for select_tables
    schema_desc: str

    # ── Populated by generate_sql / fix_sql ───────────────────────────────────
    sql: str
    retry_count: int

    # ── Populated by execute_sql ──────────────────────────────────────────────
    columns: list[str]
    rows: list[list[Any]]
    db_error: str | None  # None = success; non-None = failure message

    # ── Populated by summarize ────────────────────────────────────────────────
    summary: str
