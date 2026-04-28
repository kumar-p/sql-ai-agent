from typing import Any

from langchain_core.runnables import RunnableConfig

from graph.graph import agent_graph
from llm import LLMClient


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
        "sql": state["sql"],
        "columns": state["columns"],
        "rows": [
            [str(v) if v is not None else None for v in row] for row in state["rows"]
        ],
        "summary": state["summary"],
    }
