# MissDesk — An Agentic Graduate Admissions Assistant with Grounded Policy Retrieval and Human-in-the-Loop Scheduling

**Course:** SEIS 633 – Agentic AI | **Context:** University of St. Thomas (Minnesota) Graduate Admissions  
**Branch:** `feat/missdesk-premium-experience`
**Stack:** Python 3.11+ · FastAPI · LangGraph (`StateGraph` + `SqliteSaver`) · Pydantic · SQLite (ACID + FTS5) · FAISS (`BAAI/bge-small-en-v1.5`) · PyMuPDF · Tesseract OCR · ReportLab · Local Llama 3.2 3B (`llama-server`) · Official Google Calendar v3 & Gmail v1 APIs

MissDesk combines **Hybrid RAG grounded policy retrieval** with **claim-level deterministic evidence verification** (`grounding.py`) across 24 official University of St. Thomas documents (563 pages, 1,404 chunks), **human-in-the-loop advising appointment scheduling**, **downloadable multi-page PDF conversation transcripts**, and **authorized email delivery**.

## Quick Start

Install Node.js 22.12+ with npm. For an already configured checkout run `bash run.sh`. The first launch builds the React interface. See [frontend architecture](FRONTEND_ARCHITECTURE.md) for local operation and the optional evaluation operator key.

[Design system](DESIGN_SYSTEM.md) · [Motion](MOTION_DESIGN.md) · [UI verification and screenshots](UI_VERIFICATION_REPORT.md) · [Accessibility](ACCESSIBILITY_REPORT.md) · [Performance](FRONTEND_PERFORMANCE.md)

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 ingest_policies.py   # Downloads permitted public UST policies + local Tesseract OCR into gitignored data/policies/
python3 rag.py               # Builds persistent local FAISS + SQLite FTS5 index (1,404 chunks)
bash run.sh                  # Starts llama-server (:11440) and FastAPI (:8765)
```
Open **http://127.0.0.1:8765**.

## Verified Phase 2 Engineering Results
- **Automated `pytest` Suite (`tests/`):** **30 / 30 Passed (100%)** (`14` grounding contradiction tests, `2` conversation isolation & precedence tests, `14` integration/RAG/PDF/recovery tests).
- **50-Question Policy Retrieval Ablation (`benchmark_rag.py`, 43 evaluable queries):** Hybrid RRF achieved **88.4% Hit@5 (`90.5%` held-out), 0.798 MRR, 0.812 nDCG@5** at `9.4 ms` warm P50 latency — outperforming Keyword-Only (`81.4% Hit@5, 0.701 MRR`) and Semantic-Only (`88.4% Hit@5, 0.793 MRR`).
- **3x Repeated Live-Model Reliability (`reliability_runner.py`, 32 cases × 3 runs):** **31 / 32 (96.9%)** across all 3 consecutive runs (`100.0%` tool trajectory accuracy, `10/10` scheduling, `7/7` red-team, `0` intermittent failures, `0` provider blocked).

## Documentation Index
- [FINAL_SPEC_SEIS633.md](FINAL_SPEC_SEIS633.md) — Concise academic specification
- [GROUNDING_VERIFICATION.md](GROUNDING_VERIFICATION.md) — Claim-level numeric, unit, modality & contradiction verification
- [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), [RETRIEVAL_ABLATION.md](RETRIEVAL_ABLATION.md), [RELIABILITY_REPORT.md](RELIABILITY_REPORT.md), [EVALUATION_REPORT.md](EVALUATION_REPORT.md), [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md)
- [ARCHITECTURE.md](ARCHITECTURE.md), [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md), [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md), [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md), [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)
- [SETUP_GUIDE.md](SETUP_GUIDE.md), [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md), [DEMO_SCRIPT.md](DEMO_SCRIPT.md), [DEFENSE_GUIDE.md](DEFENSE_GUIDE.md), [AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md)
