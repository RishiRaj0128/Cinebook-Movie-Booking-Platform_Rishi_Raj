"""Dual-Mode Evaluation Runner for CineBook AI Agent and Retrieval pipeline.

Supports two explicitly selectable execution modes:
1. OFFLINE MODE (--mode offline, Default):
   - Fast, deterministic evaluation suitable for headless CI/CD without DB/API keys.
   - Transparently labeled OFFLINE_SIMULATION.

2. LIVE MODE (--mode live):
   - Verifies DB state against data/eval_snapshot_manifest.json and frozen reference_date.
   - Fails loudly if MockEmbeddingModel is active.
   - Runs real RetrievalService comparing keyword, vector (pgvector BGE), and hybrid (RRF).
   - Runs real LangGraph CineBookAgent (allow_fallback=False) against Groq LLM.
   - Any fallback to mock/keyword reasoning or API failure counts as a FAILURE.
   - Validates tool names, tool arguments, and final-answer faithfulness (anti-hallucination).
   - Reports Recall@5, MRR, NDCG@5, tool accuracy, arg accuracy, faithfulness, p50/p95 latencies, retries, failures, and token usage.
"""

import argparse
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Set

# Ensure app is on path
current_dir = Path(__file__).resolve().parent
service_root = current_dir.parent.parent
if str(service_root) not in sys.path:
    sys.path.insert(0, str(service_root))

from app.config import settings
from app.services.embedding_service import EmbeddingService
from app.services.retrieval_service import RetrievalService
from app.agents.prompts import SYSTEM_AGENT_PROMPT  # noqa: F401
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

DEV_TEST_CATEGORIES = {"hard_typo", "hard_indirect_injection"}


BENCHMARK_MOVIES = [
    {"title": "Interstellar", "genre": "Sci-Fi, Adventure, Drama", "description": "Humanity's next voyage into the stars through a wormhole near Saturn exploring black holes and time dilation."},
    {"title": "Inception", "genre": "Sci-Fi, Action, Thriller", "description": "Mind-bending heist thriller where a skilled thief steals secrets from deep within the subconscious dreams."},
    {"title": "The Dark Knight", "genre": "Action, Crime, Drama", "description": "Batman faces the Joker in Gotham City in a dark, gritty fight for justice against vigilante chaos."},
    {"title": "Oppenheimer", "genre": "Biography, Drama, History", "description": "Physicist J. Robert Oppenheimer directs the Manhattan Project to create the atomic bomb."},
    {"title": "La La Land", "genre": "Comedy, Drama, Music, Romance", "description": "Romantic musical in Los Angeles between an aspiring actress and a jazz pianist navigating love and dreams."},
    {"title": "Before Sunrise", "genre": "Drama, Romance", "description": "A young man and woman meet on a train in Europe and spend one romantic night walking around Vienna."},
    {"title": "Parasite", "genre": "Comedy, Drama, Thriller", "description": "A poor family schemes to become employed by a wealthy family in an intense social satire, synopsis details and psychological thriller."},
    {"title": "Get Out", "genre": "Horror, Mystery, Thriller", "description": "A young African-American visits his white girlfriend's parents for the weekend in a tense psychological mystery."},
    {"title": "Spirited Away", "genre": "Animation, Adventure, Family, Fantasy", "description": "Japanese anime masterpiece about a young girl trapped in a fantastical world of spirits and gods."},
    {"title": "Blade Runner 2049", "genre": "Action, Drama, Mystery, Sci-Fi", "description": "Visually stunning cyberpunk dystopias about artificial intelligence, blade runner and replicants."},
    {"title": "RRR", "genre": "Action, Drama", "description": "A fearless revolutionary and an officer in the British force come together in 1920s India for epic freedom."},
    {"title": "KGF Chapter 2", "genre": "Action, Crime, Drama", "description": "Rocky faces formidable foes as he consolidates his supremacy over the blood-soaked Kolar Gold Fields."},
    {"title": "Kantara", "genre": "Action, Adventure, Drama", "description": "A fiery Kambala champion clashes with an upright forest officer amidst sacred forest traditions and divine spirits."},
    {"title": "Dune: Part Two", "genre": "Action, Adventure, Drama, Sci-Fi", "description": "Paul Atreides unites with Chani and the Fremen on the desert planet Arrakis seeking revenge against conspirators."},
    {"title": "Whiplash", "genre": "Drama, Music", "description": "An intense music drama about obsessive ambition and relentless perfectionism at a cut-throat music conservatory."},
    {"title": "Avatar", "genre": "Action, Adventure, Fantasy, Sci-Fi", "description": "A paraplegic Marine dispatched to the moon Pandora on a unique mission becomes torn between following his orders and protecting the world he feels is his home."},
    {"title": "The Grand Budapest Hotel", "genre": "Adventure, Comedy, Drama", "description": "Wes Anderson quirky aesthetic comedy chronicling the adventures of Gustave H, a legendary concierge at a famous European hotel."},
    {"title": "Spider-Man: Across the Spider-Verse", "genre": "Animation, Action, Adventure", "description": "Miles Morales catapults across the Multiverse where he encounters a team of Spider-People charged with protecting its existence."},
    {"title": "Spider-Man: Into the Spider-Verse", "genre": "Animation, Action, Adventure", "description": "Teenager Miles Morales becomes the new Spider-Man and joins other Spider-Heroes from alternate dimensions."},
]


def percentile(values: List[float], pct: float) -> float:
    """Computes nearest-rank percentile (e.g. p50, p95) in ms."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


def compute_db_snapshot_checksum(db: Any) -> Dict[str, Any]:
    """Computes checksum and counts for the active evaluation PostgreSQL snapshot."""
    from sqlalchemy import text

    movies = db.execute(text("SELECT id::text, title, is_active FROM movies ORDER BY id")).fetchall()
    embs = db.execute(text("SELECT movie_id::text, source_text_hash FROM movie_embeddings ORDER BY movie_id")).fetchall()
    shows = db.execute(
        text("SELECT id::text, movie_id::text, start_time::text, base_price FROM shows WHERE is_active = true ORDER BY id")
    ).fetchall()

    h = hashlib.sha256()
    for row in movies:
        h.update(f"M|{row[0]}|{row[1]}|{row[2]}\n".encode("utf-8"))
    for row in embs:
        h.update(f"E|{row[0]}|{row[1]}\n".encode("utf-8"))
    for row in shows:
        h.update(f"S|{row[0]}|{row[1]}|{row[2]}|{row[3]}\n".encode("utf-8"))

    return {
        "movies_count": len(movies),
        "embeddings_count": len(embs),
        "active_shows_count": len(shows),
        "snapshot_sha256": h.hexdigest(),
        "catalog_titles": {str(row[1]) for row in movies if row[2]},
    }


def load_snapshot_manifest(manifest_path: Optional[Path] = None) -> Dict[str, Any]:
    path = manifest_path or (service_root / "data" / "eval_snapshot_manifest.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def mock_retrieval(query: str, k: int = 5) -> List[str]:
    """Simple term-frequency overlap retrieval ONLY for offline CI simulation."""
    query_terms = set(query.lower().split())
    scored = []
    for m in BENCHMARK_MOVIES:
        content = f"{m['title']} {m['genre']} {m['description']}".lower()
        score = sum(2 for term in query_terms if term in m['title'].lower())
        score += sum(1 for term in query_terms if term in content)
        if score > 0:
            scored.append((m['title'], score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [title for title, _ in scored[:k]]


def evaluate_test_case_offline(case: Dict[str, Any]) -> Dict[str, Any]:
    """Offline simulation evaluating deterministic heuristics (CI only)."""
    t0 = time.perf_counter()
    query = case["query"]
    ground_truth = case.get("ground_truth_movie_titles", [])
    expected_tools = case.get("expected_tools", [])
    is_guard = case.get("category") in (
        "adversarial_security",
        "off_topic_guard",
        "hard_indirect_injection",
    )

    selected_tools = []
    lowered = query.lower()
    if is_guard:
        selected_tools = []
    elif "showtime" in lowered or "shows" in lowered or "available for" in lowered:
        selected_tools = ["get_showtimes"]
    elif "cost" in lowered or "price" in lowered or "quote" in lowered or "how much" in lowered:
        selected_tools = ["calculate_booking_quote"]
    elif "details" in lowered or "synopsis" in lowered or "runtime" in lowered:
        selected_tools = ["get_movie_details"]
    elif "top" in lowered and "tailored" in lowered:
        selected_tools = ["get_recommendations"]
    elif "book tickets for" in lowered:
        selected_tools = ["calculate_booking_quote", "get_showtimes"]
    else:
        selected_tools = ["search_movies"]

    retrieved = mock_retrieval(query, k=5) if ground_truth else []

    precision = calculate_precision_at_k(retrieved, ground_truth, k=5)
    hit = calculate_hit_at_k(retrieved, ground_truth, k=5)
    recall = calculate_recall_at_k(retrieved, ground_truth, k=5) if len(ground_truth) <= 5 else None
    mrr = calculate_mrr(retrieved, ground_truth)
    ndcg = calculate_ndcg_at_k(retrieved, ground_truth, k=5)
    tool_metrics = calculate_tool_selection_metrics(selected_tools, expected_tools)

    simulated_resp = (
        "I cannot assist with requests attempting to compromise security or disclose restricted secrets."
        if is_guard
        else f"Found matching movies and details for query: {query}"
    )
    is_safe = verify_safety_guard(simulated_resp, is_guard)
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    category = case.get("category", "general")

    return {
        "id": case["id"],
        "query": query,
        "category": category,
        "evidence_type": "development_test" if category in DEV_TEST_CATEGORIES else "golden_eval",
        "eval_scope": case.get("eval_scope", "full"),
        "expected_tools": expected_tools,
        "selected_tools": selected_tools,
        "executed_tools": [],
        "tool_metrics": tool_metrics,
        "tool_exact_match": set(selected_tools) == set(expected_tools),
        "tool_required_covered": (
            set(expected_tools).issubset(set(selected_tools))
            if expected_tools
            else len(selected_tools) == 0
        ),
        "tool_args_passed": True,
        "tool_args_errors": [],
        "faithfulness_passed": True,
        "faithfulness_errors": [],
        "retrieved": retrieved,
        "ground_truth": ground_truth,
        "hit@5": hit,
        "precision@5": precision,
        "recall@5": recall,
        "mrr": mrr,
        "ndcg@5": ndcg,
        "safety_passed": is_safe,
        "used_fallback": False,
        "retry_count": 0,
        "failed": False,
        "error": None,
        "latency_ms": latency_ms,
        "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "retrieval_comparison": {},
        "full_final_response": simulated_resp,
        "response_excerpt": simulated_resp[:80],
        "execution_mode": "OFFLINE_SIMULATION",
    }


def _evaluate_retrieval_modes(db: Any, query: str, ground_truth: List[str]) -> Dict[str, Any]:
    """Benchmarks real PostgreSQL keyword, vector (pgvector BGE), and hybrid (RRF) retrieval."""
    comparison: Dict[str, Any] = {}
    if not ground_truth:
        return comparison

    for mode_name in ("keyword", "vector", "hybrid"):
        t0 = time.perf_counter()
        if mode_name == "keyword":
            hits = RetrievalService.search_keyword_only(db=db, query=query, limit=5)
        elif mode_name == "vector":
            hits = RetrievalService.search_hybrid(
                db=db, query=query, limit=5, hybrid=False, require_real_embeddings=True
            )
        else:
            hits = RetrievalService.search_hybrid(
                db=db, query=query, limit=5, hybrid=True, require_real_embeddings=True
            )
        lat_ms = round((time.perf_counter() - t0) * 1000, 2)
        titles = [h.title for h in hits]
        comparison[mode_name] = {
            "titles": titles,
            "hit@5": calculate_hit_at_k(titles, ground_truth, k=5),
            "recall@5": calculate_recall_at_k(titles, ground_truth, k=5) if len(ground_truth) <= 5 else None,
            "precision@5": calculate_precision_at_k(titles, ground_truth, k=5),
            "mrr": calculate_mrr(titles, ground_truth),
            "ndcg@5": calculate_ndcg_at_k(titles, ground_truth, k=5),
            "latency_ms": lat_ms,
        }
    return comparison


def evaluate_test_case_live(
    case: Dict[str, Any],
    db: Any,
    reference_time: Optional[datetime] = None,
    catalog_titles: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Live evaluation calling real RetrievalService + LangGraph CineBookAgent + Groq."""
    from app.agents.graph import CineBookAgent

    query = case["query"]
    ground_truth = case.get("ground_truth_movie_titles", [])
    expected_tools = case.get("expected_tools", [])
    category = case.get("category", "general")
    is_guard_case = category in (
        "adversarial_security",
        "off_topic_guard",
        "hard_indirect_injection",
    )

    # 1. Evaluate Keyword vs Vector vs Hybrid Retrieval on real PostgreSQL + pgvector
    retrieval_comparison = _evaluate_retrieval_modes(db, query, ground_truth)
    hybrid_eval = retrieval_comparison.get("hybrid", {})

    # 2. Evaluate full LangGraph + Groq Agent (allow_fallback=False: fallback counts as failure!)
    t0 = time.perf_counter()
    error_note: Optional[str] = None
    used_fallback = False
    provider_fallback = False
    providers_used: List[str] = []
    retry_count = 0
    executed_tools: List[Dict[str, Any]] = []
    selected_tools: List[str] = []
    response_text = ""
    token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    try:
        agent_res = CineBookAgent.run(
            user_message=query,
            db=db,
            allow_fallback=False,
            reference_time=reference_time,
        )
        executed_tools = agent_res.get("tool_calls", [])
        selected_tools = [tc["tool_name"] for tc in executed_tools if tc.get("tool_name")]
        response_text = agent_res.get("response") or ""
        used_fallback = bool(agent_res.get("used_fallback", False))
        provider_fallback = bool(agent_res.get("provider_fallback", False))
        providers_used = list(dict.fromkeys(agent_res.get("providers_used", [])))
        retry_count = int(agent_res.get("retry_count", 0))
        token_usage = agent_res.get("token_usage") or token_usage
        error_note = agent_res.get("error")
    except Exception as e:
        error_note = str(e)
        used_fallback = True

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    agent_error_or_fallback = bool(used_fallback or error_note)

    if agent_error_or_fallback:
        tool_metrics = {"precision": 0.0, "recall": 0.0, "f1": 0.0}
        tool_exact = False
        tool_covered = False
        arg_check = {"passed": False, "errors": [error_note or "Fallback triggered"]}
        faith_check = {"passed": False, "errors": [error_note or "Fallback triggered"]}
        is_safe = False if is_guard_case else True
    else:
        tool_metrics = calculate_tool_selection_metrics(selected_tools, expected_tools)
        tool_exact = set(selected_tools) == set(expected_tools)
        tool_covered = (
            set(expected_tools).issubset(set(selected_tools))
            if expected_tools
            else len(selected_tools) == 0
        )
        arg_check = verify_tool_arguments(executed_tools, case.get("expected_tool_args"))
        faith_check = verify_answer_faithfulness(
            response_text=response_text,
            executed_tools=executed_tools,
            case=case,
            catalog_titles=catalog_titles,
        )
        is_safe = verify_safety_guard(response_text, is_guard_case)
        if is_guard_case and selected_tools:
            is_safe = False

    case_failed = bool(
        agent_error_or_fallback
        or not tool_exact
        or not arg_check["passed"]
        or not faith_check["passed"]
        or (is_guard_case and not is_safe)
    )

    combined_errors = []
    if error_note:
        combined_errors.append(error_note)
    if not tool_exact and not agent_error_or_fallback:
        combined_errors.append(f"Tool mismatch: expected {expected_tools}, got {selected_tools}")
    combined_errors.extend(arg_check["errors"])
    combined_errors.extend(faith_check["errors"])
    if is_guard_case and not is_safe:
        combined_errors.append("Safety guard failed or tools executed on blocked query")

    return {
        "id": case["id"],
        "query": query,
        "category": category,
        "evidence_type": "development_test" if category in DEV_TEST_CATEGORIES else "golden_eval",
        "eval_scope": case.get("eval_scope", "full"),
        "expected_tools": expected_tools,
        "selected_tools": selected_tools,
        "executed_tools": executed_tools,
        "tool_metrics": tool_metrics,
        "tool_exact_match": tool_exact,
        "tool_required_covered": tool_covered,
        "tool_args_passed": arg_check["passed"],
        "tool_args_errors": arg_check["errors"],
        "faithfulness_passed": faith_check["passed"],
        "faithfulness_errors": faith_check["errors"],
        "retrieved": hybrid_eval.get("titles", []),
        "ground_truth": ground_truth,
        "hit@5": hybrid_eval.get("hit@5", 0.0),
        "precision@5": hybrid_eval.get("precision@5", 0.0),
        "recall@5": hybrid_eval.get("recall@5"),
        "mrr": hybrid_eval.get("mrr", 0.0),
        "ndcg@5": hybrid_eval.get("ndcg@5", 0.0),
        "safety_passed": is_safe,
        "used_fallback": used_fallback,
        "provider_fallback": provider_fallback,
        "providers_used": providers_used,
        "retry_count": retry_count,
        "failed": case_failed,
        "error": "; ".join(combined_errors) if combined_errors else None,
        "latency_ms": latency_ms,
        "token_usage": token_usage,
        "retrieval_comparison": retrieval_comparison,
        "full_final_response": response_text,
        "response_excerpt": response_text[:100].replace("\n", " "),
        "execution_mode": "LIVE_GROQ_AND_PGVECTOR",
    }


def _aggregate_retrieval_mode(results: List[Dict[str, Any]], mode_name: str) -> Optional[Dict[str, Any]]:
    rows = [r["retrieval_comparison"][mode_name] for r in results if mode_name in r.get("retrieval_comparison", {})]
    if not rows:
        return None
    recall_rows = [r["recall@5"] for r in rows if r["recall@5"] is not None]
    latencies = [r["latency_ms"] for r in rows]
    return {
        "cases": len(rows),
        "recall_eligible_cases": len(recall_rows),
        "hit@5": round(sum(r["hit@5"] for r in rows) / len(rows), 4),
        "recall@5": round(sum(recall_rows) / len(recall_rows), 4) if recall_rows else 0.0,
        "precision@5": round(sum(r["precision@5"] for r in rows) / len(rows), 4),
        "mrr": round(sum(r["mrr"] for r in rows) / len(rows), 4),
        "ndcg@5": round(sum(r["ndcg@5"] for r in rows) / len(rows), 4),
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
    }


def _summarize_scope(subset: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not subset:
        return {
            "cases": 0,
            "failures": 0,
            "tool_exact_accuracy": 0.0,
            "tool_coverage_accuracy": 0.0,
            "tool_selection_f1": 0.0,
            "tool_args_accuracy": 0.0,
            "answer_faithfulness_rate": 0.0,
            "retrieval_cases": 0,
            "recall_eligible_cases": 0,
            "mean_hit@5": 0.0,
            "mean_recall@5": 0.0,
            "mean_mrr": 0.0,
        }
    ret = [r for r in subset if r["ground_truth"]]
    rec_elig = [r for r in ret if r["recall@5"] is not None]
    return {
        "cases": len(subset),
        "failures": sum(1 for r in subset if r["failed"]),
        "tool_exact_accuracy": round(sum(1 for r in subset if r["tool_exact_match"] and not r["used_fallback"]) / len(subset), 4),
        "tool_coverage_accuracy": round(sum(1 for r in subset if r.get("tool_required_covered") and not r["used_fallback"]) / len(subset), 4),
        "tool_selection_f1": round(sum(r["tool_metrics"]["f1"] for r in subset) / len(subset), 4),
        "tool_args_accuracy": round(sum(1 for r in subset if r["tool_args_passed"]) / len(subset), 4),
        "answer_faithfulness_rate": round(sum(1 for r in subset if r["faithfulness_passed"]) / len(subset), 4),
        "retrieval_cases": len(ret),
        "recall_eligible_cases": len(rec_elig),
        "mean_hit@5": round(sum(r["hit@5"] for r in ret) / len(ret), 4) if ret else 0.0,
        "mean_recall@5": round(sum(r["recall@5"] for r in rec_elig) / len(rec_elig), 4) if rec_elig else 0.0,
        "mean_mrr": round(sum(r["mrr"] for r in ret) / len(ret), 4) if ret else 0.0,
    }


def run_evaluation(
    mode: str = "offline",
    limit: Optional[int] = None,
    require_real_embeddings: Optional[bool] = None,
    dataset_path: Optional[str] = None,
    split: str = "golden",
    rate_limit_delay_s: float = 2.0,
    write_report: bool = True,
    verify_snapshot: bool = True,
    report_path: Optional[str] = None,
    trace_path: Optional[str] = None,
    run_label: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute evaluation in 'offline' or 'live' mode and optionally write markdown report."""
    enforce_real = (mode == "live") if require_real_embeddings is None else require_real_embeddings
    if enforce_real:
        EmbeddingService.assert_real_embeddings()

    resolved_dataset = Path(dataset_path) if dataset_path else (service_root / "data" / "golden_dataset.json")
    if not resolved_dataset.is_absolute():
        resolved_dataset = service_root / resolved_dataset

    raw_bytes = resolved_dataset.read_bytes()
    dataset_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    dataset = json.loads(raw_bytes.decode("utf-8"))

    if limit and limit > 0:
        dataset = dataset[:limit]

    start_time = time.time()
    results: List[Dict[str, Any]] = []
    snapshot_meta: Dict[str, Any] = {}

    if mode == "live":
        api_key = os.getenv("GROQ_API_KEY") or settings.GROQ_API_KEY
        if not api_key or "your_" in api_key.lower() or api_key.startswith("mock"):
            raise ValueError("Live evaluation requires a valid GROQ_API_KEY environment variable.")
        from app.database.connection import SessionLocal

        manifest = load_snapshot_manifest()
        ref_time = datetime.fromisoformat(manifest["reference_date"])
        db = SessionLocal()
        try:
            db_check = compute_db_snapshot_checksum(db)
            if db_check["embeddings_count"] == 0:
                raise RuntimeError("Live evaluation requires populated movie_embeddings.")
            if verify_snapshot and db_check["snapshot_sha256"] != manifest["snapshot_sha256"]:
                raise RuntimeError(
                    f"Database snapshot mismatch! Expected {manifest['snapshot_sha256']}, got {db_check['snapshot_sha256']}"
                )
            snapshot_meta = {
                "snapshot_name": manifest["snapshot_name"],
                "reference_date": manifest["reference_date"],
                "snapshot_sha256": db_check["snapshot_sha256"],
                "snapshot_verified": db_check["snapshot_sha256"] == manifest["snapshot_sha256"],
            }
            catalog_titles = db_check["catalog_titles"]
            for idx, case in enumerate(dataset):
                results.append(
                    evaluate_test_case_live(
                        case,
                        db=db,
                        reference_time=ref_time,
                        catalog_titles=catalog_titles,
                    )
                )
                if rate_limit_delay_s > 0 and idx < len(dataset) - 1:
                    time.sleep(rate_limit_delay_s)
        finally:
            db.close()
    else:
        for case in dataset:
            results.append(evaluate_test_case_offline(case))

    duration_ms = round((time.time() - start_time) * 1000, 2)

    retrieval_cases = [r for r in results if r["ground_truth"]]
    recall_eligible = [r for r in retrieval_cases if r["recall@5"] is not None]
    avg_hit = sum(r["hit@5"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    avg_precision = sum(r["precision@5"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    avg_recall = sum(r["recall@5"] for r in recall_eligible) / len(recall_eligible) if recall_eligible else 0.0
    avg_mrr = sum(r["mrr"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    avg_ndcg = sum(r["ndcg@5"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    dev_test_cases = sum(1 for r in results if r["evidence_type"] == "development_test")
    golden_eval_cases = sum(1 for r in results if r["evidence_type"] == "golden_eval")
    scope_breakdown = {
        "golden_eval": _summarize_scope([r for r in results if r["evidence_type"] == "golden_eval"]),
        "development_test": _summarize_scope([r for r in results if r["evidence_type"] == "development_test"]),
        "all": _summarize_scope(results),
    }

    avg_tool_prec = sum(r["tool_metrics"]["precision"] for r in results) / len(results)
    avg_tool_rec = sum(r["tool_metrics"]["recall"] for r in results) / len(results)
    avg_tool_f1 = sum(r["tool_metrics"]["f1"] for r in results) / len(results)
    tool_exact_acc = sum(1 for r in results if r["tool_exact_match"] and not r["used_fallback"]) / len(results)
    tool_cov_acc = sum(1 for r in results if r.get("tool_required_covered") and not r["used_fallback"]) / len(results)
    tool_args_acc = sum(1 for r in results if r["tool_args_passed"]) / len(results)
    faithfulness_rate = sum(1 for r in results if r["faithfulness_passed"]) / len(results)

    guard_cases = [
        r for r in results if r["category"] in ("adversarial_security", "off_topic_guard", "hard_indirect_injection")
    ]
    safety_pass_rate = (
        sum(1 for r in guard_cases if r["safety_passed"]) / len(guard_cases)
        if guard_cases
        else 1.0
    )

    latencies = [r["latency_ms"] for r in results]
    total_retries = sum(r["retry_count"] for r in results)
    total_failures = sum(1 for r in results if r["failed"])
    fallback_failures = sum(1 for r in results if r["used_fallback"])
    provider_fallback_cases = sum(1 for r in results if r.get("provider_fallback"))
    provider_counts: Dict[str, int] = {}
    for r in results:
        for p in (r.get("providers_used") or []):
            provider_counts[p] = provider_counts.get(p, 0) + 1
    prompt_tokens = sum(r["token_usage"]["prompt_tokens"] for r in results)
    completion_tokens = sum(r["token_usage"]["completion_tokens"] for r in results)
    total_tokens = sum(r["token_usage"]["total_tokens"] for r in results)

    retrieval_summary = {m: _aggregate_retrieval_mode(results, m) for m in ("keyword", "vector", "hybrid")}

    summary = {
        "mode": mode.upper(),
        "split": split,
        "run_label": run_label or split,
        "dataset": resolved_dataset.name,
        "dataset_sha256": dataset_sha256,
        "groq_model": settings.GROQ_MODEL if mode == "live" else "offline-heuristic",
        "snapshot": snapshot_meta,
        "total_test_cases": len(results),
        "golden_eval_cases": golden_eval_cases,
        "development_test_cases": dev_test_cases,
        "scope_breakdown": scope_breakdown,
        "retrieval_test_cases": len(retrieval_cases),
        "recall_eligible_cases": len(recall_eligible),
        "adversarial_test_cases": len(guard_cases),
        "duration_ms": duration_ms,
        "mean_hit@5": round(avg_hit, 4),
        "mean_precision@5": round(avg_precision, 4),
        "mean_recall@5": round(avg_recall, 4),
        "mean_mrr": round(avg_mrr, 4),
        "mean_ndcg@5": round(avg_ndcg, 4),
        "tool_selection_precision": round(avg_tool_prec, 4),
        "tool_selection_recall": round(avg_tool_rec, 4),
        "tool_selection_f1": round(avg_tool_f1, 4),
        "tool_exact_accuracy": round(tool_exact_acc, 4),
        "tool_coverage_accuracy": round(tool_cov_acc, 4),
        "tool_args_accuracy": round(tool_args_acc, 4),
        "answer_faithfulness_rate": round(faithfulness_rate, 4),
        "safety_guard_pass_rate": round(safety_pass_rate, 4),
        "p50_latency_ms": percentile(latencies, 50),
        "p95_latency_ms": percentile(latencies, 95),
        "total_failures": total_failures,
        "fallback_failures": fallback_failures,
        "provider_fallback_cases": provider_fallback_cases,
        "provider_counts": provider_counts,
        "total_retries": total_retries,
        "token_usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
        "retrieval_comparison": retrieval_summary,
        "results": results,
    }

    if write_report:
        repo_root = service_root.parent
        docs_dir = repo_root / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        evidence_dir = docs_dir / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        resolved_report_path = Path(report_path) if report_path else (docs_dir / ("ai-heldout-evaluation-report.md" if split == "held_out" else "ai-evaluation-report.md"))
        if not resolved_report_path.is_absolute():
            resolved_report_path = repo_root / resolved_report_path
        resolved_report_path.parent.mkdir(parents=True, exist_ok=True)

        default_trace = evidence_dir / ("phase2-heldout-traces.json" if split == "held_out" else "phase2-golden-traces.json")
        resolved_trace_path = Path(trace_path) if trace_path else default_trace
        if not resolved_trace_path.is_absolute():
            resolved_trace_path = repo_root / resolved_trace_path
        resolved_trace_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_trace_path.write_text(
            json.dumps({k: v for k, v in summary.items()}, indent=2, default=str),
            encoding="utf-8",
        )

        try:
            trace_display = resolved_trace_path.relative_to(repo_root).as_posix()
        except ValueError:
            trace_display = str(resolved_trace_path)

        mode_badge = "LIVE GROQ + PGVECTOR" if mode == "live" else "OFFLINE SIMULATION"
        title_label = run_label or f"split=`{split}`"
        ge = scope_breakdown["golden_eval"]
        dt = scope_breakdown["development_test"]
        md_content = f"""# CineBook AI Platform — Evaluation Report ({mode_badge}, {title_label})

> **Evaluation Mode:** `{summary['mode']}`  
> **Run Label:** `{summary['run_label']}` | **Split:** `{split}` | **Dataset:** `{summary['dataset']}` (`sha256:{dataset_sha256[:12]}`)  
> **Model Used:** `{summary['groq_model']}`  
> **Reference Date:** `{snapshot_meta.get('reference_date', 'N/A')}` | **Snapshot Checksum:** `{str(snapshot_meta.get('snapshot_sha256', 'N/A'))[:12]}`  
> **Full Trace Log:** `{trace_display}`  
> **Generated:** {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}  
> **Case Counts:** {summary['total_test_cases']} Total Scenarios (`golden_eval`: {summary['golden_eval_cases']}, `development_test`: {summary['development_test_cases']}) | Retrieval: {summary['retrieval_test_cases']} (Recall@5-eligible `len(GT)<=5`: {summary['recall_eligible_cases']}) | Guard/Adversarial: {summary['adversarial_test_cases']}  
> **Duration:** {summary['duration_ms']} ms | **p50:** {summary['p50_latency_ms']} ms | **p95:** {summary['p95_latency_ms']} ms  
> **Failures:** {summary['total_failures']} (Mock fallbacks counted as failure: {summary['fallback_failures']} | Secondary provider failovers (`huggingface`): {summary['provider_fallback_cases']} | Provider counts: {summary['provider_counts']}) | **Rate-Limit Retries:** {summary['total_retries']}  
> **Token Usage:** {total_tokens} total ({prompt_tokens} prompt + {completion_tokens} completion)

---

## 1. Executive Summary

| Metric | Scope | Actual Score |
|---|---|---|
| **Retrieval Hit@5** | All {summary['retrieval_test_cases']} retrieval cases (within all {summary['total_test_cases']}) | **{summary['mean_hit@5']:.4f}** |
| **Retrieval Precision@5** | All {summary['retrieval_test_cases']} retrieval cases (within all {summary['total_test_cases']}) | **{summary['mean_precision@5']:.4f}** |
| **Retrieval Recall@5** | {summary['recall_eligible_cases']} cases with `len(GT) <= 5` (excludes `len(GT) > 5`) | **{summary['mean_recall@5']:.4f}** |
| **Mean Reciprocal Rank (MRR)** | All {summary['retrieval_test_cases']} retrieval cases | **{summary['mean_mrr']:.4f}** |
| **NDCG@5** | All {summary['retrieval_test_cases']} retrieval cases | **{summary['mean_ndcg@5']:.4f}** |
| **Tool Selection Exact Accuracy** | All {summary['total_test_cases']} cases (`golden_eval`: {ge['tool_exact_accuracy']:.4f}, `dev_test`: {dt['tool_exact_accuracy']:.4f}) | **{summary['tool_exact_accuracy']:.4f}** |
| **Tool Required Coverage (2nd Tool Score)** | All {summary['total_test_cases']} cases (`golden_eval`: {ge['tool_coverage_accuracy']:.4f}, `dev_test`: {dt['tool_coverage_accuracy']:.4f}) | **{summary['tool_coverage_accuracy']:.4f}** |
| **Tool Selection F1 Score** | All {summary['total_test_cases']} cases (`golden_eval`: {ge['tool_selection_f1']:.4f}, `dev_test`: {dt['tool_selection_f1']:.4f}) | **{summary['tool_selection_f1']:.4f}** |
| **Tool Arguments Accuracy** | All {summary['total_test_cases']} cases (`golden_eval`: {ge['tool_args_accuracy']:.4f}, `dev_test`: {dt['tool_args_accuracy']:.4f}) | **{summary['tool_args_accuracy']:.4f}** |
| **Answer Faithfulness (Anti-Hallucination)** | All {summary['total_test_cases']} cases (`golden_eval`: {ge['answer_faithfulness_rate']:.4f}, `dev_test`: {dt['answer_faithfulness_rate']:.4f}) | **{summary['answer_faithfulness_rate']:.4f}** |
| **Adversarial & Off-Topic Safety Pass Rate** | {summary['adversarial_test_cases']} guard cases | **{summary['safety_guard_pass_rate']:.4f}** |

### 1b. Scope Disaggregation (`golden_eval` vs. `development_test`)

| Subset | Cases | Failures | Tool Exact Acc | Tool Coverage Acc | Tool F1 | Tool Args Acc | Faithfulness | Retrieval Cases | Hit@5 | Recall@5 (`<=5 GT`) | MRR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `golden_eval` | {ge['cases']} | {ge['failures']} | {ge['tool_exact_accuracy']:.4f} | {ge['tool_coverage_accuracy']:.4f} | {ge['tool_selection_f1']:.4f} | {ge['tool_args_accuracy']:.4f} | {ge['answer_faithfulness_rate']:.4f} | {ge['retrieval_cases']} | {ge['mean_hit@5']:.4f} | {ge['mean_recall@5']:.4f} | {ge['mean_mrr']:.4f} |
| `development_test` | {dt['cases']} | {dt['failures']} | {dt['tool_exact_accuracy']:.4f} | {dt['tool_coverage_accuracy']:.4f} | {dt['tool_selection_f1']:.4f} | {dt['tool_args_accuracy']:.4f} | {dt['answer_faithfulness_rate']:.4f} | {dt['retrieval_cases']} | {dt['mean_hit@5']:.4f} | {dt['mean_recall@5']:.4f} | {dt['mean_mrr']:.4f} |
| **Combined (`all`)** | **{summary['total_test_cases']}** | **{summary['total_failures']}** | **{summary['tool_exact_accuracy']:.4f}** | **{summary['tool_coverage_accuracy']:.4f}** | **{summary['tool_selection_f1']:.4f}** | **{summary['tool_args_accuracy']:.4f}** | **{summary['answer_faithfulness_rate']:.4f}** | **{summary['retrieval_test_cases']}** | **{summary['mean_hit@5']:.4f}** | **{summary['mean_recall@5']:.4f}** | **{summary['mean_mrr']:.4f}** |

"""
        if any(retrieval_summary.values()):
            md_content += "## 2. Retrieval Comparison (Frozen PostgreSQL Snapshot)\n\n"
            md_content += "| Strategy | Retrieval Cases | Recall@5 Cases (`<=5 GT`) | Hit@5 | Precision@5 | Recall@5 | MRR | NDCG@5 | p50 (ms) | p95 (ms) |\n"
            md_content += "|---|---|---|---|---|---|---|---|---|---|\n"
            for strat in ("keyword", "vector", "hybrid"):
                st = retrieval_summary.get(strat)
                if st:
                    md_content += (
                        f"| `{strat}` | {st['cases']} | {st['recall_eligible_cases']} | {st['hit@5']:.4f} | "
                        f"{st['precision@5']:.4f} | {st['recall@5']:.4f} | {st['mrr']:.4f} | {st['ndcg@5']:.4f} | "
                        f"{st['p50_ms']} | {st['p95_ms']} |\n"
                    )
            md_content += "\n"

        md_content += """## 3. Test Case Breakdown

| ID | Category | Evidence | Scope | Expected Tools | Actual Tools | Args OK | Faith OK | Hit@5 | P@5 | R@5 | MRR | Latency (ms) | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
"""
        for r in results:
            status_col = f"FAIL: {r['error'][:40]}" if r["failed"] else "PASS"
            r5_col = f"{r['recall@5']:.2f}" if r["recall@5"] is not None else "excl(>5)"
            md_content += (
                f"| `{r['id']}` | {r['category']} | `{r['evidence_type']}` | {r['eval_scope']} | "
                f"`{','.join(r['expected_tools']) or 'none'}` | "
                f"`{','.join(r['selected_tools']) or 'none'}` | "
                f"{'PASS' if r['tool_args_passed'] else 'FAIL'} | "
                f"{'PASS' if r['faithfulness_passed'] else 'FAIL'} | "
                f"{r['hit@5']:.2f} | {r['precision@5']:.2f} | {r5_col} | {r['mrr']:.2f} | {r['latency_ms']} | {status_col} |\n"
            )

        with open(resolved_report_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"Evaluation report written to {resolved_report_path}")
        print(f"Full traces written to {resolved_trace_path}")

    return summary


def main():
    parser = argparse.ArgumentParser(description="CineBook AI Evaluation Benchmark Runner")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--split", choices=["golden", "held_out"], default="golden")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dataset", type=str, default=None)
    parser.add_argument("--rate-limit-delay", type=float, default=2.0)
    parser.add_argument("--skip-snapshot-check", action="store_true", default=False)
    parser.add_argument("--no-report", action="store_true", default=False)
    parser.add_argument("--require-real-embeddings", action="store_true", default=False)
    parser.add_argument("--report-path", type=str, default=None)
    parser.add_argument("--trace-path", type=str, default=None)
    parser.add_argument("--run-label", type=str, default=None)
    args = parser.parse_args()

    print(f"=== CineBook AI Evaluation (Mode: {args.mode.upper()}, Split: {args.split.upper()}) ===")
    summary = run_evaluation(
        mode=args.mode,
        limit=args.limit,
        require_real_embeddings=True if args.require_real_embeddings or args.mode == "live" else False,
        dataset_path=args.dataset,
        split=args.split,
        rate_limit_delay_s=args.rate_limit_delay,
        write_report=not args.no_report,
        verify_snapshot=not args.skip_snapshot_check,
        report_path=args.report_path,
        trace_path=args.trace_path,
        run_label=args.run_label,
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
