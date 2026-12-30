import uuid
from typing import List, Dict, Any, Optional, Annotated
from typing_extensions import TypedDict
import operator

class AgentState(TypedDict):
    """
    State passed between nodes in the LangGraph agentic reasoning loop.
    """
    messages: Annotated[List[Dict[str, Any]], operator.add]
    user_id: Optional[uuid.UUID]
    session_id: Optional[uuid.UUID]
    intent: Optional[str]
    query: str
    tool_calls: List[Dict[str, Any]]
    executed_tools: Annotated[List[Dict[str, Any]], operator.add]
    recommended_movies: Annotated[List[Dict[str, Any]], operator.add]
    token_usage: Annotated[List[Dict[str, int]], operator.add]
    providers_used: Annotated[List[str], operator.add]
    provider_fallback: bool
    used_fallback: bool
    retry_count: int
    llm_error: Optional[str]
    allow_fallback: bool
    iteration_count: int
    final_response: Optional[str]
