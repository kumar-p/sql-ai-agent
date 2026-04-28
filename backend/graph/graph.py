from typing import NoReturn

import structlog
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph

from graph.nodes import execute_sql, fetch_schema, fix_sql, generate_sql, select_tables, summarize
from graph.routing import route_after_execute
from graph.state import AgentState

log = structlog.get_logger()


async def _fatal_error(state: AgentState, config: RunnableConfig) -> NoReturn:
    log.error("query_failed", error=state["db_error"], sql=state["sql"])
    raise RuntimeError(
        f"SQL execution failed after retries: {state['db_error']}\nSQL: {state['sql']}"
    )


def build_graph():  # ty cannot resolve LangGraph's StateLike generic bound
    g = StateGraph(AgentState)  # ty: ignore[invalid-argument-type]

    g.add_node("fetch_schema", fetch_schema)
    g.add_node("select_tables", select_tables)
    g.add_node("generate_sql", generate_sql)
    g.add_node("execute_sql", execute_sql)
    g.add_node("fix_sql", fix_sql)
    g.add_node("summarize", summarize)
    g.add_node("fatal_error", _fatal_error)

    g.set_entry_point("fetch_schema")
    g.add_edge("fetch_schema", "select_tables")
    g.add_edge("select_tables", "generate_sql")
    g.add_edge("generate_sql", "execute_sql")
    g.add_conditional_edges(
        "execute_sql",
        route_after_execute,
        {
            "summarize": "summarize",
            "fix_sql": "fix_sql",
            "fatal_error": "fatal_error",
        },
    )
    g.add_edge("fix_sql", "execute_sql")
    g.add_edge("summarize", END)
    g.add_edge("fatal_error", END)

    return g


agent_graph = build_graph().compile()
