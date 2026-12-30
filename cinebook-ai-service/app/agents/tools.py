import json
import math
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.database.models import Movie, Theater, Screen, Show, AgentToolCall, UserPreference
from app.services.retrieval_service import RetrievalService
from app.services.recommendation_service import RecommendationService

# --- Pydantic Tool Schemas ---
class SearchMoviesArgs(BaseModel):
    query: str = Field(..., description="Natural language search description (e.g., 'time travel sci-fi', 'family comedy')")
    genre: Optional[str] = Field(None, description="Optional genre filter")
    limit: int = Field(default=5, ge=1, le=10)

class MovieDetailsArgs(BaseModel):
    title_or_id: str = Field(..., description="Movie title or UUID to look up")

class RecommendationsArgs(BaseModel):
    limit: int = Field(default=5, ge=1, le=10)

class ShowtimesArgs(BaseModel):
    movie_title: Optional[str] = Field(None, description="Movie title to check showtimes for")
    city: Optional[str] = Field(default="Mumbai", description="City name (e.g. Mumbai, Delhi, Bengaluru)")
    date: Optional[str] = Field(None, description="Optional date filter in YYYY-MM-DD format")

class BookingQuoteArgs(BaseModel):
    num_tickets: int = Field(default=2, ge=1, le=10, description="Number of tickets")
    ticket_tier: str = Field(default="REGULAR", description="REGULAR, PREMIUM, or RECLINER")
    movie_title: Optional[str] = Field(None, description="Optional movie title to look up show base price")
    city: Optional[str] = Field(None, description="Optional city to match active show base price")


def _java_round(value: float) -> int:
    """Match Java Math.round(double) = (long) Math.floor(a + 0.5d) for non-negative prices."""
    return int(math.floor(value + 0.5))


TIER_MULTIPLIERS = {
    "REGULAR": 1.0,
    "PREMIUM": 1.5,
    "RECLINER": 2.0,
}
DEFAULT_SHOW_BASE_PRICE_PAISE = 25000  # Matches DataInitializer/ShowService default ₹250
CONVENIENCE_FEE_RATE = 0.025
GST_RATE = 0.18

# --- Tool Execution Registry ---
class AgentTools:
    TOOL_DEFINITIONS = [
        {
            "type": "function",
            "function": {
                "name": "search_movies",
                "description": "Search the active CineBook catalog using hybrid semantic similarity and full-text keyword retrieval.",
                "parameters": SearchMoviesArgs.schema()
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_movie_details",
                "description": "Retrieve comprehensive metadata (synopsis, duration, rating, genre, language) for a specific movie title or ID.",
                "parameters": MovieDetailsArgs.schema()
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_recommendations",
                "description": "Curate personalized movie recommendations based on user genre affinities, viewing history, and high-rated catalog titles.",
                "parameters": RecommendationsArgs.schema()
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_showtimes",
                "description": "Look up scheduled theater showtimes, screen formats (IMAX, 4DX, Dolby), and cities.",
                "parameters": ShowtimesArgs.schema()
            }
        },
        {
            "type": "function",
            "function": {
                "name": "calculate_booking_quote",
                "description": "Calculate price quote, convenience fee, and GST for a cinema ticket purchase without booking seats.",
                "parameters": BookingQuoteArgs.schema()
            }
        }
    ]

    @classmethod
    def execute_tool(
        cls,
        tool_name: str,
        arguments_json: str,
        db: Session,
        user_id: Optional[uuid.UUID] = None,
        session_id: Optional[uuid.UUID] = None,
        reference_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Executes a validated allowlisted tool, tracks execution duration,
        and logs an audit record into agent_tool_calls.
        """
        start_time = time.time()
        status = "SUCCESS"
        error_msg = None
        result_data: Any = None

        try:
            raw_args = json.loads(arguments_json) if isinstance(arguments_json, str) else arguments_json
        except Exception:
            raw_args = {}

        try:
            if tool_name == "search_movies":
                args = SearchMoviesArgs(**raw_args)
                results = RetrievalService.search_hybrid(
                    db=db,
                    query=args.query,
                    genre=args.genre,
                    limit=args.limit
                )
                result_data = [
                    {
                        "id": str(r.id),
                        "title": r.title,
                        "genre": r.genre,
                        "language": r.language,
                        "rating": r.rating,
                        "similarity_score": r.similarity_score
                    }
                    for r in results
                ]

            elif tool_name == "get_movie_details":
                args = MovieDetailsArgs(**raw_args)
                target = args.title_or_id.strip()
                movie = db.query(Movie).filter(
                    (Movie.title.ilike(f"%{target}%")) |
                    (Movie.id == target if len(target) == 36 else False)
                ).first()
                if movie:
                    result_data = {
                        "id": str(movie.id),
                        "title": movie.title,
                        "genre": movie.genre,
                        "language": movie.language,
                        "duration_minutes": movie.duration_minutes,
                        "rating": float(movie.rating) if movie.rating else None,
                        "description": movie.description
                    }
                else:
                    result_data = {"error": f"Movie '{target}' not found in active catalog."}

            elif tool_name == "get_recommendations":
                args = RecommendationsArgs(**raw_args)
                response = RecommendationService.get_recommendations(
                    db=db,
                    user_id=user_id,
                    limit=args.limit
                )
                result_data = [
                    {
                        "movie_id": str(r.movie_id),
                        "title": r.title,
                        "genre": r.genre,
                        "rating": r.rating,
                        "reason": r.recommendation_reason
                    }
                    for r in response.recommendations
                ]

            elif tool_name == "get_showtimes":
                args = ShowtimesArgs(**raw_args)
                if db is None:
                    result_data = {
                        "city": args.city,
                        "movie": args.movie_title,
                        "date": args.date,
                        "available_slots": [],
                        "total_shows_found": 0,
                        "error": "Database session unavailable for live showtime lookup.",
                    }
                else:
                    ref_now = reference_time or datetime.now()
                    base_query = (
                        db.query(Show, Movie, Screen, Theater)
                        .join(Movie, Show.movie_id == Movie.id)
                        .join(Screen, Show.screen_id == Screen.id)
                        .join(Theater, Screen.theater_id == Theater.id)
                        .filter(Show.is_active.is_(True), Movie.is_active.is_(True))
                    )
                    if args.city and args.city.strip():
                        base_query = base_query.filter(Theater.city.ilike(f"%{args.city.strip()}%"))
                    if args.movie_title and args.movie_title.strip():
                        base_query = base_query.filter(Movie.title.ilike(f"%{args.movie_title.strip()}%"))

                    if args.date and args.date.strip():
                        try:
                            target_day = datetime.strptime(args.date.strip(), "%Y-%m-%d")
                        except ValueError:
                            raise ValueError(f"Invalid date format '{args.date}'. Expected YYYY-MM-DD.")
                        day_start = target_day.replace(hour=0, minute=0, second=0, microsecond=0)
                        day_end = target_day.replace(hour=23, minute=59, second=59, microsecond=999999)
                        rows = (
                            base_query.filter(Show.start_time >= day_start, Show.start_time <= day_end)
                            .order_by(Show.start_time.asc())
                            .limit(8)
                            .all()
                        )
                    else:
                        rows = (
                            base_query.filter(Show.start_time >= ref_now)
                            .order_by(Show.start_time.asc())
                            .limit(8)
                            .all()
                        )

                    available_slots = []
                    for show, movie, screen, theater in rows:
                        base_paise = int(show.base_price)
                        available_slots.append({
                            "show_id": str(show.id),
                            "movie": movie.title,
                            "city": theater.city,
                            "theater": theater.name,
                            "address": theater.address,
                            "screen": screen.name,
                            "start_time": show.start_time.isoformat(),
                            "base_price_paise": base_paise,
                            "regular_inr": round(base_paise / 100.0, 2),
                            "premium_inr": round(round(base_paise * TIER_MULTIPLIERS["PREMIUM"]) / 100.0, 2),
                            "recliner_inr": round(round(base_paise * TIER_MULTIPLIERS["RECLINER"]) / 100.0, 2),
                        })
                    result_data = {
                        "city": args.city,
                        "movie": args.movie_title or (available_slots[0]["movie"] if available_slots else None),
                        "date": args.date,
                        "reference_time": ref_now.isoformat(),
                        "available_slots": available_slots,
                        "total_shows_found": len(available_slots),
                    }

            elif tool_name == "calculate_booking_quote":
                args = BookingQuoteArgs(**raw_args)
                tier = args.ticket_tier.strip().upper()
                if tier not in TIER_MULTIPLIERS:
                    raise ValueError(f"Unsupported ticket_tier '{args.ticket_tier}'. Choose REGULAR, PREMIUM, or RECLINER.")

                has_movie = bool(args.movie_title and args.movie_title.strip())
                has_city = bool(args.city and args.city.strip())

                base_paise = DEFAULT_SHOW_BASE_PRICE_PAISE
                price_source = "default_show_base_price"
                ambiguous_shows: List[Dict[str, Any]] = []

                if (has_movie or has_city) and db is not None:
                    price_query = (
                        db.query(Show, Movie, Screen, Theater)
                        .join(Movie, Show.movie_id == Movie.id)
                        .join(Screen, Show.screen_id == Screen.id)
                        .join(Theater, Screen.theater_id == Theater.id)
                        .filter(Show.is_active.is_(True), Movie.is_active.is_(True))
                    )
                    if has_movie:
                        price_query = price_query.filter(Movie.title.ilike(f"%{args.movie_title.strip()}%"))
                    if has_city:
                        price_query = price_query.filter(Theater.city.ilike(f"%{args.city.strip()}%"))
                    distinct_prices = sorted({
                        int(row[0])
                        for row in price_query.with_entities(Show.base_price).distinct().all()
                        if row[0] is not None
                    })
                    if len(distinct_prices) == 1:
                        base_paise = distinct_prices[0]
                        price_source = "database_show"
                    elif len(distinct_prices) > 1:
                        matched_rows = price_query.order_by(Show.start_time.asc()).limit(10).all()
                        ambiguous_shows = [
                            {
                                "show_id": str(show.id),
                                "movie": movie.title,
                                "city": theater.city,
                                "theater": theater.name,
                                "screen": screen.name,
                                "start_time": show.start_time.isoformat(),
                                "base_price_paise": int(show.base_price),
                                "regular_inr": round(int(show.base_price) / 100.0, 2),
                            }
                            for show, movie, screen, theater in matched_rows
                        ]

                if ambiguous_shows:
                    result_data = {
                        "needs_clarification": True,
                        "message": "Multiple matching shows have different base prices. Please ask the user which show they want before calculating a quote.",
                        "distinct_prices_inr": [round(p / 100.0, 2) for p in distinct_prices],
                        "matching_shows": ambiguous_shows,
                        "num_tickets": args.num_tickets,
                        "tier": tier,
                    }
                else:
                    # Exact integer paise arithmetic and Math.round parity matching backend PricingUtil.java
                    unit_price_paise = _java_round(base_paise * TIER_MULTIPLIERS[tier])
                    subtotal_paise = unit_price_paise * args.num_tickets
                    convenience_fee_paise = _java_round(subtotal_paise * CONVENIENCE_FEE_RATE)
                    gst_paise = _java_round(subtotal_paise * GST_RATE)
                    total_paise = subtotal_paise + convenience_fee_paise + gst_paise

                    result_data = {
                        "tier": tier,
                        "multiplier": TIER_MULTIPLIERS[tier],
                        "num_tickets": args.num_tickets,
                        "base_price_paise": base_paise,
                        "price_source": price_source,
                        "unit_price_paise": unit_price_paise,
                        "subtotal_paise": subtotal_paise,
                        "convenience_fee_paise": convenience_fee_paise,
                        "gst_18_percent_paise": gst_paise,
                        "total_paise": total_paise,
                        "unit_price_inr": round(unit_price_paise / 100.0, 2),
                        "subtotal_inr": round(subtotal_paise / 100.0, 2),
                        "convenience_fee_inr": round(convenience_fee_paise / 100.0, 2),
                        "gst_18_percent_inr": round(gst_paise / 100.0, 2),
                        "total_amount_inr": round(total_paise / 100.0, 2),
                        "pricing_rule": "PricingUtil parity: 1.0x/1.5x/2.0x + 2.5% fee + 18% GST on subtotal",
                        "note": "Quote valid for 10 minutes. Select seats on seatmap to proceed.",
                    }
            else:
                status = "REJECTED"
                error_msg = f"Tool '{tool_name}' is not in the approved allowlist."
                result_data = {"error": error_msg}

        except Exception as e:
            status = "FAILED"
            error_msg = str(e)
            result_data = {"error": error_msg}
            logger.error(f"Error executing agent tool {tool_name}: {error_msg}", exc_info=True)

        duration_ms = int((time.time() - start_time) * 1000)

        # Audit log into agent_tool_calls (when database session is active)
        if db is not None:
            try:
                tool_call_record = AgentToolCall(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    session_id=session_id,
                    tool_name=tool_name,
                    sanitized_arguments=json.dumps(raw_args),
                    execution_status=status,
                    execution_duration_ms=duration_ms,
                    error_message=error_msg,
                    created_at=datetime.now(timezone.utc)
                )
                db.add(tool_call_record)
                db.commit()
            except Exception as log_err:
                logger.warning(f"Failed to record agent tool call audit: {str(log_err)}")
                db.rollback()

        return {
            "tool_name": tool_name,
            "status": status,
            "duration_ms": duration_ms,
            "output": result_data
        }
