from graph.state import AgentState
from settings import settings


def route_after_execute(state: AgentState) -> str:
    if state.get("db_error") is None:
        return "summarize"
    if state.get("retry_count", 0) < settings.agent_max_retries:
        return "fix_sql"
    return "fatal_error"
