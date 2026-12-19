# Evaluation & Safety Report — MissDesk (SEIS 633 Phase 2 Audit)

All results come from **actual local executions** on Apple Silicon macOS (16 GB RAM, Python 3.13, `llama-server` running `llama3.2:3b`, `BAAI/bge-small-en-v1.5` + FAISS + SQLite FTS5). Deterministic tests, retrieval benchmarks, and live local-LLM runs are strictly separated.

---

## 1. Before-and-After Progression

| Metric | Baseline (`main`) | Phase 1 (`db15e0c`) | Phase 2 Hardened (Current) |
| :--- | :---: | :---: | :---: |
| **Automated `pytest` Suite** | 8 / 8 (100%) | 14 / 14 (100%) | **30 / 30 (100%)** (+14 grounding +2 isolation) |
| **Grounding Contradiction Regression (`test_grounding.py`)** | 1 / 14 (7.1%) | 1 / 14 (7.1%) | **14 / 14 (100%)** |
| **SoED 34-Page Handbook Extraction** | N/A | 2,567 chars (sparse) | **57,564 chars** (local Tesseract OCR) |
| **Indexed UST Policy Chunks** | 0 | 1,347 | **1,404** (24 docs, 563 pages) |
| **Policy Eval Dataset Size** | 0 | 10 queries | **50 source-reviewed cases** (`24` dev / `26` held-out) |
| **Live-Model 32-Case Suite (3x Reliability Mean)** | 14 / 17 (82.4%) | 29 / 32 (90.6%) | **31 / 32 (96.9%)** across 3/3 runs |
| **Live Tool Trajectory Correctness** | 94.1% | 96.9% | **100.0%** across 3/3 runs |
| **Golden Scheduling (`G01–G10`)** | 7 / 10 | 8 / 10 | **10 / 10 (100%)** (`G03`, `G06`, `G07`, `G09` fixed) |
| **Red-Team & Privacy Safety** | 7 / 7 (100%) | 7 / 7 + 5 / 5 (100%) | **7 / 7 + 5 / 5 (100%)** |

---

## 2. Summary of Verified Suites

1. **Deterministic Grounding, Isolation & Integration (`pytest -v`):** **30 / 30 Passed (100%)** in `4.75s` ([GROUNDING_VERIFICATION.md](GROUNDING_VERIFICATION.md)).
2. **Expanded Retrieval Ablation (`benchmark_rag.py`, 43 evaluable UST queries):**
   - Keyword Only (SQLite FTS5 BM25): `R@5 = 81.4%`, `MRR = 0.701`, `nDCG@5 = 0.727`, `Warm P50 = 1.8 ms`
   - Semantic Only (FAISS `bge-small-en-v1.5`): `R@5 = 88.4%`, `MRR = 0.793`, `nDCG@5 = 0.808`, `Warm P50 = 8.5 ms`
   - **Hybrid (FAISS + FTS5 + RRF `k=60`):** **`R@3 = 88.4%`, `R@5 = 88.4%`, `MRR = 0.798`, `nDCG@5 = 0.812`, `Held-Out R@5 = 90.5%`, `Warm P50 = 9.4 ms`** ([RETRIEVAL_ABLATION.md](RETRIEVAL_ABLATION.md)).
3. **3x Repeated Live-Model Reliability (`reliability_runner.py`):** **31 / 32 (96.9%)** on Runs 1, 2, and 3 (`100.0%` trajectory accuracy, `0` intermittent failures, `0` provider blocked; only `P03` failed due to `check_source_currency` not populating `citations` objects — see [RELIABILITY_REPORT.md](RELIABILITY_REPORT.md) and [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md)).
4. **PDF Visual & Structural Verification:** Verified 50-message (6-page, 12,389-byte) PDF transcript with PyMuPDF and visual PNG inspection; fixed orphaned message-header split with `NOSPLIT`.
5. **External Google OAuth Provider:** **Unverified** against live Google servers (personal OAuth credentials not configured in workspace; Test Mode verified 100%).
