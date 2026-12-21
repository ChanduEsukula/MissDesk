# MissDesk — University of St. Thomas AI Student Services Assistant (Hierarchical RAG · Live MCP · AI Email Concierge)

**Course:** SEIS 633 – Agentic AI | **Context:** University of St. Thomas (Minnesota) Student Services  
**Branch:** `feat/gemini-agentic-corrective-rag`  
**Stack:** Python 3.11+ · FastAPI · LangGraph (`StateGraph` + `SqliteSaver`) · Pydantic · SQLite (ACID + FTS5 + 1,031 structured `courses` records) · FAISS (`gemini-embedding-2` primary + `BAAI/bge-small-en-v1.5` local fallback) · Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) · Official `mcp` SDK (`MCPServer` + stdio JSON-RPC client) · PyMuPDF · Tesseract OCR · ReportLab · `gemini-helium` primary LLM + Local Llama 3.2 3B (`llama-server`) fallback · React 19 + TypeScript + Vite · Official Google Calendar v3 & Gmail v1 APIs (Test Mode default)

MissDesk combines **Memory-First Adaptive & Corrective Agentic RAG** (hierarchical parent-child, course-level, and table-aware Hybrid RAG + structured SQLite `courses` DB) with **claim-level evidence verification** across **31 official University of St. Thomas documents (1,053 pages, 4,234 child chunks, 3,855 parent chunks, 1,031 verified SQLite course records)**, a **genuine read-only University Website MCP Server** (9 tools with SSRF & allowlist guards + public BLS OOH labor outlook lookup), a **26-department verified contact directory**, a **human-approved AI Email Concierge** (draft-version SHA-256 hash binding, in-place revision, & idempotency), **structured local human escalation**, and **human-in-the-loop advising appointment scheduling**.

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

## Verified Engineering Results (`feat/gemini-agentic-corrective-rag`)
- **Automated `pytest` Suite (`tests/`):** **62 / 62 Passed (100%)** (`14` grounding contradiction tests, `2` conversation isolation & precedence tests, `14` integration/RAG/PDF/recovery tests, `7` policy scoping tests, `2` UI contract tests, `10` university RAG/MCP/contact/email concierge/escalation tests, `5` Agentic RAG/Gemini Embedding 2/course DB tests, `8` final QA, LLM-planner typo/continuity & dynamic 9-subdomain MCP discovery tests).
- **Final 30-Question End-to-End Conversational QA Audit (`eval_final_30.py`, Test Mode):** **30 / 30 Passed (100.0%)** across 8 isolated student threads (`Chandu`, `Luis`, `Priya`, `Maya`, `Alex`, `Jordan`, `Sam`, `Noor`) + **Cross-Student Isolation PASS** (`0` transient/persistent leaks, `403 Forbidden` on cross-student conversation reads, `0` auto-sent emails, `0` unauthorized bookings).
- **104-Scenario University-Wide Evaluation (`eval_university_100.py`, 65 retrieval-evaluable + 26 routing + 6 safety + 7 abstention):**
  - Hybrid RRF: **86.2% Recall@5 (`84.4%` held-out), 0.772 MRR, `12.4 ms` P50** across 31 docs (1,053 pages, 4,234 child chunks, 1,031 SQLite course records).
  - Hybrid RRF + Cross-Encoder Rerank: **72.3% Recall@1** (+1.5% top-1 precision), **0.772 MRR, `54.3 ms` P50**.
  - Knowledge Routing: **25 / 26 (96.2%)** · Department Routing: **19 / 22 (86.4%)** · Security/Safety Guards: **6 / 6 (100%, 0 unauthorized actions)**.
- **Playwright Browser Verification (Chrome):** Desktop (`1440×900`), Tablet (`768×1024`), and Mobile (`390×844`) — `0` console errors, `0` horizontal overflow, live AI Email Concierge modal + Test Mode send verified end-to-end.

## Documentation Index
- [DOCUMENT_INGESTION_REPORT.md](DOCUMENT_INGESTION_REPORT.md) · [RETRIEVAL_COMPARISON.md](RETRIEVAL_COMPARISON.md) · [MCP_ARCHITECTURE.md](MCP_ARCHITECTURE.md)
- [CUSTOMER_SERVICE_DESIGN.md](CUSTOMER_SERVICE_DESIGN.md) · [CONTACT_DIRECTORY.md](CONTACT_DIRECTORY.md) · [EMAIL_APPROVAL_WORKFLOW.md](EMAIL_APPROVAL_WORKFLOW.md) · [HUMAN_ESCALATION.md](HUMAN_ESCALATION.md)
- [FINAL_SPEC_SEIS633.md](FINAL_SPEC_SEIS633.md) — Concise academic specification
- [GROUNDING_VERIFICATION.md](GROUNDING_VERIFICATION.md) — Claim-level numeric, unit, modality & contradiction verification
- [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), [RETRIEVAL_ABLATION.md](RETRIEVAL_ABLATION.md), [RELIABILITY_REPORT.md](RELIABILITY_REPORT.md), [EVALUATION_REPORT.md](EVALUATION_REPORT.md), [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md)
- [ARCHITECTURE.md](ARCHITECTURE.md), [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md), [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md), [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md), [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)
- [SETUP_GUIDE.md](SETUP_GUIDE.md), [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md), [DEMO_SCRIPT.md](DEMO_SCRIPT.md), [DEFENSE_GUIDE.md](DEFENSE_GUIDE.md), [AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md)
