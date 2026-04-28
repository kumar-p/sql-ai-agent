# LangGraph: Role and Integration

## Why LangGraph

The SQL generation pipeline is not a single LLM call — it involves multiple steps (fetch schema, generate SQL, execute, optionally fix errors, summarize) where the next step depends on the outcome of the previous one. LangGraph models this as an explicit state machine:

- **State is typed and shared** — every node reads and writes a single `AgentState` dict, making data flow traceable
- **Conditional branching** — after SQL execution, the graph routes to `summarize`, `fix_sql`, or `fatal_error` depending on whether the query succeeded
- **Retry loop** — `fix_sql` loops back to `execute_sql`, bounded by `agent_max_retries`

Without LangGraph this would be ad-hoc `if/elif` control flow mixed with async I/O; the graph makes the structure explicit and independently testable per node.

---

## File Layout

```
backend/graph/
├── __init__.py     # exports: agent_graph, run_query
├── graph.py        # StateGraph definition and compilation
├── state.py        # AgentState TypedDict
├── nodes.py        # async node functions
├── routing.py      # conditional routing logic
├── runner.py       # public entry point: run_query()
└── prompts.py      # LLM prompt templates
```

---

## Agent State

Defined in `graph/state.py` as a `TypedDict`. Every node receives the full state and returns a partial dict with only the fields it changes — LangGraph merges these patches automatically.

```python
class AgentState(TypedDict):
    # ── Inputs ────────────────────────────────────────────────
    question: str               # user's natural-language question
    table_context: list[str] | None  # optional table name filter

    # ── fetch_schema ──────────────────────────────────────────
    schema_desc: str            # formatted schema text for the LLM

    # ── generate_sql / fix_sql ────────────────────────────────
    sql: str                    # current SQL string (generated or fixed)
    retry_count: int            # number of fix attempts so far

    # ── execute_sql ───────────────────────────────────────────
    columns: list[str]          # column names from query result
    rows: list[list[Any]]       # result rows
    db_error: str | None        # None = success; error string = failure

    # ── summarize ─────────────────────────────────────────────
    summary: str                # 1–2 sentence plain-English answer
```

---

## Graph Definition

`graph/graph.py` builds the `StateGraph` and compiles it into `agent_graph` (the compiled form supports async invocation and future features like streaming and checkpointing):

```python
def build_graph():
    g = StateGraph(AgentState)

    # Register nodes
    g.add_node("fetch_schema", fetch_schema)
    g.add_node("generate_sql", generate_sql)
    g.add_node("execute_sql", execute_sql)
    g.add_node("fix_sql",     fix_sql)
    g.add_node("summarize",   summarize)
    g.add_node("fatal_error", _fatal_error)

    # Static edges
    g.set_entry_point("fetch_schema")
    g.add_edge("fetch_schema",  "generate_sql")
    g.add_edge("generate_sql",  "execute_sql")
    g.add_edge("fix_sql",       "execute_sql")   # retry loop
    g.add_edge("summarize",     END)
    g.add_edge("fatal_error",   END)

    # Conditional edge after execute_sql
    g.add_conditional_edges(
        "execute_sql",
        route_after_execute,           # routing function
        {
            "summarize":    "summarize",
            "fix_sql":      "fix_sql",
            "fatal_error":  "fatal_error",
        },
    )
    return g

agent_graph = build_graph().compile()
```

---

## Graph Diagram

```mermaid
flowchart TD
    START([START]) --> fetch_schema

    fetch_schema["<b>fetch_schema</b>\nnodes.py:61\nLoad DB schema\n(cached 300 s)"]
    fetch_schema --> generate_sql

    generate_sql["<b>generate_sql</b>\nnodes.py:72\nLLM → SQL_GENERATION prompt\ntemp=0, strip fences"]
    generate_sql --> execute_sql

    execute_sql["<b>execute_sql</b>\nnodes.py:81\nValidate FROM clause\nRead-only asyncpg txn\ntimeout 30 s"]

    execute_sql -->|"db_error is None"| summarize
    execute_sql -->|"error ∧ retry_count < max"| fix_sql
    execute_sql -->|"error ∧ retry_count ≥ max"| fatal_error

    fix_sql["<b>fix_sql</b>\nnodes.py:99\nLLM → SQL_FIX prompt\nretry_count += 1"]
    fix_sql --> execute_sql

    summarize["<b>summarize</b>\nnodes.py:110\nLLM → SUMMARIZE prompt\nsample ≤ 20 rows"]
    summarize --> END([END])

    fatal_error["<b>fatal_error</b>\ngraph.py:14\nlog + raise RuntimeError\n→ HTTP 500"]
    fatal_error --> END
```

---

## Nodes

### `fetch_schema` — `nodes.py:61`

```python
async def fetch_schema(state, config) -> dict:
    full_schema = await get_schema_for_agent()   # db.py — cached 300 s
    tc = state.get("table_context")
    schema = filter_by_table_context(full_schema, tc) if tc else full_schema
    return {"schema_desc": _schema_text(schema)}
```

- Calls `db.get_schema_for_agent()` which queries `information_schema` and samples up to 8 distinct values per text column so the LLM has data examples
- Filters to `table_context` tables if provided (falls back to full schema if none of the named tables exist)
- `_schema_text()` formats the result as `table(col type -- values: [...], ...)` strings

### `generate_sql` — `nodes.py:72`

```python
async def generate_sql(state, config) -> dict:
    prompt = SQL_GENERATION.format(
        schema_desc=state["schema_desc"],
        question=state["question"],
    )
    sql, elapsed = await _timed_llm_complete(config, prompt, strip_fences=True)
    log.info("sql_generated", sql=sql, latency_ms=elapsed)
    return {"sql": sql, "retry_count": 0}
```

- Uses the `SQL_GENERATION` prompt (see [Prompts](#prompts) below)
- `_strip_fences()` removes markdown code fences and trailing semicolons from LLM output
- Resets `retry_count` to `0`
- Logs `sql_generated` with the query and LLM latency

### `execute_sql` — `nodes.py:81`

```python
async def execute_sql(state, config) -> dict:
    sql = state["sql"]
    try:
        if not re.search(r"\bFROM\b", sql, re.IGNORECASE):
            raise ValueError("SQL query is missing a FROM clause.")
        columns, rows = await execute_query(sql)   # db.py — read-only txn
        log.info("db_executed", rows_returned=len(rows), latency_ms=elapsed)
        return {"columns": columns, "rows": rows, "db_error": None}
    except Exception as exc:
        log.warning("sql_error", error=str(exc), sql=sql)
        return {"db_error": str(exc)}
```

- Guards against LLM hallucinating non-SELECT statements via FROM-clause check
- Delegates to `db.execute_query()` which runs in a **read-only asyncpg transaction** with a 30 s timeout
- On success: sets `db_error=None` (the signal used by routing)
- On failure: captures the error string into `db_error` and returns — does **not** raise, so the graph can route to `fix_sql`

### `fix_sql` — `nodes.py:99`

```python
async def fix_sql(state, config) -> dict:
    prompt = SQL_FIX.format(
        error=state["db_error"],
        sql=state["sql"],
        schema_desc=state["schema_desc"],
    )
    sql, elapsed = await _timed_llm_complete(config, prompt, strip_fences=True)
    log.info("sql_fixed", sql=sql, latency_ms=elapsed)
    return {"sql": sql, "retry_count": state["retry_count"] + 1}
```

- Feeds the exact error message and the failing SQL back to the LLM with the `SQL_FIX` prompt
- Increments `retry_count`; after this node the graph loops back to `execute_sql`

### `summarize` — `nodes.py:110`

```python
async def summarize(state, config) -> dict:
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
```

- Caps the LLM context at 20 sample rows regardless of result set size
- Returns `row_count` (total rows) alongside the sample so the LLM can mention the true count

### `_fatal_error` — `graph.py:14`

```python
async def _fatal_error(state, config) -> NoReturn:
    log.error("query_failed", error=state["db_error"], sql=state["sql"])
    raise RuntimeError(
        f"SQL execution failed after retries: {state['db_error']}\nSQL: {state['sql']}"
    )
```

- Terminal node reached when `retry_count >= agent_max_retries`
- Logs `query_failed` with the final error and SQL for debugging
- Raises `RuntimeError` which propagates through `run_query()` and is caught by FastAPI as an HTTP 500

---

## Routing

`graph/routing.py` — the function passed to `add_conditional_edges`:

```python
def route_after_execute(state: AgentState) -> str:
    if state.get("db_error") is None:
        return "summarize"
    if state.get("retry_count", 0) < settings.agent_max_retries:
        return "fix_sql"
    return "fatal_error"
```

`agent_max_retries` defaults to `1` (configured in `settings.py`). With the default, the retry loop is:

```
execute_sql (fail, retry_count=0) → fix_sql → execute_sql (fail, retry_count=1) → fatal_error
```

---

## Prompts

All three prompts are defined in `graph/prompts.py` as plain f-string templates.

### `SQL_GENERATION`

Used by `generate_sql`. Key constraints embedded in the prompt:

| Rule | Purpose |
|------|---------|
| Output only SQL, no markdown | Avoids needing complex parsing |
| Use only schema columns | Prevents hallucinated table/column names |
| No `SELECT *` | Forces explicit column naming |
| `LIMIT 100` default | Prevents runaway result sets |
| Wrap `UNION` members with `ORDER BY` / `LIMIT` in parentheses | Avoids PostgreSQL syntax errors |

### `SQL_FIX`

Used by `fix_sql`. Supplies:
- The exact error message from PostgreSQL
- The failing SQL
- The full schema (so the LLM can cross-reference correct column names)

### `SUMMARIZE`

Used by `summarize`. Supplies:
- The original user question
- Total row count (may exceed the 20-row sample)
- Up to 20 rows as JSON

Instructs the LLM to be **specific** — use actual numbers from the data — and limited to 1–2 sentences.

---

## Public Entry Point

`graph/runner.py` is the only interface the rest of the application uses:

```python
async def run_query(
    question: str,
    llm: LLMClient,
    table_context: list[str] | None = None,
) -> dict[str, Any]:
    config: RunnableConfig = {"configurable": {"llm": llm}}
    state = await agent_graph.ainvoke(
        {"question": question, "table_context": table_context},
        config=config,
    )
    return {
        "sql":     state["sql"],
        "columns": state["columns"],
        "rows":    [[str(v) if v is not None else None for v in row]
                    for row in state["rows"]],
        "summary": state["summary"],
    }
```

- `LLMClient` is injected via `RunnableConfig["configurable"]` — nodes retrieve it with `config["configurable"]["llm"]` — so the graph itself has no import-time dependency on the LLM client singleton
- `ainvoke` runs the full graph asynchronously and returns the final `AgentState`
- Rows are normalised: all values stringified, `None` preserved (FastAPI serialises these as JSON `null`)

`main.py` calls this as:

```python
result = await run_query(body.question, _llm, body.table_context)
```

where `_llm` is the `LLMClient` singleton created at app startup.

---

## LLM Client Integration

The LangGraph nodes do not import `LLMClient` directly. Instead:

1. `main.py` creates `_llm = get_client()` once at startup
2. `run_query()` wraps it in `RunnableConfig`: `{"configurable": {"llm": _llm}}`
3. Each node calls `_get_llm(config)` to retrieve it

This decouples the graph from the LLM client lifecycle and makes nodes trivially testable by injecting a mock client via config.

---

## Extending the Graph

**Add a new node:**

```python
# 1. Define the async function in nodes.py
async def validate_result(state: AgentState, config: RunnableConfig) -> dict:
    ...
    return {"some_field": value}

# 2. Register and wire it in graph.py
g.add_node("validate_result", validate_result)
g.add_edge("summarize", "validate_result")
g.add_edge("validate_result", END)
```

**Change the retry limit:** set `AGENT_MAX_RETRIES` in your environment (or Key Vault secret `agent-max-retries` when using the Azure secret store).

**Add streaming:** swap `agent_graph.ainvoke(...)` in `runner.py` for `agent_graph.astream(...)` and yield state deltas — the compiled graph supports this without any changes to nodes or routing.
