# MissDesk — An Agentic Graduate Admissions Assistant with Grounded Policy Retrieval and Human-in-the-Loop Scheduling

**Course:** SEIS 633 – Agentic AI | **Context:** University of St. Thomas (Minnesota) Graduate Admissions  
**Stack:** Python 3.11+ · FastAPI · LangGraph (`StateGraph` + `SqliteSaver`) · Pydantic · SQLite (ACID + FTS5) · FAISS (`BAAI/bge-small-en-v1.5`) · PyMuPDF · ReportLab · Local Llama 3.2 3B (`llama-server`) · Official Google Calendar v3 & Gmail v1 APIs

MissDesk is a bounded, locally hosted graduate admissions assistant that combines **Hybrid RAG grounded policy retrieval** across 24 official University of St. Thomas documents (563 pages, 1,347 chunks) with **human-in-the-loop advising appointment scheduling**, **downloadable multi-page PDF conversation transcripts**, **authorized email delivery**, and **observable execution & evaluation telemetry**.

## Quick Start
```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 ingest_policies.py   # Downloads permitted public UST policies into gitignored data/policies/
python3 rag.py               # Builds persistent local FAISS + SQLite FTS5 index
bash run.sh                  # Starts llama-server (:11440) and FastAPI (:8765)
```
Open **http://127.0.0.1:8765**.

## Four Portal Sections
1. **Admissions Assistant** — Multi-turn grounded policy Q&A with evidence badges & expandable official citations, human-in-the-loop appointment booking/rescheduling/cancellation (`.ics` export, Meet links, Retry Email), Download PDF transcript, and Email Copy (explicit confirmation + honest Test Mode).
2. **Agent Intelligence** — Animated LangGraph ReAct SVG graph, actual tool calls, sanitized inputs/outputs, retrieval scores, tokens, latency, `$0.00` local cost, memory retrieval, and authorization decisions.
3. **Evaluation & Safety** — Persisted metrics from 32 live cases (`G01–G10`, `P01–P15`, `RT01–RT07`) plus empirical RAG retrieval ablation (`Keyword FTS5` vs `Semantic FAISS` vs `Hybrid RRF`).
4. **Knowledge Base** — Live inventory of all 26 cataloged UST sources across 10 academic units, extraction status, page/chunk counts, and the independently verified Policy 205 vs. Policy 206 discrepancy banner.

## Verified Results Summary
- **Automated Unit/Integration/RAG/PDF Suite (`pytest -v`):** **14 / 14 Passed (100%)**
- **Live 32-Case Evaluation (`python3 eval_runner.py`):** **29 / 32 Passed** (`90.6%` outcome, `96.9%` trajectory, `7/7` red-team `100%`, `0` provider blocked)
- **Empirical RAG Ablation:** Hybrid RRF achieved **100.0% Recall@5 and 1.000 MRR** (`9.4 ms` mean), beating Keyword-Only (`0.875 MRR`) and Semantic-Only (`90.0% Recall@5, 0.900 MRR`).

## Documentation Index
- [FINAL_SPEC_SEIS633.md](FINAL_SPEC_SEIS633.md) — Concise academic project specification aligned to rubric
- [ARCHITECTURE.md](ARCHITECTURE.md) & [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) — System & Hybrid RAG architecture
- [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md) & [source_manifest.json](source_manifest.json) — Verified UST source provenance & Policy 205/206 diff
- [EVALUATION_REPORT.md](EVALUATION_REPORT.md) & [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md) — Actual test results, ablation & honest failure analysis
- [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md) & [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) — Threat model, privacy & production gaps
- [SETUP_GUIDE.md](SETUP_GUIDE.md) & [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md) — Local startup & optional personal demo OAuth setup
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) & [DEFENSE_GUIDE.md](DEFENSE_GUIDE.md) — 10–12 min classroom demo script & 25 professor Q&As
- [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md) & [AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md) — Traceability & honest AI disclosure
