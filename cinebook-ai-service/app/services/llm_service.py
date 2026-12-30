import json
import time
from typing import List, Dict, Any, Optional
import httpx
from app.config import settings
from app.core.logging import logger
from app.agents.guardrails import check_domain_guardrail


def _extract_retry_after_seconds(exc: Exception, attempt: int) -> float:
    """Computes bounded exponential backoff respecting Retry-After header when present."""
    response = getattr(exc, "response", None)
    if response is not None:
        headers = getattr(response, "headers", None) or {}
        retry_after = headers.get("retry-after") or headers.get("Retry-After")
        if retry_after:
            try:
                return min(30.0, max(0.5, float(retry_after)))
            except ValueError:
                pass
    return min(20.0, 2.0 * (2 ** attempt))


class LLMService:
    @staticmethod
    def _has_valid_hf_token() -> bool:
        tok = (settings.HF_TOKEN or "").strip()
        return bool(
            tok
            and not tok.startswith("mock")
            and "your_huggingface_token" not in tok.lower()
            and "your_hf_token" not in tok.lower()
        )

    @staticmethod
    def _call_huggingface(
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """Calls Hugging Face Inference Providers OpenAI-compatible router as secondary failover."""
        url = f"{settings.HF_BASE_URL.rstrip('/')}/chat/completions"
        payload: Dict[str, Any] = {
            "model": settings.HF_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": settings.GROQ_MAX_TOKENS,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        resp = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {settings.HF_TOKEN.strip()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=min(float(settings.HF_TIMEOUT_SECONDS), 20.0),
        )
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        choice = choices[0] if choices else {}
        message = choice.get("message") or {}

        raw_tcs = message.get("tool_calls") or []
        tool_calls = []
        for idx, tc in enumerate(raw_tcs):
            fn = tc.get("function") or {}
            args = fn.get("arguments", "{}")
            tool_calls.append({
                "id": tc.get("id") or f"hf-tc-{idx}",
                "name": fn.get("name", ""),
                "arguments": args if isinstance(args, str) else json.dumps(args),
            })

        usage_obj = data.get("usage") or {}
        usage = {
            "prompt_tokens": int(usage_obj.get("prompt_tokens") or 0),
            "completion_tokens": int(usage_obj.get("completion_tokens") or 0),
            "total_tokens": int(usage_obj.get("total_tokens") or 0),
        }
        return {
            "content": message.get("content") or "",
            "tool_calls": tool_calls,
            "finish_reason": choice.get("finish_reason") or "stop",
            "used_fallback": False,
            "provider": "huggingface",
            "provider_fallback": True,
            "retry_count": 0,
            "usage": usage,
            "error": None,
        }

    @staticmethod
    def call_llm(
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.3,
        allow_fallback: bool = True,
        max_rate_limit_retries: int = 3,
    ) -> Dict[str, Any]:
        """
        Sends conversational messages and optional tool definitions to Groq LLM,
        failing over to Hugging Face Inference Router when configured if Groq is
        unavailable or rate-limited. Falls back to deterministic reasoning only
        when allow_fallback=True and all LLM providers fail.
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
                "finish_reason": "stop",
                "used_fallback": False,
                "provider": "guardrail",
                "provider_fallback": False,
                "retry_count": 0,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "error": None,
            }

        has_valid_key = bool(
            settings.GROQ_API_KEY
            and not settings.GROQ_API_KEY.startswith("mock")
            and "YOUR_GROQ_API_KEY" not in settings.GROQ_API_KEY
        )
        retry_count = 0
        last_error: Optional[str] = None

        if has_valid_key:
            from groq import Groq

            client = Groq(
                api_key=settings.GROQ_API_KEY,
                timeout=min(float(settings.GROQ_TIMEOUT_SECONDS), 12.0),
                max_retries=0,
            )

            kwargs: Dict[str, Any] = {
                "model": settings.GROQ_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": settings.GROQ_MAX_TOKENS,
                "timeout": min(float(settings.GROQ_TIMEOUT_SECONDS), 12.0),
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"

            for attempt in range(max_rate_limit_retries + 1):
                try:
                    completion = client.chat.completions.create(**kwargs)
                    choice = completion.choices[0].message

                    tool_calls = []
                    if choice.tool_calls:
                        for tc in choice.tool_calls:
                            tool_calls.append({
                                "id": tc.id,
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            })

                    usage_obj = getattr(completion, "usage", None)
                    usage = {
                        "prompt_tokens": int(getattr(usage_obj, "prompt_tokens", 0) or 0),
                        "completion_tokens": int(getattr(usage_obj, "completion_tokens", 0) or 0),
                        "total_tokens": int(getattr(usage_obj, "total_tokens", 0) or 0),
                    }

                    return {
                        "content": choice.content or "",
                        "tool_calls": tool_calls,
                        "finish_reason": completion.choices[0].finish_reason,
                        "used_fallback": False,
                        "provider": "groq",
                        "provider_fallback": False,
                        "retry_count": retry_count,
                        "usage": usage,
                        "error": None,
                    }
                except Exception as e:
                    last_error = str(e)
                    lowered_err = last_error.lower()
                    is_daily_quota = any(
                        marker in lowered_err
                        for marker in ("requests per day", "tokens per day", "(rpd)", "(tpd)")
                    )
                    status_code = getattr(e, "status_code", None)
                    is_rate_limit = status_code == 429 or "rate_limit" in lowered_err or "429" in lowered_err
                    if is_rate_limit and not is_daily_quota and attempt < max_rate_limit_retries:
                        delay = _extract_retry_after_seconds(e, attempt)
                        retry_count += 1
                        logger.warning(f"Groq rate limit encountered (attempt {attempt + 1}); retrying in {delay:.1f}s")
                        time.sleep(delay)
                        continue
                    logger.error(f"Groq API completion failed: {last_error}", exc_info=True)
                    break
        else:
            last_error = "GROQ_API_KEY is missing or placeholder"

        if LLMService._has_valid_hf_token():
            logger.warning(
                "LLMService failing over from Groq (%s) to Hugging Face Inference Router (%s).",
                last_error,
                settings.HF_MODEL,
            )
            try:
                hf_res = LLMService._call_huggingface(messages=messages, tools=tools, temperature=temperature)
                hf_res["retry_count"] = retry_count
                return hf_res
            except Exception as hf_exc:
                hf_error = str(hf_exc)
                logger.error("Hugging Face failover call also failed: %s", hf_error, exc_info=True)
                last_error = f"Groq: {last_error}; HuggingFace: {hf_error}"

        if not allow_fallback:
            return {
                "content": "",
                "tool_calls": [],
                "finish_reason": "error",
                "used_fallback": True,
                "provider": "none",
                "provider_fallback": False,
                "retry_count": retry_count,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "error": last_error or "LLM providers unavailable while allow_fallback=False",
            }

        logger.warning(
            "LLMService falling back to local deterministic tool-selection reasoning after provider failure: %s",
            last_error,
        )
        fallback = LLMService._mock_reasoning(messages)
        fallback["retry_count"] = retry_count
        fallback["error"] = last_error
        fallback["provider"] = "mock_fallback"
        fallback["provider_fallback"] = False
        return fallback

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
                "finish_reason": "stop",
                "used_fallback": False,
                "retry_count": 0,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "error": None,
            }

        def _fb(content: str, tool_calls: List[Dict[str, Any]], finish_reason: str) -> Dict[str, Any]:
            return {
                "content": content,
                "tool_calls": tool_calls,
                "finish_reason": finish_reason,
                "used_fallback": True,
                "retry_count": 0,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "error": None,
            }

        # Check if previous message already had tool output and format concrete results
        tool_msgs = [m for m in messages if m.get("role") == "tool"]
        if tool_msgs:
            try:
                last_tool = tool_msgs[-1]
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
                        return _fb(
                            "Here are top matching CineBook catalog titles:\n" + "\n".join(lines) + "\n\nClick any movie card to view showtimes and 3D seats!",
                            [],
                            "stop",
                        )
                elif isinstance(parsed, dict):
                    if "available_slots" in parsed:
                        slots_list = parsed["available_slots"][:3]
                        if slots_list:
                            slots = ", ".join(
                                f"{s['theater']} ({s['screen']} @ {s['start_time']}, ₹{s['regular_inr']})"
                                for s in slots_list
                            )
                            return _fb(
                                f"**Showtimes in {parsed.get('city', 'your city')}** for **{parsed.get('movie', 'Featured Movies')}**: {slots}.",
                                [],
                                "stop",
                            )
                        return _fb(
                            f"No active showtimes found for {parsed.get('movie', 'that title')} in {parsed.get('city', 'your city')}.",
                            [],
                            "stop",
                        )
                    if "total_amount_inr" in parsed:
                        return _fb(
                            f"**Ticket Quote ({parsed['num_tickets']} × {parsed['tier']})**: Subtotal ₹{parsed['subtotal_inr']} + Convenience ₹{parsed['convenience_fee_inr']} + GST ₹{parsed['gst_18_percent_inr']} = **Total ₹{parsed['total_amount_inr']}**.",
                            [],
                            "stop",
                        )
            except Exception:
                pass
            return _fb(
                "Based on our live catalog search, here are top matching titles and show details that align with your request. Let me know if you want showtimes, pricing, or help with 3D seat selection!",
                [],
                "stop",
            )

        if any(w in last_user_msg for w in ["fair exchange", "resale", "waitlist", "scalping"]):
            return _fb(
                "**CineBook Fair Exchange** lets ticket holders resell confirmed tickets strictly at **face value** (zero scalping markup). "
                "When purchased, the seller's old QR pass is invalidated and a fresh QR pass is issued to the buyer. "
                "Click **Fair Exchange** in the top navbar to browse listings or join a sold-out show waitlist!",
                [],
                "stop",
            )

        if any(w in last_user_msg for w in ["split", "group", "bill", "friends"]):
            return _fb(
                "**Split & Hold (Split the Bill)** lets you select 2–6 seats in the **3D Auditorium** and click **Split & Hold**. "
                "Seats lock for **10 minutes** while each friend opens the shared link, claims their seat, and pays only their individual share!",
                [],
                "stop",
            )

        if any(w in last_user_msg for w in ["snack", "interval", "popcorn", "nachos"]):
            return _fb(
                "**Interval Express Snacks** lets you pre-order Caramel Popcorn, Queso Nachos, Churros, or Combos directly inside the Seat Map checkout so they're delivered at intermission!",
                [],
                "stop",
            )

        # Intent-based mock tool selector
        if any(w in last_user_msg for w in ["search", "find", "sci-fi", "thriller", "action", "movie"]):
            return _fb(
                "",
                [{
                    "id": "mock-tc-1",
                    "name": "search_movies",
                    "arguments": json.dumps({"query": last_user_msg, "limit": 3}),
                }],
                "tool_calls",
            )
        elif any(w in last_user_msg for w in ["recommend", "suggest", "popular"]):
            return _fb(
                "",
                [{
                    "id": "mock-tc-2",
                    "name": "get_recommendations",
                    "arguments": json.dumps({"limit": 3}),
                }],
                "tool_calls",
            )
        elif any(w in last_user_msg for w in ["showtime", "theater", "screen", "time"]):
            return _fb(
                "",
                [{
                    "id": "mock-tc-3",
                    "name": "get_showtimes",
                    "arguments": json.dumps({"movie_title": "Dune", "city": "Mumbai"}),
                }],
                "tool_calls",
            )
        elif any(w in last_user_msg for w in ["price", "cost", "quote", "ticket"]):
            return _fb(
                "",
                [{
                    "id": "mock-tc-4",
                    "name": "calculate_booking_quote",
                    "arguments": json.dumps({"num_tickets": 2, "ticket_tier": "REGULAR"}),
                }],
                "tool_calls",
            )
        else:
            return _fb(
                "Welcome to CineBook! I am your AI movie concierge. I can search our catalog, check showtimes, curate personalized recommendations, and calculate ticket quotes. What would you like to watch today?",
                [],
                "stop",
            )
