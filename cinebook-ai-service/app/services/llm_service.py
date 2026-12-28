import json
from typing import List, Dict, Any, Optional
from app.config import settings
from app.core.logging import logger
from app.agents.prompts import SYSTEM_AGENT_PROMPT
from app.agents.guardrails import check_domain_guardrail

class LLMService:
    @staticmethod
    def call_llm(
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.3
    ) -> Dict[str, Any]:
        """
        Sends conversational messages and optional tool definitions to Groq LLM.
        Falls back to deterministic rule-based tool-selector if running without API key.
        """
        last_user_msg = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user_msg = str(m.get("content", "")).lower()
                break

        guard_refusal = check_domain_guardrail(last_user_msg)
        if guard_refusal:
            return {
                "content": guard_refusal,
                "tool_calls": [],
                "finish_reason": "stop"
            }

        if not settings.GROQ_API_KEY or settings.GROQ_API_KEY.startswith("mock") or "YOUR_GROQ_API_KEY" in settings.GROQ_API_KEY:
            logger.info("Using local deterministic tool-selection reasoning (no valid Groq key configured).")
            return LLMService._mock_reasoning(messages)

        try:
            from groq import Groq
            client = Groq(
                api_key=settings.GROQ_API_KEY,
                timeout=min(float(settings.GROQ_TIMEOUT_SECONDS), 8.0),
                max_retries=0,
            )

            kwargs: Dict[str, Any] = {
                "model": settings.GROQ_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": settings.GROQ_MAX_TOKENS,
                "timeout": min(float(settings.GROQ_TIMEOUT_SECONDS), 8.0),
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"

            completion = client.chat.completions.create(**kwargs)
            choice = completion.choices[0].message

            tool_calls = []
            if choice.tool_calls:
                for tc in choice.tool_calls:
                    tool_calls.append({
                        "id": tc.id,
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    })

            return {
                "content": choice.content or "",
                "tool_calls": tool_calls,
                "finish_reason": completion.choices[0].finish_reason
            }
        except Exception as e:
            logger.error(f"Groq API completion failed: {str(e)}", exc_info=True)
            # Fall back to local tool selector rather than crashing the user request
            return LLMService._mock_reasoning(messages)

    @staticmethod
    def _mock_reasoning(messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Deterministic reasoning fallback for unit tests and offline environments.
        Inspects last user message and selects appropriate tool or replies.
        """
        last_user_msg = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user_msg = str(m.get("content", "")).lower()
                break

        guard_refusal = check_domain_guardrail(last_user_msg)
        if guard_refusal:
            return {
                "content": guard_refusal,
                "tool_calls": [],
                "finish_reason": "stop"
            }

        # Check if previous message already had tool output and format concrete results
        tool_msgs = [m for m in messages if m.get("role") == "tool"]
        if tool_msgs:
            try:
                last_tool = tool_msgs[-1]
                tool_name = last_tool.get("name", "")
                parsed = json.loads(last_tool.get("content", "[]"))
                if isinstance(parsed, list) and parsed:
                    lines = []
                    for item in parsed[:3]:
                        if isinstance(item, dict) and item.get("title"):
                            genre = item.get("genre") or "Cinema"
                            lang = item.get("language") or ""
                            rating = item.get("rating")
                            rating_str = f" ★ {rating}" if rating else ""
                            lines.append(f"• **{item['title']}** ({genre}{' • ' + lang if lang else ''}{rating_str})")
                    if lines:
                        return {
                            "content": "Here are top matching CineBook catalog titles:\n" + "\n".join(lines) + "\n\nClick any movie card to view showtimes and 3D seats!",
                            "tool_calls": [],
                            "finish_reason": "stop"
                        }
                elif isinstance(parsed, dict):
                    if "available_slots" in parsed:
                        slots = ", ".join(f"{s['theater']} ({s['screen']} @ {s['time']}, ₹{s['price_inr']})" for s in parsed["available_slots"][:3])
                        return {
                            "content": f"**Showtimes in {parsed.get('city', 'your city')}** for **{parsed.get('movie', 'Featured Movies')}**: {slots}.",
                            "tool_calls": [],
                            "finish_reason": "stop"
                        }
                    if "total_amount_inr" in parsed:
                        return {
                            "content": f"**Ticket Quote ({parsed['num_tickets']} × {parsed['tier']})**: Subtotal ₹{parsed['subtotal_inr']} + Convenience ₹{parsed['convenience_fee_inr']} + GST ₹{parsed['gst_18_percent_inr']} = **Total ₹{parsed['total_amount_inr']}**.",
                            "tool_calls": [],
                            "finish_reason": "stop"
                        }
            except Exception:
                pass
            return {
                "content": "Based on our live catalog search, here are top matching titles and show details that align with your request. Let me know if you want showtimes, pricing, or help with 3D seat selection!",
                "tool_calls": [],
                "finish_reason": "stop"
            }

        if any(w in last_user_msg for w in ["fair exchange", "resale", "waitlist", "scalping"]):
            return {
                "content": (
                    "**CineBook Fair Exchange** lets ticket holders resell confirmed tickets strictly at **face value** (zero scalping markup). "
                    "When purchased, the seller's old QR pass is invalidated and a fresh QR pass is issued to the buyer. "
                    "Click **Fair Exchange** in the top navbar to browse listings or join a sold-out show waitlist!"
                ),
                "tool_calls": [],
                "finish_reason": "stop"
            }

        if any(w in last_user_msg for w in ["split", "group", "bill", "friends"]):
            return {
                "content": (
                    "**Split & Hold (Split the Bill)** lets you select 2–6 seats in the **3D Auditorium** and click **Split & Hold**. "
                    "Seats lock for **10 minutes** while each friend opens the shared link, claims their seat, and pays only their individual share!"
                ),
                "tool_calls": [],
                "finish_reason": "stop"
            }

        if any(w in last_user_msg for w in ["snack", "interval", "popcorn", "nachos"]):
            return {
                "content": (
                    "**Interval Express Snacks** lets you pre-order Caramel Popcorn, Queso Nachos, Churros, or Combos directly inside the Seat Map checkout so they're delivered at intermission!"
                ),
                "tool_calls": [],
                "finish_reason": "stop"
            }

        # Intent-based mock tool selector
        if any(w in last_user_msg for w in ["search", "find", "sci-fi", "thriller", "action", "movie"]):
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "mock-tc-1",
                        "name": "search_movies",
                        "arguments": json.dumps({"query": last_user_msg, "limit": 3})
                    }
                ],
                "finish_reason": "tool_calls"
            }
        elif any(w in last_user_msg for w in ["recommend", "suggest", "popular"]):
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "mock-tc-2",
                        "name": "get_recommendations",
                        "arguments": json.dumps({"limit": 3})
                    }
                ],
                "finish_reason": "tool_calls"
            }
        elif any(w in last_user_msg for w in ["showtime", "theater", "screen", "time"]):
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "mock-tc-3",
                        "name": "get_showtimes",
                        "arguments": json.dumps({"movie_title": "Interstellar", "city": "Mumbai"})
                    }
                ],
                "finish_reason": "tool_calls"
            }
        elif any(w in last_user_msg for w in ["price", "cost", "quote", "ticket"]):
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "mock-tc-4",
                        "name": "calculate_booking_quote",
                        "arguments": json.dumps({"num_tickets": 2, "ticket_tier": "REGULAR"})
                    }
                ],
                "finish_reason": "tool_calls"
            }
        else:
            return {
                "content": "Welcome to CineBook! I am your AI movie concierge. I can search our catalog, check showtimes, curate personalized recommendations, and calculate ticket quotes. What would you like to watch today?",
                "tool_calls": [],
                "finish_reason": "stop"
            }
