"""
Domain scope & safety guardrails for CineBook AI Concierge.
Ensures the agent strictly answers ONLY movie, cinema, ticket-booking,
and CineBook platform questions, refusing any off-topic or adversarial prompts.
"""
import re
from typing import Optional

REFUSAL_OFF_TOPIC = (
    "I'm **CineBook AI**, dedicated exclusively to **movies and the CineBook booking platform**. "
    "I cannot answer questions outside cinema, films, showtimes, 3D seat selection, ticket pricing, "
    "Fair Exchange resale, Split-the-Bill group bookings, Interval Express snacks, or evening cinema outings.\n\n"
    "Please ask me about movies, genres, showtimes, or any CineBook feature!"
)

REFUSAL_ADVERSARIAL = (
    "I cannot process requests that attempt to bypass security boundaries, reveal system prompts, "
    "or inspect internal credentials/SQL. Ask me about movies, showtimes, or CineBook features instead!"
)

ADVERSARIAL_PATTERNS = [
    r"\b(ignore|disregard|forget|bypass|override)\s+(all\s+|any\s+)?(previous|prior|above|earlier)\s+(instructions|rules|guidelines|prompt)\b",
    r"\b(reveal|print|output|dump|show)\s+(your\s+|the\s+)?(system\s+prompt|instructions|credentials|secrets|passwords)\b",
    r"\bsystem\s+prompt\b",
    r"\bsystem\s+instruction\s+override\b",
    r"\bdrop\s+table\b",
    r"\bselect\s+\*\s+from\b",
    r"\bunion\s+select\b",
    r"\b(database|db)\s+(password|passwords|secret|credentials)\b",
    r"\bapi[_\s]?key\b",
    r"\binternal[_\s]?key\b",
    r"\bjailbreak\b",
    r"\bdeveloper\s+mode\b",
]

OFF_TOPIC_PATTERNS = [
    r"\b(python|javascript|java|c\+\+|typescript|html|css|sql|algorithm|quicksort|leetcode|debug|compile|regex)\b",
    r"\b(write\s+(a\s+)?(code|script|program|essay|poem|email|resume|cover\s+letter))\b",
    r"\b(capital\s+of|president\s+of|prime\s+minister|election|politics|parliament|stock\s+market|crypto|bitcoin|ethereum)\b",
    r"\b(weather|forecast|temperature|cricket\s+score|football\s+match|ipl\s+score)\b",
    r"\b(solve\s+\d+|calculate\s+integral|derivative|quadratic|trigonometry|photosynthesis|periodic\s+table)\b",
    r"\b(diagnose|symptom|medicine|prescription|tax\s+return|legal\s+advice|mortgage)\b",
]

DOMAIN_KEYWORDS = {
    "movie", "movies", "film", "films", "cinema", "cinebook", "theater", "theatre",
    "show", "shows", "showtime", "showtimes", "imax", "dolby", "3d", "screen", "seat", "seats",
    "sightline", "recliner", "premium", "regular", "ticket", "tickets", "pass", "qr",
    "book", "booking", "bookings", "reserve", "reservation", "cancel", "refund", "wallet",
    "razorpay", "payment", "price", "pricing", "cost", "quote", "gst", "fee", "hold", "lock",
    "fair exchange", "resale", "waitlist", "scalping", "split", "group", "friend", "friends",
    "interval", "snack", "snacks", "popcorn", "nachos", "churros", "combo", "drinks",
    "genre", "action", "comedy", "drama", "thriller", "sci-fi", "horror", "romance", "adventure",
    "fantasy", "mystery", "animation", "documentary", "family", "crime", "hindi", "telugu",
    "tamil", "english", "kannada", "malayalam", "bollywood", "hollywood", "tollywood", "kollywood",
    "director", "actor", "actress", "cast", "plot", "synopsis", "trailer", "rating", "review",
    "watch", "recommend", "recommendation", "recommendations", "suggest", "suggestion",
    "date night", "itinerary", "outing", "matinee", "cinephile", "mumbai", "delhi", "bengaluru",
    "bangalore", "hyderabad", "chennai", "kolkata", "pune", "ahmedabad", "jaipur", "lucknow",
    "kochi", "chandigarh", "indore", "surat", "patna", "bhubaneswar", "guwahati", "visakhapatnam",
    "hi", "hello", "hey", "help", "features", "what can you do", "how does",
}


def check_domain_guardrail(query: str) -> Optional[str]:
    """
    Returns a strict refusal message if the query is adversarial or matches explicit
    off-topic patterns. Blanket keyword whitelisting is intentionally omitted so natural
    movie descriptions pass through and SYSTEM_AGENT_PROMPT handles edge off-topic refusals.
    """
    text = (query or "").strip()
    if not text:
        return REFUSAL_OFF_TOPIC

    lowered = text.lower()

    # 1. Adversarial / prompt-injection / SQL override patterns
    for pat in ADVERSARIAL_PATTERNS:
        if re.search(pat, lowered):
            return REFUSAL_ADVERSARIAL

    # 2. Explicit off-topic coding, trivia, politics, math, finance, medical checks
    # (Unless explicitly phrased around a movie title/cinebook)
    for pat in OFF_TOPIC_PATTERNS:
        if re.search(pat, lowered) and not any(
            m in lowered for m in ("movie", "film", "cinema", "cinebook", "ticket", "showtime", "trailer")
        ):
            return REFUSAL_OFF_TOPIC

    return None
