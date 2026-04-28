"""
Unit tests for individual LangGraph nodes.

Each test passes a mock LLMClient via RunnableConfig so nodes run in
isolation without a database or live LLM.
"""

import pytest
from typing import Any, cast
from unittest.mock import AsyncMock, patch

from langchain_core.runnables import RunnableConfig

from graph.nodes import execute_sql, fix_sql, generate_sql, summarize
from graph.routing import route_after_execute
from graph.state import AgentState
from settings import settings


# ── Helpers ───────────────────────────────────────────────────────────────────


def _state(**overrides: Any) -> AgentState:
    base: dict[str, Any] = {
        "question": "How many rides?",
        "table_context": None,
        "schema_desc": "ride_bookings(\n  booking_id text\n)",
        "sql": "",
        "retry_count": 0,
        "columns": [],
        "rows": [],
        "db_error": None,
        "summary": "",
    }
    base.update(overrides)
    return cast(AgentState, base)


def _config(llm: Any) -> RunnableConfig:
    return cast(RunnableConfig, {"configurable": {"llm": llm}})


# ── generate_sql ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_generate_sql_strips_markdown_fences():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = (
        "```sql\nSELECT COUNT(*) AS cnt FROM ride_bookings\n```"
    )
    result = await generate_sql(_state(), _config(mock_llm))
    assert result["sql"] == "SELECT COUNT(*) AS cnt FROM ride_bookings"
    assert result["retry_count"] == 0


@pytest.mark.asyncio
async def test_generate_sql_strips_trailing_semicolon():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = "SELECT 1 AS n;"
    result = await generate_sql(_state(), _config(mock_llm))
    assert result["sql"] == "SELECT 1 AS n"


@pytest.mark.asyncio
async def test_generate_sql_plain_response():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = "SELECT booking_id FROM ride_bookings LIMIT 10"
    result = await generate_sql(_state(), _config(mock_llm))
    assert result["sql"] == "SELECT booking_id FROM ride_bookings LIMIT 10"


# ── execute_sql ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_execute_sql_success():
    mock_llm = AsyncMock()
    with patch("graph.nodes.execute_query", return_value=(["cnt"], [[42]])):
        result = await execute_sql(
            _state(sql="SELECT COUNT(*) AS cnt FROM ride_bookings"),
            _config(mock_llm),
        )
    assert result["columns"] == ["cnt"]
    assert result["rows"] == [[42]]
    assert result["db_error"] is None


@pytest.mark.asyncio
async def test_execute_sql_missing_from_clause():
    mock_llm = AsyncMock()
    result = await execute_sql(_state(sql="SELECT 1"), _config(mock_llm))
    assert result["db_error"] is not None
    assert "FROM" in result["db_error"]


@pytest.mark.asyncio
async def test_execute_sql_db_exception_captured():
    mock_llm = AsyncMock()
    with patch("graph.nodes.execute_query", side_effect=Exception("column not found")):
        result = await execute_sql(
            _state(sql="SELECT bad_col FROM ride_bookings"),
            _config(mock_llm),
        )
    assert result["db_error"] == "column not found"


# ── fix_sql ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_fix_sql_increments_retry_count():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = "SELECT booking_id FROM ride_bookings LIMIT 10"
    result = await fix_sql(
        _state(
            sql="SELECT bad FROM ride_bookings",
            db_error="column not found",
            retry_count=0,
        ),
        _config(mock_llm),
    )
    assert result["retry_count"] == 1
    assert result["sql"] == "SELECT booking_id FROM ride_bookings LIMIT 10"


# ── summarize ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_summarize_returns_stripped_text():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = "  There were 42 rides.  "
    result = await summarize(
        _state(columns=["cnt"], rows=[[42]]),
        _config(mock_llm),
    )
    assert result["summary"] == "There were 42 rides."


@pytest.mark.asyncio
async def test_summarize_samples_at_most_20_rows():
    mock_llm = AsyncMock()
    mock_llm.complete.return_value = "summary"
    await summarize(
        _state(columns=["id"], rows=[[i] for i in range(100)]),
        _config(mock_llm),
    )
    call_prompt: str = mock_llm.complete.call_args[0][0]
    # Only the first 20 rows appear in the prompt
    assert '"19"' in call_prompt or "19" in call_prompt
    assert "20" not in call_prompt.split("rows_json")[0]  # 21st row not included


# ── route_after_execute ───────────────────────────────────────────────────────


def test_route_success():
    assert route_after_execute(_state(db_error=None)) == "summarize"


def test_route_to_fix_on_first_error():
    assert (
        route_after_execute(_state(db_error="syntax error", retry_count=0)) == "fix_sql"
    )


def test_route_to_fatal_after_max_retries():
    assert (
        route_after_execute(
            _state(db_error="still broken", retry_count=settings.agent_max_retries)
        )
        == "fatal_error"
    )
