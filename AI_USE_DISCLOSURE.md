# AI Use Disclosure & Attribution

**Course:** SEIS 633 – Agentic AI  
**Project:** MissDesk — *An Agentic Graduate Admissions Assistant with Grounded Policy Retrieval and Human-in-the-Loop Scheduling*  
**Author:** Chandu Esukula  

## 1. Original Project Inspiration & Prior Research
- The initial "business-operator" scheduling concept was inspired by [Minnu Benny's `ai-business-operator`](https://github.com/minnubenny/ai-business-operator) (commit `3139628`). This repository contains no upstream code, model checkpoints, or customer data.
- Official University of St. Thomas policy source discovery started from the author's independent policy research website (`https://ust-graduate-nondegree-policy-explorer.resplendentmanatee12.chatgpt.site/`) and was independently re-downloaded and verified against live `stthomas.edu` and `saintpaulseminary.org` documents via `ingest_policies.py`.

## 2. Honest Disclosure of AI-Assisted Development
AI coding assistants were used during architecture refinement, implementation, test authoring, browser verification, and documentation:
- **Backend, RAG & PDF Engineering:** Assisted with `ingest_policies.py`, `rag.py` (FAISS + SQLite FTS5 + RRF + deterministic citation verification), `pdf_export.py` (ReportLab), `tools.py`, `agent.py`, `db.py`, `safety.py`, `google_client.py`, and `app.py`.
- **Frontend UI:** Assisted with upgrading `index.html` into the 4-section green University of St. Thomas portal.
- **Evaluation & Verification:** Assisted with `tests/test_missdesk.py` (14 pytest tests), `eval_runner.py` (32 live cases + RAG ablation), and browser verification. All reported metrics come directly from actual local executions—no test results, citations, or deployments were fabricated.

## 3. Data & Privacy Statement
- Only synthetic student profiles (`Chandu`, `Maya`, `Alex`) and demo emails (`*.demo@example.com`) are used.
- No real student records, university production systems, or OAuth credentials are stored in this repository.
- Official university handbooks are downloaded locally into gitignored `data/policies/` and are not committed to Git.

## University Intelligence, Hierarchical RAG & MCP Upgrade (`feat/university-intelligence-rag-mcp`)

Antigravity (Google DeepMind) assisted with incremental PDF catalog ingestion (`ingest_catalogs.py`), hierarchical parent-child/course/table chunking and cross-encoder reranking (`rag.py`), the read-only University Website MCP server and client (`ust_mcp_server.py`, `mcp_client.py`), the 26-department verified contact directory (`contact_directory.py`), the conversational routing layer (`customer_service.py`), the hash-bound AI Email Concierge and local human escalation workflow (`email_concierge.py`), React UI extensions (`frontend/workspace.tsx`), the 104-scenario evaluation benchmark (`eval_university_100.py`), and Playwright verification. All tests, benchmarks, and live local Llama 3.2 3B conversations were executed locally with synthetic student profiles in Test Mode; no real emails were sent and no external university accounts were modified.

OpenAI Codex assisted with repository review, design research, original SVG and shader authoring, React and TypeScript implementation, API integration, evaluation isolation, documentation and local browser and backend testing. The landing conversation is illustrative. The assistant captures use a local Llama model and disposable demo profiles. Google integrations were simulated. The published academic benchmark files and scoring rules were retained. The UI review identified a partially supported response with inconsistent non-degree enrollment guidance. Independent human review of policy conclusions and implementation remains necessary.
