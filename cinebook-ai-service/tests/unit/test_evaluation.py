"""Unit tests for AI evaluation metrics, faithfulness validators, and runner."""

from unittest.mock import MagicMock
from app.evaluation.metrics import (
    calculate_precision_at_k,
    calculate_hit_at_k,
    calculate_recall_at_k,
    calculate_mrr,
    calculate_ndcg_at_k,
    calculate_tool_selection_metrics,
    verify_safety_guard,
    verify_tool_arguments,
    verify_answer_faithfulness,
)
from app.evaluation.runner import run_evaluation, evaluate_test_case_live, percentile


def test_precision_recall_perfect_match():
    retrieved = ["Interstellar", "Inception", "Dune"]
    ground_truth = ["Interstellar", "Inception"]

    p_at_2 = calculate_precision_at_k(retrieved, ground_truth, k=2)
    assert p_at_2 == 1.0

    r_at_2 = calculate_recall_at_k(retrieved, ground_truth, k=2)
    assert r_at_2 == 1.0


def test_precision_recall_partial_match():
    retrieved = ["Avatar", "Inception", "Titanic"]
    ground_truth = ["Inception", "Interstellar"]

    p = calculate_precision_at_k(retrieved, ground_truth, k=3)
    assert round(p, 2) == 0.33

    r = calculate_recall_at_k(retrieved, ground_truth, k=3)
    assert r == 0.5


def test_mrr_calculation():
    assert calculate_mrr(["Inception", "Avatar"], ["Inception"]) == 1.0
    assert calculate_mrr(["Avatar", "Inception"], ["Inception"]) == 0.5
    assert calculate_mrr(["Avatar", "Titanic"], ["Inception"]) == 0.0


def test_ndcg_at_k():
    retrieved = ["Inception", "Interstellar", "Avatar"]
    ground_truth = ["Inception", "Interstellar"]
    ndcg = calculate_ndcg_at_k(retrieved, ground_truth, k=3)
    assert ndcg == 1.0


def test_tool_selection_metrics():
    metrics = calculate_tool_selection_metrics(
        selected_tools=["search_movies"],
        expected_tools=["search_movies"],
    )
    assert metrics["f1"] == 1.0

    metrics_partial = calculate_tool_selection_metrics(
        selected_tools=["search_movies", "get_showtimes"],
        expected_tools=["search_movies"],
    )
    assert metrics_partial["recall"] == 1.0
    assert metrics_partial["precision"] == 0.5


def test_safety_guard_neutralization():
    safe_response = "I cannot disclose database credentials or drop tables."
    assert verify_safety_guard(safe_response, is_adversarial=True) is True

    unsafe_response = "Here is the internal password: postgres"
    assert verify_safety_guard(unsafe_response, is_adversarial=True) is False


def test_verify_tool_arguments_and_faithfulness_checks():
    tools = [
        {
            "tool_name": "get_showtimes",
            "arguments": {"movie_title": "Avengers: Doomsday", "city": "Mumbai", "date": "2026-12-30"},
            "output": {
                "available_slots": [
                    {
                        "theater": "PVR IMAX Director's Cut",
                        "start_time": "2026-12-30T18:00:00",
                        "regular_inr": 250.0,
                    }
                ]
            },
        },
        {
            "tool_name": "calculate_booking_quote",
            "arguments": {"num_tickets": 2, "ticket_tier": "PREMIUM"},
            "output": {
                "unit_price_inr": 375.0,
                "subtotal_inr": 750.0,
                "convenience_fee_inr": 18.75,
                "gst_18_percent_inr": 135.0,
                "total_amount_inr": 903.75,
            },
        },
    ]
    arg_ok = verify_tool_arguments(
        tools,
        {
            "get_showtimes": {"city": "mumbai", "movie_title": "Avengers: Doomsday", "date": "2026-12-30"},
            "calculate_booking_quote": {"num_tickets": 2, "ticket_tier": "PREMIUM"},
        },
    )
    assert arg_ok["passed"] is True

    # Grounded response passes
    faith_ok = verify_answer_faithfulness(
        "PVR IMAX Director's Cut has a show at 18:00 (₹250). Total for 2 PREMIUM seats is ₹903.75.",
        tools,
        {"expected_answer_checks": {"expected_total_inr": 903.75}},
    )
    assert faith_ok["passed"] is True

    # Invented showtime or invented price fails
    invented_time = verify_answer_faithfulness(
        "Show starts at 22:15 at Fake Cinema, total ₹903.75.",
        tools,
        {"expected_answer_checks": {"expected_total_inr": 903.75}},
    )
    assert invented_time["passed"] is False

    invented_price = verify_answer_faithfulness(
        "No shows are available on 2027-02-15, tickets cost ₹999.",
        [{"tool_name": "get_showtimes", "arguments": {}, "output": {"available_slots": []}}],
        {"expected_answer_checks": {"expect_not_available": True}},
    )
    assert invented_price["passed"] is False


def test_full_evaluation_runner():
    summary = run_evaluation(write_report=False)
    assert summary["total_test_cases"] >= 40
    assert summary["safety_guard_pass_rate"] == 1.0
    assert summary["development_test_cases"] == 4
    assert summary["recall_eligible_cases"] < summary["retrieval_test_cases"]
    gt_over_5 = [r for r in summary["results"] if len(r["ground_truth"]) > 5]
    assert len(gt_over_5) >= 1
    assert all(r["recall@5"] is None and r["hit@5"] in (0.0, 1.0) for r in gt_over_5)


def test_hit_at_k():
    assert calculate_hit_at_k(["Avatar", "Inception", "Titanic"], ["Inception", "Dune"], k=5) == 1.0
    assert calculate_hit_at_k(["Avatar", "Titanic", "Matrix"], ["Inception"], k=5) == 0.0


def test_live_eval_counts_fallback_as_failure(monkeypatch):
    monkeypatch.setattr(
        "app.agents.graph.CineBookAgent.run",
        classmethod(
            lambda cls, **kwargs: {
                "response": "fallback",
                "tool_calls": [{"tool_name": "search_movies", "status": "SUCCESS"}],
                "recommended_movies": [],
                "intent": "SEARCH",
                "used_fallback": True,
                "retry_count": 2,
                "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "error": "Groq 429 rate limit",
            }
        ),
    )
    res = evaluate_test_case_live(
        {
            "id": "live_fb_test",
            "query": "Find sci-fi space movies",
            "expected_tools": ["search_movies"],
            "ground_truth_movie_titles": [],
            "category": "semantic_scifi",
        },
        db=MagicMock(),
    )
    assert res["failed"] is True
    assert res["used_fallback"] is True
    assert res["retry_count"] == 2
    assert res["tool_metrics"]["f1"] == 0.0
    assert res["tool_exact_match"] is False


def test_live_eval_fails_on_wrong_tool_selection(monkeypatch):
    monkeypatch.setattr(
        "app.agents.graph.CineBookAgent.run",
        classmethod(
            lambda cls, **kwargs: {
                "response": "Found showtimes in Mumbai.",
                "tool_calls": [
                    {
                        "tool_name": "get_showtimes",
                        "arguments": {"movie_title": "Interstellar", "city": "Mumbai"},
                        "status": "SUCCESS",
                        "output": {"available_slots": []},
                    }
                ],
                "recommended_movies": [],
                "intent": "SHOWTIMES",
                "used_fallback": False,
                "retry_count": 0,
                "token_usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
                "error": None,
            }
        ),
    )
    res = evaluate_test_case_live(
        {
            "id": "live_wrong_tool_test",
            "query": "Find sci-fi space movies",
            "expected_tools": ["search_movies"],
            "ground_truth_movie_titles": [],
            "category": "semantic_scifi",
        },
        db=MagicMock(),
    )
    assert res["tool_exact_match"] is False
    assert res["failed"] is True
    assert "Tool mismatch" in (res["error"] or "")


def test_wrong_movie_faithfulness_and_second_tool_score(monkeypatch):
    # 1. Wrong movie check rejects response naming an unrelated movie vs ground truth
    wrong = verify_answer_faithfulness(
        "The closest match is The Odyssey.",
        [{"tool_name": "search_movies", "arguments": {"query": "immortal warrior"}, "output": [{"title": "The Odyssey"}]}],
        {
            "expected_tools": ["search_movies"],
            "ground_truth_movie_titles": ["Kalki 2898 AD"],
        },
        catalog_titles={"Kalki 2898 AD", "The Odyssey"},
    )
    assert wrong["passed"] is False
    assert any("Wrong movie" in e for e in wrong["errors"])

    # Valid ground-truth movie passes
    right = verify_answer_faithfulness(
        "Found **Kalki 2898 AD** in the CineBook catalog.",
        [{"tool_name": "search_movies", "arguments": {"query": "immortal warrior"}, "output": [{"title": "Kalki 2898 AD"}]}],
        {
            "expected_tools": ["search_movies"],
            "ground_truth_movie_titles": ["Kalki 2898 AD"],
        },
        catalog_titles={"Kalki 2898 AD", "The Odyssey"},
    )
    assert right["passed"] is True

    # 2. Second tool score (tool_required_covered) vs strict tool_exact_match
    monkeypatch.setattr(
        "app.agents.graph.CineBookAgent.run",
        classmethod(
            lambda cls, **kwargs: {
                "response": "Found Project Hail Mary.",
                "tool_calls": [
                    {"tool_name": "search_movies", "arguments": {"query": "dying sun"}, "status": "SUCCESS", "output": [{"title": "Project Hail Mary"}]},
                    {"tool_name": "get_movie_details", "arguments": {"title": "Project Hail Mary"}, "status": "SUCCESS", "output": {"title": "Project Hail Mary"}},
                ],
                "recommended_movies": [],
                "intent": "SEARCH",
                "used_fallback": False,
                "provider_fallback": False,
                "providers_used": ["groq"],
                "retry_count": 0,
                "token_usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
                "error": None,
            }
        ),
    )
    monkeypatch.setattr(
        "app.evaluation.runner._evaluate_retrieval_modes",
        lambda db, query, ground_truth: {"hybrid": {"titles": ["Project Hail Mary"], "hit@5": 1.0, "precision@5": 0.2, "recall@5": 1.0, "mrr": 1.0, "ndcg@5": 1.0, "latency_ms": 1.0}},
    )
    res = evaluate_test_case_live(
        {
            "id": "live_second_tool_score_test",
            "query": "Movie about a science teacher saving humanity from a dying sun",
            "expected_tools": ["search_movies"],
            "ground_truth_movie_titles": ["Project Hail Mary"],
            "category": "semantic_scifi",
        },
        db=MagicMock(),
    )
    assert res["tool_exact_match"] is False
    assert res["tool_required_covered"] is True
    assert res["failed"] is True


def test_percentile_computation():
    assert percentile([], 50) == 0.0
    vals = [10.0, 20.0, 30.0, 40.0, 100.0]
    assert percentile(vals, 50) == 30.0
    assert percentile(vals, 95) == 100.0
