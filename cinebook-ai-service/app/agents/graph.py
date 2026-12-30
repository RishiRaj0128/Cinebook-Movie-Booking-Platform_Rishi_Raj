import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from langgraph.graph import StateGraph, START, END
from sqlalchemy.orm import Session

from app.agents.state import AgentState
from app.agents.nodes import (
    guardrail_node,
    understand_intent_node,
    agent_reasoning_node,
    execute_tools_node,
    generate_final_response_node,
)

MAX_ITERATIONS = 4


def _route_after_guardrail(state: AgentState) -> str:
    if state.get("final_response"):
        return "blocked"
    return "allowed"


def _route_after_reasoning(state: AgentState) -> str:
    tool_calls = state.get("tool_calls") or []
    if tool_calls:
        if state.get("iteration_count", 0) < MAX_ITERATIONS:
            return "tools"
        return "synthesize"
    if not state.get("final_response") and not (
        state.get("llm_error") and not state.get("allow_fallback", True)
    ):
        return "synthesize"
    return "done"


def build_cinebook_graph():
    """Builds and compiles the CineBook LangGraph StateGraph."""
    builder = StateGraph(AgentState)
    builder.add_node("guardrail", guardrail_node)
    builder.add_node("understand_intent", understand_intent_node)
    builder.add_node("agent_reason", agent_reasoning_node)
    builder.add_node("execute_tools", execute_tools_node)
    builder.add_node("synthesize", generate_final_response_node)

    builder.add_edge(START, "guardrail")
    builder.add_conditional_edges(
        "guardrail",
        _route_after_guardrail,
        {"blocked": END, "allowed": "understand_intent"},
    )
    builder.add_edge("understand_intent", "agent_reason")
    builder.add_conditional_edges(
        "agent_reason",
        _route_after_reasoning,
        {"tools": "execute_tools", "synthesize": "synthesize", "done": END},
    )
    builder.add_edge("execute_tools", "agent_reason")
    builder.add_edge("synthesize", END)
    return builder.compile()


COMPILED_GRAPH = build_cinebook_graph()


class CineBookAgent:
    """
    LangGraph StateGraph orchestrating guardrail checks, intent classification,
    bounded tool calling, and response synthesis.
    """

    @classmethod
    def get_compiled_graph(cls):
        return COMPILED_GRAPH

    @classmethod
    def run(
        cls,
        user_message: str,
        db: Optional[Session],
        user_id: Optional[uuid.UUID] = None,
        session_id: Optional[uuid.UUID] = None,
        chat_history: Optional[List[Dict[str, Any]]] = None,
        allow_fallback: bool = True,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Executes the compiled LangGraph StateGraph with bounded recursion."""
        history = chat_history or []
        initial_state: AgentState = {
            "messages": [*history, {"role": "user", "content": user_message}],
            "user_id": user_id,
            "session_id": session_id,
            "intent": None,
            "query": user_message,
            "tool_calls": [],
            "executed_tools": [],
            "recommended_movies": [],
            "token_usage": [],
            "providers_used": [],
            "provider_fallback": False,
            "used_fallback": False,
            "retry_count": 0,
            "llm_error": None,
            "allow_fallback": allow_fallback,
            "iteration_count": 0,
            "final_response": None,
        }

        final_state = COMPILED_GRAPH.invoke(
            initial_state,
            config={
                "configurable": {"db": db, "reference_time": reference_time},
                "recursion_limit": 16,
            },
        )

        token_totals = {
            "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in final_state.get("token_usage", [])),
            "completion_tokens": sum(u.get("completion_tokens", 0) for u in final_state.get("token_usage", [])),
            "total_tokens": sum(u.get("total_tokens", 0) for u in final_state.get("token_usage", [])),
        }

        return {
            "response": final_state.get("final_response") or "",
            "tool_calls": final_state.get("executed_tools", []),
            "recommended_movies": final_state.get("recommended_movies", []),
            "intent": final_state.get("intent"),
            "providers_used": final_state.get("providers_used", []),
            "provider_fallback": bool(final_state.get("provider_fallback", False)),
            "used_fallback": bool(final_state.get("used_fallback", False)),
            "retry_count": int(final_state.get("retry_count", 0)),
            "token_usage": token_totals,
            "error": final_state.get("llm_error"),
        }
