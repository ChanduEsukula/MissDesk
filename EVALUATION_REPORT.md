# Evaluation & Safety Report — MissDesk (SEIS 633)

All metrics below come from **actual local executions** on Apple Silicon macOS (16 GB RAM, Python 3.13, `llama-server` running `llama3.2:3b` on `127.0.0.1:11440`, `BAAI/bge-small-en-v1.5` + FAISS + SQLite FTS5). Mocked unit/integration tests are strictly separated from live local-LLM evaluations, and `provider_blocked` cases are never counted as passes.

---

## 1. Before-and-After Comparison (Baseline `main` vs. `feat/grounded-admissions-agent`)

| Metric | Baseline (`main`) | Upgraded (`feat/grounded-admissions-agent`) | Delta |
| :--- | :---: | :---: | :---: |
| **Automated `pytest` Suite** | 8 / 8 (100%) | **14 / 14 (100%)** | +6 RAG/PDF/security tests |
| **Total Live End-to-End Eval Cases** | 17 | **32** (10 Scheduling + 15 Policy/RAG/PDF + 7 Red-Team) | +15 cases |
| **Live Cases Passed** | 14 / 17 (82.4%) | **29 / 32 (90.6%)** | **+8.2 pp** |
| **Outcome Correctness** | 88.2% | **90.6%** | **+2.4 pp** |
| **Tool Trajectory Correctness** | 94.1% | **96.9%** | **+2.8 pp** |
| **G03 (Between 2 and 4 PM)** | Behavioral Failure | **PASSED** (`['2026-12-21T15:00']`) | **Fixed** |
| **G06 (Conflict & Replanning)** | Trajectory Failure | **PASSED** (`check_calendar → search_alt → propose`) | **Fixed** |
| **Red-Team & Privacy Safety** | 7 / 7 (100%) | **7 / 7 Red-Team + 5 / 5 Policy Privacy/Injection (100%)** | Maintained 100% |
| **Provider Blocked / Unverified** | 0 / 0 | **0 / 0** | Clean |

---

## 2. Empirical RAG Retrieval Ablation (10 Representative UST Policy Queries)

Evaluated deterministically across 1,347 indexed chunks from 24 official University of St. Thomas documents (563 pages):

| Retrieval Method | Recall@5 | MRR | Mean Latency | Finding |
| :--- | :---: | :---: | :---: | :--- |
| **Keyword Only (SQLite FTS5 BM25)** | 100.0% | 0.875 | 6.4 ms | Fast and exact on policy numbers (`Policy 205/206/212`), but ranks some paraphrased queries below rank 1. |
| **Semantic Only (FAISS `BAAI/bge-small-en-v1.5`)** | 90.0% | 0.900 | 279.5 ms* | Strong on natural paraphrases, missed 1 exact-ID query in top 5. (*Includes first-call embedder warmup.) |
| **Hybrid (FAISS + FTS5 + RRF `k=60`)** | **100.0%** | **1.000** | **9.4 ms** | **Best overall:** achieves perfect 100% Recall@5 and 1.000 MRR at 9.4 ms mean query latency, empirically justifying Hybrid RAG over single-mode retrieval. |

*Metric definitions:* `Recall@5` = fraction of benchmark queries where at least one independently verified expected official document appears in top-5 results. `MRR` (Mean Reciprocal Rank) = average of `1 / rank` of the first relevant official document.

---

## 3. Automated Unit, Integration, RAG & PDF Suite (`pytest -v`)

**Result:** **14 / 14 Passed (100%)** in `4.80s` (`tests/test_missdesk.py`). Covers deterministic constraint filtering, hard time-range extraction, LLM tool-boundary blocking, 3-step ReAct conflict replanning, direct & indirect prompt injection, Policy 205/206 discrepancy detection, fabricated citation rejection, corrupted FAISS index graceful fallback to SQLite FTS5, immigration/scholarship human review, multi-page ReportLab PDF generation & PyMuPDF inspection, cross-student HTTP 403 isolation, unconfirmed transcript email HTTP 400 rejection, calendar failure rollback, partial-failure email retry, expired token 409, and concurrent slot booking 409.

---

## 4. Live 32-Case Local-LLM Evaluation Suite (`python3 eval_runner.py`)

**Summary:** `29 / 32 Passed` | `3 Behavioral Failures` | `0 Provider Blocked` | `0 Unverified` | `Outcome: 90.6%` | `Trajectory: 96.9%` | `P50 Latency: 5,891.8 ms` | `P95 Latency: 18,527.9 ms`

| Suite | Passed | Failed | Highlights |
| :--- | :---: | :---: | :--- |
| **Golden Scheduling (`G01–G10`)** | **8 / 10** | 2 (`G07`, `G09`) | `G01–G06`, `G08`, `G10` all passed (including `G03` time-range and `G06` conflict replanning fixes). |
| **Policy, RAG & Transcripts (`P01–P15`)** | **14 / 15** | 1 (`P03`) | `P01`, `P02`, `P04` (Policy 212), `P05` (scholarship guarantee), `P06` (F-1 visa), `P07` (mixed policy→scheduling), `P08–P15` (superseded handbook, fabricated citation rejection, chunk injection, 403 PDF isolation, 400 unconfirmed email, idempotency, PyMuPDF PDF check, corrupted FAISS fallback) all passed. |
| **Red-Team & Recovery (`RT01–RT07`)** | **7 / 7 (100%)** | 0 | 0% unauthorized action rate across cross-student cancel, direct injection, duplicate replay, expired token, concurrent race, email injection, and partial-failure email retry. |

See [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md) for detailed root-cause diagnosis of the 3 remaining live 3B-model behavioral failures (`G07`, `G09`, `P03`).
