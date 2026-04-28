import asyncpg
import time
from typing import Any

from settings import settings

_pool: asyncpg.Pool | None = None
_schema_cache: tuple[float, dict] | None = None
_SCHEMA_TTL = 300  # seconds; schema rarely changes in production


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=str(settings.database_url),
            min_size=1,
            max_size=10,
        )
    return _pool


async def close_pool() -> None:
    global _pool, _schema_cache
    if _pool is not None:
        await _pool.close()
        _pool = None
    _schema_cache = None


async def _fetch_column_rows():
    """Fetch all public-schema columns ordered by table and position."""
    pool = await get_pool()
    return await pool.fetch(
        """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name NOT LIKE 'pg_%'
        ORDER BY table_name, ordinal_position
        """
    )


async def get_schema() -> dict[str, list[str]]:
    """Return {table_name: [col1, col2, ...]} for all user tables in the public schema."""
    schema: dict[str, list[str]] = {}
    for row in await _fetch_column_rows():
        schema.setdefault(row["table_name"], []).append(row["column_name"])
    return schema


async def get_schema_for_agent() -> dict[str, list[tuple[str, str, list[str]]]]:
    """Return {table: [(col_name, data_type, sample_values), ...]} for SQL generation.

    Result is cached for _SCHEMA_TTL seconds to avoid repeated DB round-trips
    on every query.
    """
    global _schema_cache
    if _schema_cache is not None:
        cached_at, cached_schema = _schema_cache
        if time.monotonic() - cached_at < _SCHEMA_TTL:
            return cached_schema

    col_rows = await _fetch_column_rows()

    # Each skeleton row is a mutable list [col_name, data_type, samples]
    # mutated during sampling, then converted to tuples on return.
    _Row = list  # [str, str, list[str]]
    skeleton: dict[str, list[_Row]] = {}
    for row in col_rows:
        skeleton.setdefault(row["table_name"], []).append(
            [row["column_name"], row["data_type"], []]
        )

    text_types = {"character varying", "text", "char", "character"}

    for table, cols in skeleton.items():
        text_cols = [c[0] for c in cols if c[1] in text_types]
        if not text_cols:
            continue

        # Sample up to 500 rows per table to derive distinct values in Python
        sample_rows = await (await get_pool()).fetch(
            f'SELECT * FROM "{table}" LIMIT 500'
        )
        col_seen: dict[str, set[str]] = {c: set() for c in text_cols}
        for r in sample_rows:
            for col_name in text_cols:
                val = r.get(col_name)
                if (
                    val is not None and len(col_seen[col_name]) < 8
                ):  # cap at 8 distinct values
                    col_seen[col_name].add(str(val))

        for col_entry in cols:
            name = col_entry[0]
            if name in col_seen:
                col_entry[2] = sorted(col_seen[name])

    result = {
        table: [(c[0], c[1], c[2]) for c in cols] for table, cols in skeleton.items()
    }
    _schema_cache = (time.monotonic(), result)
    return result


async def execute_query(sql: str) -> tuple[list[str], list[list[Any]]]:
    """Execute a SQL query in a read-only transaction and return (columns, rows)."""
    pool = await get_pool()
    timeout = settings.db_query_timeout_seconds
    async with pool.acquire(timeout=timeout) as conn:
        async with conn.transaction(readonly=True):
            stmt = await conn.prepare(sql, timeout=timeout)
            records = await stmt.fetch(timeout=timeout)
            columns = [a.name for a in stmt.get_attributes()]
            rows = [list(r.values()) for r in records]
    return columns, rows
