import json
from typing import Dict, Any, Optional
from langchain_core.runnables import RunnableConfig
from app.agents.state import AgentState
from app.agents.guardrails import check_domain_guardrail
from app.agents.prompts import SYSTEM_AGENT_PROMPT
from app.agents.tools import AgentTools
from app.services.llm_service import LLMService


def guardrail_node(state: AgentState) -> Dict[str, Any]:
    """Enforces CineBook domain & anti-injection policy prior to reasoning."""
    guard_refusal = check_domain_guardrail(state["query"])
    if guard_refusal:
        return {
            "intent": "SAFETY_OR_OFF_TOPIC_GUARD",
            "final_response": guard_refusal,
            "tool_calls": [],
        }
    return {}


def understand_intent_node(state: AgentState) -> Dict[str, Any]:
    """Classifies the user's conversational intent to guide the agentic cycle."""
    query_lower = state["query"].lower()
    intent = "GENERAL"

    if any(k in query_lower for k in ["search", "find", "looking for", "about", "similar to"]):
        intent = "SEARCH"
    elif any(k in query_lower for k in ["recommend", "suggest", "what should i watch", "top movies"]):
        intent = "RECOMMENDATION"
    elif any(k in query_lower for k in ["showtime", "show", "timing", "theater", "theatre", "when"]):
        intent = "SHOWTIMES"
    elif any(k in query_lower for k in ["price", "cost", "ticket", "rate", "quote"]):
        intent = "BOOKING_QUOTE"

    return {"intent": intent, "iteration_count": 0}


def agent_reasoning_node(state: AgentState) -> Dict[str, Any]:
    """Evaluates current conversation context and selects tools or final response."""
    messages = [
        {"role": "system", "content": SYSTEM_AGENT_PROMPT},
        *state["messages"],
    ]

    llm_output = LLMService.call_llm(
        messages=messages,
        tools=AgentTools.TOOL_DEFINITIONS,
        allow_fallback=state.get("allow_fallback", True),
    )

    new_tool_calls = llm_output.get("tool_calls", [])
    response_content = llm_output.get("content", "")
    used_fallback = bool(state.get("used_fallback", False) or llm_output.get("used_fallback", False))
    provider_fallback = bool(state.get("provider_fallback", False) or llm_output.get("provider_fallback", False))
    provider = llm_output.get("provider")
    retry_count = int(state.get("retry_count", 0)) + int(llm_output.get("retry_count", 0))
    llm_error = llm_output.get("error") or state.get("llm_error")
    usage = llm_output.get("usage") or {}

    update: Dict[str, Any] = {
        "tool_calls": new_tool_calls,
        "final_response": response_content if not new_tool_calls else None,
        "iteration_count": state["iteration_count"] + 1,
        "used_fallback": used_fallback,
        "provider_fallback": provider_fallback,
        "providers_used": [provider] if provider else [],
        "retry_count": retry_count,
        "llm_error": llm_error,
        "token_usage": [usage] if usage else [],
    }

    if new_tool_calls:
        # Append OpenAI/Groq-compatible assistant tool_calls message so follow-up tool results link cleanly
        update["messages"] = [{
            "role": "assistant",
            "content": response_content or "",
            "tool_calls": [
                {
                    "id": tc.get("id", f"tc-{idx}"),
                    "type": "function",
                    "function": {
                        "name": tc["name"],
                        "arguments": tc["arguments"] if isinstance(tc["arguments"], str) else json.dumps(tc["arguments"]),
                    },
                }
                for idx, tc in enumerate(new_tool_calls)
            ],
        }]

    return update


def execute_tools_node(state: AgentState, config: Optional[RunnableConfig] = None) -> Dict[str, Any]:
    """Executes selected tools safely through AgentTools using DB passed via RunnableConfig."""
    configurable = (config or {}).get("configurable", {})
    db = configurable.get("db")
    reference_time = configurable.get("reference_time")
    executed_tools = []
    tool_messages = []
    recommended_movies = []

    for idx, tc in enumerate(state.get("tool_calls", [])):
        t_name = tc["name"]
        t_args = tc["arguments"]

        exec_result = AgentTools.execute_tool(
            tool_name=t_name,
            arguments_json=t_args,
            db=db,
            user_id=state.get("user_id"),
            session_id=state.get("session_id"),
            reference_time=reference_time,
        )

        parsed_args = (
            t_args
            if isinstance(t_args, dict)
            else json.loads(t_args)
            if isinstance(t_args, str) and t_args.strip()
            else {}
        )
        executed_tools.append({
            "tool_name": t_name,
            "arguments": parsed_args,
            "status": exec_result["status"],
            "duration_ms": exec_result["duration_ms"],
            "output": exec_result.get("output"),
        })

        output_data = exec_result.get("output", {})
        tool_messages.append({
            "role": "tool",
            "tool_call_id": tc.get("id", f"tc-{idx}"),
            "name": t_name,
            "content": json.dumps(output_data),
        })

        if t_name in ["search_movies", "get_recommendations"] and isinstance(output_data, list):
            for m in output_data:
                if isinstance(m, dict) and "title" in m:
                    recommended_movies.append(m)

    return {
        "messages": tool_messages,
        "tool_calls": [],
        "executed_tools": executed_tools,
        "recommended_movies": recommended_movies,
    }


def generate_final_response_node(state: AgentState) -> Dict[str, Any]:
    """Synthesizes concluding assistant response when max iterations reached or response empty."""
    if state.get("final_response"):
        return {"final_response": state["final_response"]}

    if state.get("llm_error") and not state.get("allow_fallback", True):
        return {
            "final_response": "",
            "used_fallback": True,
        }

    # Summarize prior tool outputs as plain text so Groq/OpenAI synthesis does not receive
    # assistant tool_calls history alongside tools=None (which triggers 400 tool_use_failed).
    tool_outputs = state.get("executed_tools") or []
    if tool_outputs:
        serialized_tools = json.dumps(tool_outputs, default=str)[:6000]
        synthesis_prompt = (
            f"User request: {state['query']}\n\n"
            f"Executed tool results:\n{serialized_tools}\n\n"
            "Synthesize a clear, concise final answer grounded strictly in the tool results above. "
            "Do NOT request or invoke any tools."
        )
        messages = [
            {"role": "system", "content": SYSTEM_AGENT_PROMPT},
            {"role": "user", "content": synthesis_prompt},
        ]
    else:
        messages = [
            {"role": "system", "content": SYSTEM_AGENT_PROMPT},
            {"role": "user", "content": state["query"]},
        ]

    llm_output = LLMService.call_llm(
        messages=messages,
        tools=None,
        allow_fallback=state.get("allow_fallback", True),
    )
    usage = llm_output.get("usage") or {}
    used_fallback = bool(state.get("used_fallback", False) or llm_output.get("used_fallback", False))
    provider_fallback = bool(state.get("provider_fallback", False) or llm_output.get("provider_fallback", False))
    provider = llm_output.get("provider")
    retry_count = int(state.get("retry_count", 0)) + int(llm_output.get("retry_count", 0))
    llm_error = llm_output.get("error") or state.get("llm_error")
    content = llm_output.get("content") or (
        "" if not state.get("allow_fallback", True) and llm_error
        else "Here are the best matching options from our catalog based on your request."
    )
    return {
        "final_response": content,
        "used_fallback": used_fallback,
        "provider_fallback": provider_fallback,
        "providers_used": [provider] if provider else [],
        "retry_count": retry_count,
        "llm_error": llm_error,
        "token_usage": [usage] if usage else [],
    }
