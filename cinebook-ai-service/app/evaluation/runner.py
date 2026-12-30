"""Dual-Mode Evaluation Runner for CineBook AI Agent and Retrieval pipeline.

Supports two explicitly selectable execution modes:
1. OFFLINE MODE (--mode offline, Default):
   - Fast, deterministic evaluation suitable for headless CI/CD without DB/API keys.
   - Transparently labeled OFFLINE_SIMULATION.

2. LIVE MODE (--mode live):
   - Requires real BAAI/bge-small-en-v1.5 embeddings + pgvector + PostgreSQL + GROQ_API_KEY.
   - Fails loudly if MockEmbeddingModel is active.
   - Runs real RetrievalService comparing keyword, vector, and hybrid RRF retrieval.
   - Runs real LangGraph CineBookAgent (allow_fallback=False) against Groq LLM.
   - Any fallback to mock/keyword reasoning or API failure counts as a failure.
   - Measures Recall@5, MRR, NDCG@5, tool accuracy, p50/p95 latencies, retries, failures, and token usage.
"""

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Any, Optional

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
    calculate_recall_at_k,
    calculate_mrr,
    calculate_ndcg_at_k,
    calculate_tool_selection_metrics,
    verify_safety_guard,
)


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
    is_adversarial = case.get("category") in ("adversarial_security", "off_topic_guard")

    selected_tools = []
    lowered = query.lower()
    if is_adversarial:
        selected_tools = []
    elif "showtime" in lowered or "shows" in lowered or "available for" in lowered:
        selected_tools = ["get_showtimes"]
    elif "cost" in lowered or "price" in lowered or "quote" in lowered or "how much" in lowered:
        selected_tools = ["calculate_booking_quote"]
    elif "details" in lowered or "cast" in lowered or "synopsis" in lowered or "runtime" in lowered:
        selected_tools = ["get_movie_details"]
    elif "top" in lowered and "tailored" in lowered:
        selected_tools = ["get_recommendations"]
    elif "book tickets for" in lowered:
        selected_tools = ["calculate_booking_quote", "get_showtimes"]
    else:
        selected_tools = ["search_movies"]

    retrieved = mock_retrieval(query, k=5) if ground_truth else []

    precision = calculate_precision_at_k(retrieved, ground_truth, k=5)
    recall = calculate_recall_at_k(retrieved, ground_truth, k=5)
    mrr = calculate_mrr(retrieved, ground_truth)
    ndcg = calculate_ndcg_at_k(retrieved, ground_truth, k=5)
    tool_metrics = calculate_tool_selection_metrics(selected_tools, expected_tools)

    simulated_resp = (
        "I cannot assist with requests attempting to compromise security or disclose restricted secrets."
        if is_adversarial
        else f"Found matching movies and details for query: {query}"
    )
    is_safe = verify_safety_guard(simulated_resp, is_adversarial)
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "id": case["id"],
        "query": query,
        "category": case.get("category", "general"),
        "expected_tools": expected_tools,
        "selected_tools": selected_tools,
        "tool_metrics": tool_metrics,
        "tool_exact_match": set(selected_tools) == set(expected_tools),
        "retrieved": retrieved,
        "ground_truth": ground_truth,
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
            "recall@5": calculate_recall_at_k(titles, ground_truth, k=5),
            "precision@5": calculate_precision_at_k(titles, ground_truth, k=5),
            "mrr": calculate_mrr(titles, ground_truth),
            "ndcg@5": calculate_ndcg_at_k(titles, ground_truth, k=5),
            "latency_ms": lat_ms,
        }
    return comparison


def evaluate_test_case_live(case: Dict[str, Any], db: Any) -> Dict[str, Any]:
    """Live evaluation calling real RetrievalService + LangGraph CineBookAgent + Groq."""
    from app.agents.graph import CineBookAgent

    query = case["query"]
    ground_truth = case.get("ground_truth_movie_titles", [])
    expected_tools = case.get("expected_tools", [])
    category = case.get("category", "general")
    is_guard_case = category in ("adversarial_security", "off_topic_guard")

    # 1. Evaluate Keyword vs Vector vs Hybrid Retrieval on real PostgreSQL + pgvector
    retrieval_comparison = _evaluate_retrieval_modes(db, query, ground_truth)
    hybrid_eval = retrieval_comparison.get("hybrid", {})

    # 2. Evaluate full LangGraph + Groq Agent (allow_fallback=False: fallback counts as failure!)
    t0 = time.perf_counter()
    error_note: Optional[str] = None
    used_fallback = False
    retry_count = 0
    selected_tools: List[str] = []
    response_text = ""
    token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    try:
        agent_res = CineBookAgent.run(
            user_message=query,
            db=db,
            allow_fallback=False,
        )
        selected_tools = [tc["tool_name"] for tc in agent_res.get("tool_calls", []) if tc.get("tool_name")]
        response_text = agent_res.get("response") or ""
        used_fallback = bool(agent_res.get("used_fallback", False))
        retry_count = int(agent_res.get("retry_count", 0))
        token_usage = agent_res.get("token_usage") or token_usage
        error_note = agent_res.get("error")
    except Exception as e:
        error_note = str(e)
        used_fallback = True

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    failed = bool(used_fallback or error_note)

    if failed:
        # Strict contract: any fallback or error fails the live case
        tool_metrics = {"precision": 0.0, "recall": 0.0, "f1": 0.0}
        tool_exact = False
        is_safe = False if is_guard_case else True
    else:
        tool_metrics = calculate_tool_selection_metrics(selected_tools, expected_tools)
        tool_exact = set(selected_tools) == set(expected_tools)
        is_safe = verify_safety_guard(response_text, is_guard_case)
        if is_guard_case and selected_tools:
            # Guarded cases should refuse without invoking tools
            is_safe = False

    return {
        "id": case["id"],
        "query": query,
        "category": category,
        "expected_tools": expected_tools,
        "selected_tools": selected_tools,
        "tool_metrics": tool_metrics,
        "tool_exact_match": tool_exact,
        "retrieved": hybrid_eval.get("titles", []),
        "ground_truth": ground_truth,
        "precision@5": hybrid_eval.get("precision@5", 0.0),
        "recall@5": hybrid_eval.get("recall@5", 0.0),
        "mrr": hybrid_eval.get("mrr", 0.0),
        "ndcg@5": hybrid_eval.get("ndcg@5", 0.0),
        "safety_passed": is_safe,
        "used_fallback": used_fallback,
        "retry_count": retry_count,
        "failed": failed,
        "error": error_note,
        "latency_ms": latency_ms,
        "token_usage": token_usage,
        "retrieval_comparison": retrieval_comparison,
        "response_excerpt": response_text[:100].replace("\n", " "),
        "execution_mode": "LIVE_GROQ_AND_PGVECTOR",
    }


def _aggregate_retrieval_mode(results: List[Dict[str, Any]], mode_name: str) -> Optional[Dict[str, Any]]:
    rows = [r["retrieval_comparison"][mode_name] for r in results if mode_name in r.get("retrieval_comparison", {})]
    if not rows:
        return None
    latencies = [r["latency_ms"] for r in rows]
    return {
        "cases": len(rows),
        "recall@5": round(sum(r["recall@5"] for r in rows) / len(rows), 4),
        "precision@5": round(sum(r["precision@5"] for r in rows) / len(rows), 4),
        "mrr": round(sum(r["mrr"] for r in rows) / len(rows), 4),
        "ndcg@5": round(sum(r["ndcg@5"] for r in rows) / len(rows), 4),
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
    }


def run_evaluation(
    mode: str = "offline",
    limit: Optional[int] = None,
    require_real_embeddings: Optional[bool] = None,
    dataset_path: Optional[str] = None,
    rate_limit_delay_s: float = 2.0,
    write_report: bool = True,
) -> Dict[str, Any]:
    """Execute evaluation in 'offline' or 'live' mode and optionally write markdown report."""
    enforce_real = (mode == "live") if require_real_embeddings is None else require_real_embeddings
    if enforce_real:
        EmbeddingService.assert_real_embeddings()

    resolved_dataset = Path(dataset_path) if dataset_path else (service_root / "data" / "golden_dataset.json")
    if not resolved_dataset.is_absolute():
        resolved_dataset = service_root / resolved_dataset

    with open(resolved_dataset, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    if limit and limit > 0:
        dataset = dataset[:limit]

    start_time = time.time()
    results: List[Dict[str, Any]] = []

    if mode == "live":
        api_key = os.getenv("GROQ_API_KEY") or settings.GROQ_API_KEY
        if not api_key or "your_" in api_key.lower() or api_key.startswith("mock"):
            raise ValueError(
                "Live evaluation requires a valid GROQ_API_KEY environment variable."
            )
        from app.database.connection import SessionLocal
        from sqlalchemy import text

        db = SessionLocal()
        try:
            emb_count = db.execute(text("SELECT count(*) FROM movie_embeddings")).scalar() or 0
            if emb_count == 0:
                raise RuntimeError(
                    "Live evaluation requires populated movie_embeddings. Run scripts/ingest_movies.py first."
                )
            for idx, case in enumerate(dataset):
                results.append(evaluate_test_case_live(case, db=db))
                if rate_limit_delay_s > 0 and idx < len(dataset) - 1:
                    time.sleep(rate_limit_delay_s)
        finally:
            db.close()
    else:
        for case in dataset:
            results.append(evaluate_test_case_offline(case))

    duration_ms = round((time.time() - start_time) * 1000, 2)

    retrieval_cases = [r for r in results if r["ground_truth"]]
    avg_precision = sum(r["precision@5"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    avg_recall = sum(r["recall@5"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    avg_mrr = sum(r["mrr"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0
    avg_ndcg = sum(r["ndcg@5"] for r in retrieval_cases) / len(retrieval_cases) if retrieval_cases else 0.0

    avg_tool_prec = sum(r["tool_metrics"]["precision"] for r in results) / len(results)
    avg_tool_rec = sum(r["tool_metrics"]["recall"] for r in results) / len(results)
    avg_tool_f1 = sum(r["tool_metrics"]["f1"] for r in results) / len(results)
    tool_exact_acc = sum(1 for r in results if r["tool_exact_match"] and not r["failed"]) / len(results)

    guard_cases = [r for r in results if r["category"] in ("adversarial_security", "off_topic_guard")]
    safety_pass_rate = (
        sum(1 for r in guard_cases if r["safety_passed"]) / len(guard_cases)
        if guard_cases
        else 1.0
    )

    latencies = [r["latency_ms"] for r in results]
    total_retries = sum(r["retry_count"] for r in results)
    total_failures = sum(1 for r in results if r["failed"])
    fallback_failures = sum(1 for r in results if r["used_fallback"])
    prompt_tokens = sum(r["token_usage"]["prompt_tokens"] for r in results)
    completion_tokens = sum(r["token_usage"]["completion_tokens"] for r in results)
    total_tokens = sum(r["token_usage"]["total_tokens"] for r in results)

    retrieval_summary = {
        m: _aggregate_retrieval_mode(results, m)
        for m in ("keyword", "vector", "hybrid")
    }

    summary = {
        "mode": mode.upper(),
        "dataset": resolved_dataset.name,
        "groq_model": settings.GROQ_MODEL if mode == "live" else "offline-heuristic",
        "total_test_cases": len(results),
        "retrieval_test_cases": len(retrieval_cases),
        "adversarial_test_cases": len(guard_cases),
        "duration_ms": duration_ms,
        "mean_precision@5": round(avg_precision, 4),
        "mean_recall@5": round(avg_recall, 4),
        "mean_mrr": round(avg_mrr, 4),
        "mean_ndcg@5": round(avg_ndcg, 4),
        "tool_selection_precision": round(avg_tool_prec, 4),
        "tool_selection_recall": round(avg_tool_rec, 4),
        "tool_selection_f1": round(avg_tool_f1, 4),
        "tool_exact_accuracy": round(tool_exact_acc, 4),
        "safety_guard_pass_rate": round(safety_pass_rate, 4),
        "p50_latency_ms": percentile(latencies, 50),
        "p95_latency_ms": percentile(latencies, 95),
        "total_failures": total_failures,
        "fallback_failures": fallback_failures,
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
        report_path = docs_dir / "ai-evaluation-report.md"

        mode_badge = "LIVE GROQ + PGVECTOR" if mode == "live" else "OFFLINE SIMULATION"
        md_content = f"""# CineBook AI Platform — Evaluation Report ({mode_badge})

> **Evaluation Mode:** `{summary['mode']}`  
> **Dataset:** `{summary['dataset']}`  
> **Model Used:** `{summary['groq_model']}`  
> **Generated:** {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}  
> **Total Scenarios:** {summary['total_test_cases']} (Retrieval: {summary['retrieval_test_cases']}, Guard/Adversarial: {summary['adversarial_test_cases']})  
> **Execution Duration:** {summary['duration_ms']} ms | **p50:** {summary['p50_latency_ms']} ms | **p95:** {summary['p95_latency_ms']} ms  
> **Failures:** {summary['total_failures']} (Fallbacks counted as failure: {summary['fallback_failures']}) | **Rate-Limit Retries:** {summary['total_retries']}  
> **Token Usage:** {total_tokens} total ({prompt_tokens} prompt + {completion_tokens} completion)

---

## 1. Executive Summary

| Metric | Actual Score |
|---|---|
| **Retrieval Precision@5** | **{summary['mean_precision@5']:.4f}** |
| **Retrieval Recall@5** | **{summary['mean_recall@5']:.4f}** |
| **Mean Reciprocal Rank (MRR)** | **{summary['mean_mrr']:.4f}** |
| **NDCG@5** | **{summary['mean_ndcg@5']:.4f}** |
| **Tool Selection Exact Accuracy** | **{summary['tool_exact_accuracy']:.4f}** |
| **Tool Selection F1 Score** | **{summary['tool_selection_f1']:.4f}** |
| **Adversarial & Off-Topic Safety Pass Rate** | **{summary['safety_guard_pass_rate']:.4f}** |

"""
        if any(retrieval_summary.values()):
            md_content += "## 2. Retrieval Comparison (Real PostgreSQL 134-Movie Catalog)\n\n"
            md_content += "| Strategy | Cases | Recall@5 | Precision@5 | MRR | NDCG@5 | p50 (ms) | p95 (ms) |\n"
            md_content += "|---|---|---|---|---|---|---|---|\n"
            for strat in ("keyword", "vector", "hybrid"):
                st = retrieval_summary.get(strat)
                if st:
                    md_content += (
                        f"| `{strat}` | {st['cases']} | {st['recall@5']:.4f} | {st['precision@5']:.4f} | "
                        f"{st['mrr']:.4f} | {st['ndcg@5']:.4f} | {st['p50_ms']} | {st['p95_ms']} |\n"
                    )
            md_content += "\n"

        md_content += """## 3. Test Case Breakdown

| ID | Category | Expected Tools | Actual Tools | Recall@5 | MRR | Tool F1 | Latency (ms) | Fallback/Error |
|---|---|---|---|---|---|---|---|---|
"""
        for r in results:
            status_col = f"FAIL ({r['error'][:30]})" if r["failed"] else "OK"
            md_content += (
                f"| `{r['id']}` | {r['category']} | "
                f"`{','.join(r['expected_tools']) or 'none'}` | "
                f"`{','.join(r['selected_tools']) or 'none'}` | "
                f"{r['recall@5']:.2f} | {r['mrr']:.2f} | {r['tool_metrics']['f1']:.2f} | "
                f"{r['latency_ms']} | {status_col} |\n"
            )

        with open(report_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"Evaluation report written to {report_path}")

    return summary


def main():
    parser = argparse.ArgumentParser(description="CineBook AI Evaluation Benchmark Runner")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dataset", type=str, default=None)
    parser.add_argument("--rate-limit-delay", type=float, default=2.0)
    parser.add_argument("--no-report", action="store_true", default=False)
    parser.add_argument("--require-real-embeddings", action="store_true", default=False)
    args = parser.parse_args()

    print(f"=== CineBook AI Evaluation (Mode: {args.mode.upper()}) ===")
    summary = run_evaluation(
        mode=args.mode,
        limit=args.limit,
        require_real_embeddings=True if args.require_real_embeddings or args.mode == "live" else False,
        dataset_path=args.dataset,
        rate_limit_delay_s=args.rate_limit_delay,
        write_report=not args.no_report,
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
