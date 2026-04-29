# Testing Guide

The backend has two test suites with different purposes and requirements.

| Suite | File | Needs DB | Needs LLM | Purpose |
|-------|------|----------|-----------|---------|
| Unit tests | `tests/test_graph_nodes.py` | No | No | Verify node logic in isolation with mocks |
| LLM eval tests | `tests/test_agent_eval.py` | Yes | Yes | Measure output quality with DeepEval metrics |

---

## Setup

Install the dev dependency group (includes `pytest`, `deepeval`, `ruff`):

```bash
cd backend
uv sync --group dev
```

For eval tests, PostgreSQL must be running with the seed data loaded:

```bash
docker compose up postgres -d
```

---

## Unit Tests (`test_graph_nodes.py`)

Tests each LangGraph node in isolation. The LLM is replaced with `AsyncMock` and the database is patched with `unittest.mock.patch` — no external services needed.

### What is tested

| Test | Node | Assertion |
|------|------|-----------|
| `test_generate_sql_strips_markdown_fences` | `generate_sql` | LLM output wrapped in ` ```sql ``` ` is stripped correctly |
| `test_generate_sql_strips_trailing_semicolon` | `generate_sql` | Trailing `;` removed from SQL |
| `test_generate_sql_plain_response` | `generate_sql` | Plain SQL returned unchanged |
| `test_execute_sql_success` | `execute_sql` | `columns`, `rows` populated; `db_error=None` |
| `test_execute_sql_missing_from_clause` | `execute_sql` | Missing FROM clause sets `db_error` without raising |
| `test_execute_sql_db_exception_captured` | `execute_sql` | DB exception captured into `db_error` |
| `test_fix_sql_increments_retry_count` | `fix_sql` | `retry_count` incremented; corrected SQL returned |
| `test_summarize_returns_stripped_text` | `summarize` | Whitespace stripped from LLM summary output |
| `test_summarize_samples_at_most_20_rows` | `summarize` | Only first 20 rows included in SUMMARIZE prompt |
| `test_route_success` | `route_after_execute` | `db_error=None` → `"summarize"` |
| `test_route_to_fix_on_first_error` | `route_after_execute` | Error + `retry_count=0` → `"fix_sql"` |
| `test_route_to_fatal_after_max_retries` | `route_after_execute` | Error + `retry_count=max_retries` → `"fatal_error"` |

### Run

```bash
cd backend
uv run pytest tests/test_graph_nodes.py -v
```

### How node isolation works

Each test builds a minimal `AgentState` via the `_state()` helper and injects a mock LLM via `RunnableConfig`:

```python
def _state(**overrides) -> AgentState:
    base = {
        "question": "How many rides?",
        "table_context": None,
        "schema_desc": "ride_bookings(\n  booking_id text\n)",
        "sql": "", "retry_count": 0,
        "columns": [], "rows": [], "db_error": None, "summary": "",
    }
    base.update(overrides)
    return cast(AgentState, base)

def _config(llm) -> RunnableConfig:
    return cast(RunnableConfig, {"configurable": {"llm": llm}})
```

The `conftest.py` autouse fixture resets the asyncpg connection pool before and after each test, preventing pool state from leaking between tests even when the event loop is re-created.

---

## LLM Eval Tests (`test_agent_eval.py`)

Runs the full agent pipeline against a live database and measures output quality using [DeepEval](https://docs.confident-ai.com/) metrics. The agent's own LLM is used as the judge — no separate OpenAI key is required.

### Architecture

```mermaid
sequenceDiagram
    participant Pytest
    participant Agent as LangGraph Agent
    participant DB as PostgreSQL
    participant LLM as Agent LLM
    participant Judge as LocalLLMJudge (eval LLM)

    Pytest->>Agent: run_query(question, llm_client)
    Agent->>DB: fetch schema + execute SQL
    Agent->>LLM: SQL_GENERATION, SUMMARIZE prompts
    LLM-->>Agent: sql, summary
    Agent-->>Pytest: {sql, columns, rows, summary}

    Pytest->>Judge: metric.a_measure(test_case)
    Judge->>LLM: evaluation prompt (AnswerRelevancy / Faithfulness / GEval)
    LLM-->>Judge: score + reason
    Judge-->>Pytest: metric.score, metric.reason
    Pytest->>Pytest: assert score >= threshold (0.7)
```

### `LocalLLMJudge`

DeepEval normally calls the OpenAI API for its judge model. `LocalLLMJudge` subclasses `DeepEvalBaseLLM` and routes all judge calls through the project's own `LLMClient`:

```python
class LocalLLMJudge(DeepEvalBaseLLM):
    def __init__(self, client):
        self._client = client

    async def a_generate(self, prompt: str) -> str:
        return await self._client.complete(prompt)

    def get_model_name(self) -> str:
        return "local-llm-judge"
```

The judge client comes from `get_eval_client()` (`llm.py`). If `EVAL_LLM_API_KEY` / `EVAL_LLM_MODEL` / `EVAL_LLM_BASE_URL` are not set, it falls back to the agent's own LLM settings — so a single model can act as both generator and judge.

### Test queries

Four questions exercise the `ncr_ride_bookings` seed table across aggregation, proportion, grouping, and categorical reasoning:

```python
QUERIES = [
    "What are the counts of bookings by Vehicle Type?",
    "What proportion of bookings were cancelled by the customer vs. the driver vs. 'No Driver Found'?",
    "How many bookings fall under each Booking Status?",
    "What are the most common Driver Cancellation Reason and Incomplete Rides Reason?",
]
```

Each query is run as a separate parametrized test case for all three metrics, giving **12 test cases** in total.

### Metrics

| Test | Metric | Threshold | What it checks |
|------|--------|-----------|----------------|
| `test_answer_relevancy` | `AnswerRelevancyMetric` | 0.7 | The summary directly addresses the user's question |
| `test_faithfulness` | `FaithfulnessMetric` | 0.7 | Every claim in the summary is supported by the query result rows — no hallucination |
| `test_sql_correctness` | `GEval` (custom criteria) | 0.7 | SQL references only real columns from `ncr_ride_bookings`, includes a valid FROM clause, and logically answers the question |

All metrics use `verbose_mode=True` — on failure the assert message includes the numeric score and the judge's natural-language `reason`.

### Run

```bash
cd backend
uv run pytest tests/test_agent_eval.py -v
```

Sample output on pass:

```
tests/test_agent_eval.py::test_answer_relevancy[What are the counts of bookings by Vehicle Type?] PASSED
tests/test_agent_eval.py::test_faithfulness[What are the counts of bookings by Vehicle Type?]    PASSED
tests/test_agent_eval.py::test_sql_correctness[What are the counts of bookings by Vehicle Type?] PASSED
...
12 passed in 45.3s
```

Sample output on failure:

```
AssertionError: Faithfulness 0.45 < 0.7:
  The summary claims "rides were cancelled 60% of the time" but the
  query results show a cancellation rate of 43%.
```

### Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `EVAL_LLM_API_KEY` | (agent key) | API key for the judge model |
| `EVAL_LLM_MODEL` | (agent model) | Model used as judge, e.g. `gpt-4o` |
| `EVAL_LLM_BASE_URL` | (agent URL) | Override for a separate judge endpoint |

Using a **stronger model as judge** than as generator (e.g. agent on a local 7B, judge on GPT-4o) gives more reliable scores and is the recommended production setup.

### Run both suites together

```bash
cd backend
uv run pytest tests/ -v
```

### Adding eval test cases

1. Add a new question string to the `QUERIES` list in `test_agent_eval.py`
2. All three metric tests (`test_answer_relevancy`, `test_faithfulness`, `test_sql_correctness`) automatically pick it up via `@pytest.mark.parametrize`
3. To test against a different table, pass `table_context` to `run_query`:

```python
result = await run_query(question, llm_client, table_context=["your_table"])
```
