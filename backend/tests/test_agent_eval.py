"""
DeepEval evaluation suite for the SQL Data Agent.

Uses the project's own LLM server as the judge — no separate OpenAI key needed.

Run with:
    uv run pytest tests/test_agent_eval.py -v
"""

import pytest
from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric, GEval
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, LLMTestCaseParams

from agent import run_query
from db import get_schema
from llm import get_client, get_eval_client


# ── Custom judge model (wraps the project's LLM client) ──────────────────────


class LocalLLMJudge(DeepEvalBaseLLM):
    """Routes DeepEval judge calls through the configured local LLM server."""

    def __init__(self, client):
        self._client = client

    def load_model(self):
        return self._client

    def generate(self, prompt: str) -> str:
        raise NotImplementedError("Use a_generate — sync path not supported")

    async def a_generate(self, prompt: str) -> str:
        return await self._client.complete(prompt)

    def get_model_name(self) -> str:
        return "local-llm-judge"


# ── Test cases ────────────────────────────────────────────────────────────────

QUERIES = [
    "What are the counts of bookings by Vehicle Type?",
    "What proportion of bookings were cancelled by the customer vs. the driver vs. 'No Driver Found'?",
    "How many bookings fall under each Booking Status?",
    "What are the most common Driver Cancellation Reason and Incomplete Rides Reason?",
]


# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def llm_client():
    return get_client()


@pytest.fixture
def judge():
    return LocalLLMJudge(get_eval_client())


# ── Helpers ───────────────────────────────────────────────────────────────────


def _summary_test_case(question: str, result: dict) -> LLMTestCase:
    context = [f"Columns: {result['columns']}"]
    for row in result["rows"][:10]:
        context.append(str(dict(zip(result["columns"], row))))
    return LLMTestCase(
        input=question,
        actual_output=result["summary"],
        retrieval_context=context,
    )


def _sql_test_case(question: str, sql: str, schema_context: list[str]) -> LLMTestCase:
    return LLMTestCase(input=question, actual_output=sql, context=schema_context)


# ── Tests ─────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("question", QUERIES, ids=lambda q: q[:60])
async def test_answer_relevancy(question, llm_client, judge):
    """Summary must answer the user's question."""
    result = await run_query(question, llm_client)
    metric = AnswerRelevancyMetric(model=judge, threshold=0.7, verbose_mode=True)
    test_case = _summary_test_case(question, result)
    await metric.a_measure(test_case)
    assert metric.score is not None, "metric.score was not populated by a_measure()"
    assert metric.score >= metric.threshold, (
        f"Answer relevancy {metric.score:.2f} < {metric.threshold}: {metric.reason}"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("question", QUERIES, ids=lambda q: q[:60])
async def test_faithfulness(question, llm_client, judge):
    """Summary must not hallucinate — every claim must be traceable to query results."""
    result = await run_query(question, llm_client)
    metric = FaithfulnessMetric(model=judge, threshold=0.7, verbose_mode=True)
    test_case = _summary_test_case(question, result)
    await metric.a_measure(test_case)
    assert metric.score is not None, "metric.score was not populated by a_measure()"
    assert metric.score >= metric.threshold, (
        f"Faithfulness {metric.score:.2f} < {metric.threshold}: {metric.reason}"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("question", QUERIES, ids=lambda q: q[:60])
async def test_sql_correctness(question, llm_client, judge):
    """SQL must reference only real tables/columns and logically answer the question."""
    result = await run_query(question, llm_client)

    # Build schema context from the live DB so the judge knows valid table/column names
    tables = await get_schema()
    schema_context = [f"{t}: {', '.join(cols)}" for t, cols in tables.items()]

    metric = GEval(
        name="SQL Correctness",
        criteria=(
            "The SQL query must: "
            "(1) reference only tables and columns that exist in the database schema provided in the context, "
            "(2) include a FROM clause with a valid table name from the schema, "
            "(3) logically answer the user's question using valid PostgreSQL syntax."
        ),
        evaluation_params=[
            LLMTestCaseParams.INPUT,
            LLMTestCaseParams.ACTUAL_OUTPUT,
            LLMTestCaseParams.CONTEXT,
        ],
        model=judge,
        threshold=0.7,
        verbose_mode=True,
    )
    test_case = _sql_test_case(question, result["sql"], schema_context)
    await metric.a_measure(test_case)
    assert metric.score is not None, "metric.score was not populated by a_measure()"
    assert metric.score >= metric.threshold, (
        f"SQL correctness {metric.score:.2f} < {metric.threshold}: {metric.reason}"
    )
