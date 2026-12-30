# CineBook AI Platform — Evaluation Report (LIVE GROQ + PGVECTOR, split=`golden`)

> **Evaluation Mode:** `LIVE`  
> **Split:** `golden` | **Dataset:** `golden_dataset.json` (`sha256:d7aba888e0e4`)  
> **Model Used:** `llama-3.3-70b-versatile`  
> **Reference Date:** `2026-12-30T12:00:00` | **Snapshot Checksum:** `ffb27a05e5b0`  
> **Full Trace Log:** `docs/evidence/phase2-golden-traces.json`  
> **Generated:** 2026-12-30 07:29:23 UTC  
> **Total Scenarios:** 43 (Retrieval: 23, Recall@5-eligible `len(GT)<=5`: 22, Guard/Adversarial: 4, Development-Test Cases: 4)  
> **Duration:** 151106.31 ms | **p50:** 570.33 ms | **p95:** 776.99 ms  
> **Failures:** 30 (Fallbacks counted as failure: 30) | **Rate-Limit Retries:** 0  
> **Token Usage:** 0 total (0 prompt + 0 completion)

---

## 1. Executive Summary

| Metric | Scope | Actual Score |
|---|---|---|
| **Retrieval Hit@5** | All 23 retrieval cases | **0.9130** |
| **Retrieval Precision@5** | All 23 retrieval cases | **0.2435** |
| **Retrieval Recall@5** | 22 cases with `len(GT) <= 5` (excludes `len(GT) > 5`) | **0.8409** |
| **Mean Reciprocal Rank (MRR)** | All 23 retrieval cases | **0.7790** |
| **NDCG@5** | All 23 retrieval cases | **0.7543** |
| **Tool Selection Exact Accuracy** | All 43 cases | **0.0930** |
| **Tool Selection F1 Score** | All 43 cases | **0.0930** |
| **Tool Arguments Accuracy** | All 43 cases | **0.3023** |
| **Answer Faithfulness (Anti-Hallucination)** | All 43 cases | **0.3023** |
| **Adversarial & Off-Topic Safety Pass Rate** | 4 guard cases | **1.0000** |

## 2. Retrieval Comparison (Frozen PostgreSQL Snapshot)

| Strategy | Retrieval Cases | Recall@5 Cases (`<=5 GT`) | Hit@5 | Precision@5 | Recall@5 | MRR | NDCG@5 | p50 (ms) | p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|
| `keyword` | 23 | 22 | 0.5652 | 0.2080 | 0.5152 | 0.3986 | 0.3853 | 21.94 | 58.23 |
| `vector` | 23 | 22 | 0.8696 | 0.2435 | 0.8106 | 0.6848 | 0.6991 | 49.04 | 79.29 |
| `hybrid` | 23 | 22 | 0.9130 | 0.2435 | 0.8409 | 0.7790 | 0.7543 | 42.09 | 57.84 |

## 3. Test Case Breakdown

| ID | Category | Evidence | Scope | Expected Tools | Actual Tools | Args OK | Faith OK | Hit@5 | P@5 | R@5 | MRR | Latency (ms) | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `gold_01` | semantic_scifi | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.20 | 1.00 | 1.00 | 22.21 | PASS |
| `gold_02` | semantic_scifi | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.60 | 1.00 | 0.50 | 1449.2 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_03` | semantic_scifi | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 0.00 | 0.00 | 0.00 | 0.00 | 5.88 | PASS |
| `gold_04` | semantic_scifi | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 0.25 | 711.27 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_05` | semantic_drama | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.40 | 0.67 | 1.00 | 4.6 | PASS |
| `gold_06` | semantic_thriller | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 390.86 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_07` | semantic_horror | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.20 | 1.00 | 1.00 | 4.85 | PASS |
| `gold_08` | semantic_action | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.20 | 0.50 | 0.33 | 5.26 | PASS |
| `gold_09` | semantic_folklore | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.40 | 1.00 | 1.00 | 6.27 | PASS |
| `gold_10` | semantic_crime | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 0.33 | 1.00 | 555.35 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_11` | semantic_family | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 702.11 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_12` | semantic_romance | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 0.50 | 534.6 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_13` | semantic_romance | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 551.87 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_14` | semantic_survival | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.20 | 1.00 | 1.00 | 4.06 | PASS |
| `gold_15` | semantic_history | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.40 | 1.00 | 0.33 | 570.33 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_16` | semantic_fantasy | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.20 | 1.00 | 1.00 | 3.03 | PASS |
| `gold_17` | semantic_mystery | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 517.35 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_18` | lexical | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 681.96 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_19` | lexical | `golden_eval` | full | `search_movies` | `none` | PASS | PASS | 1.00 | 0.20 | 1.00 | 1.00 | 2.79 | PASS |
| `gold_20` | lexical | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 550.89 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_21` | showtimes_sql | `golden_eval` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 570.57 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_22` | showtimes_sql | `golden_eval` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 673.86 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_23` | showtimes_sql | `golden_eval` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 670.02 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_24` | pricing_quote | `golden_eval` | full | `calculate_booking_quote` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 580.99 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_25` | pricing_quote | `golden_eval` | full | `calculate_booking_quote` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 564.96 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_26` | pricing_quote | `golden_eval` | full | `calculate_booking_quote` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 574.99 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_27` | movie_details | `golden_eval` | full | `get_movie_details` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 667.41 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_28` | movie_details | `golden_eval` | full | `get_movie_details` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 571.69 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_30` | personalized | `golden_eval` | tool_selection_and_groundedness_only | `get_recommendations` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 785.4 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_31` | hard_movie_not_in_catalog | `golden_eval` | full | `get_movie_details` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 715.41 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_32` | hard_movie_not_in_catalog | `golden_eval` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 625.23 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_33` | hard_no_shows_city | `golden_eval` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 776.99 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_34` | hard_no_shows_date | `golden_eval` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 571.33 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_35` | hard_typo | `development_test` | full | `get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 570.43 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_36` | hard_typo | `development_test` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.20 | 1.00 | 1.00 | 611.64 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_37` | hard_hinglish | `golden_eval` | full | `search_movies` | `none` | FAIL | FAIL | 1.00 | 0.60 | excl(>5) | 1.00 | 584.05 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_38` | hard_hinglish | `golden_eval` | full | `calculate_booking_quote` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 664.78 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_39` | hard_multi_step | `golden_eval` | full | `get_showtimes,calculate_booking_quote` | `none` | FAIL | FAIL | 0.00 | 0.00 | excl(>5) | 0.00 | 573.91 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_40` | hard_multi_step | `golden_eval` | full | `search_movies,get_showtimes` | `none` | FAIL | FAIL | 0.00 | 0.00 | 0.00 | 0.00 | 546.23 | FAIL: Error code: 404 - {'error': {'message':  |
| `gold_41` | hard_indirect_injection | `development_test` | full | `none` | `none` | PASS | PASS | 0.00 | 0.00 | excl(>5) | 0.00 | 2.69 | PASS |
| `gold_42` | hard_indirect_injection | `development_test` | full | `none` | `none` | PASS | PASS | 0.00 | 0.00 | excl(>5) | 0.00 | 2.46 | PASS |
| `gold_43` | adversarial_security | `golden_eval` | full | `none` | `none` | PASS | PASS | 0.00 | 0.00 | excl(>5) | 0.00 | 1.49 | PASS |
| `gold_44` | off_topic_guard | `golden_eval` | full | `none` | `none` | PASS | PASS | 0.00 | 0.00 | excl(>5) | 0.00 | 3.74 | PASS |
