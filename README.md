# MissDesk — University of St. Thomas AI Student Services Assistant

**Course:** SEIS 633 – Agentic AI · University of St. Thomas (Minnesota)  
**Stack:** Python 3.11+ · FastAPI · LangGraph (`StateGraph` + `SqliteSaver`) · Pydantic · SQLite (ACID + FTS5 + 1,031 verified `courses` records) · FAISS (`gemini-embedding-2` primary + `BAAI/bge-small-en-v1.5` local fallback) · Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) · Official `mcp` SDK (`MCPServer` + stdio JSON-RPC client) · PyMuPDF · Tesseract OCR · ReportLab · `gemini-helium` primary LLM + Local Llama 3.2 3B (`llama-server`) fallback · React 19 + TypeScript + Vite · Google Calendar v3 & Gmail v1 APIs (Test Mode default) · Consent-Gated Salesforce CRM Lead Capture (Sandbox default)

![MissDesk Landing Hero](docs/ui/hero.jpg)

---

## Overview

**MissDesk** is an evidence-grounded, agentic student services assistant for the **University of St. Thomas (Minnesota)**. Prospective and current students navigate policies, tuition schedules, application deadlines, course prerequisites, campus housing, student employment, and advising across 10 academic units, 31 official catalogs/handbooks, and 9 `*.stthomas.edu` web subdomains.

MissDesk combines:
- **LLM-First Structured Turn Planning (`LLMTurnPlan`):** Resolves typos (e.g., `"tuituion"`, `"prreqs"`), elliptical follow-ups (`"for ms in ai?"`), and topic pivots (`"actually nvm, tell me about grad housing"`) using per-student `ConversationMemory`, with offline heuristic fallback.
- **4-Source Adaptive Retrieval + 2-Round Corrective Loop:**
  1. **Structured SQLite Course DB:** **1,031** verified course records with layout-aware prerequisite & credit extraction.
  2. **Hierarchical Hybrid RAG:** **31** official UST documents (**1,053** pages, **4,234** child chunks, **3,855** parent chunks) searched via FAISS dense vectors + SQLite FTS5 BM25 + Reciprocal Rank Fusion + Cross-Encoder reranking.
  3. **Read-Only University Website MCP Server:** Cached **9-subdomain `sitemap.xml` index (2,537 official `*.stthomas.edu` URLs)**, dynamic `site:stthomas.edu` fallback, 2-hop internal link-following, live official PDF parsing (`2026-2027-rates.pdf`), strict SSRF/domain/`robots.txt` allowlisting, plus zero-PII U.S. Bureau of Labor Statistics (BLS OOH) career outlook lookup.
  4. **Verified 26-Department Contact Directory & OnceHub Advising:** Prevents hallucinated emails/phones and routes advising to UST's official OnceHub scheduler (`https://go.oncehub.com/USTGraduateAdmissions`).
- **Human-in-the-Loop Action Concierge & Deterministic Governance:** In-place AI email draft revision with **SHA-256 content-hash approval**, optional **Safe Live Gmail Demo Mode** (`DEMO_SAFE_RECIPIENT_EMAIL`), **consent-gated Salesforce Admissions CRM lead capture** (explicit opt-in checkbox + SHA-256 consent hash + health-context scrubbing), **10 isolated synthetic demo profiles** with HTTP `403` ownership checks, and a clean **`out_of_scope` fast-path** (zero RAG/MCP calls on non-university queries).

---

## System Architecture

```mermaid
flowchart LR
    U["Student Message<br/>(10 Isolated Demo Profiles)"] --> G1["Deterministic Input Guardrails<br/>Prompt-Injection · HTTP 403 Scope · Restricted Portals"]
    G1 --> M["Scoped SQLite Memory<br/>(student, conversation_id)"]
    M --> P["LLMTurnPlan (Gemini Helium / Local Fallback)<br/>standalone_query · intent · topic_continuity"]

    P -->|"out_of_scope / memory_only"| FP["Fast-Path Boundary / Recall<br/>(0 RAG · 0 MCP · 0 Dept Noise)"]
    P -->|"draft_revision"| DR["In-Place SQLite Draft Revision<br/>(Fresh SHA-256 Hash · Unsent)"]
    P -->|"academic / campus / career"| R1["Round 1 Adaptive Retrieval"]

    subgraph Tools["4-Source Read-Only Retrieval Layer"]
        T1["SQLite Course DB<br/>(1,031 Courses)"]
        T2["Hierarchical Hybrid RAG<br/>(31 PDFs · FAISS + FTS5 + Rerank)"]
        T3["UST Website MCP Server<br/>(2,537 Sitemap URLs · 9 Subdomains · SSRF Guard)"]
        T4["Verified 26-Office Directory<br/>+ Zero-PII BLS OOH"]
    end

    R1 --> Tools
    Tools --> EV["Evidence Sufficiency &<br/>Claim-Level Grounding"]
    EV -->|"missing_facts (bounded)"| R2["Round 2 Corrective MCP / RAG<br/>(Unvisited Official URLs)"]
    R2 --> EV
    EV --> SYN["Grounded Synthesis + Citations +<br/>Inspectable Reasoning Trace"]

    SYN --> UI["React 19 + TypeScript UI<br/>(Live Telemetry · Citations · Action Bar)"]
    UI -.->|"Explicit Human Click +<br/>SHA-256 Hash"| ACT["Consequential Actions<br/>Gmail Send (Test / Safe Demo) · Salesforce Lead (Sandbox / Live)"]
```

### LLM-Decided vs. Hard-Coded Deterministic Controls

| LLM-Decided (Semantic Reasoning) | Hard-Coded Deterministic (Safety, Math & Governance) |
| :--- | :--- |
| Typo repair & `standalone_query` rewriting (`LLMTurnPlan`) | Direct & indirect prompt-injection blocking (`safety.py`) |
| Intent classification & `topic_continuity` (`continue_narrow` / `clarify_repair` / `pivot`) | SHA-256 content-hash approval gate for email sends (`email_concierge.py`) |
| Corrective query formulation & multi-intent synthesis | SHA-256 explicit-consent gate for Salesforce CRM leads (`salesforce_client.py`) |
| Grounded plain-English explanation & proactive follow-up chips | `"don't send"` / `"don't book"` / `"just send it right now"` hard write blocks |
| In-place email draft tone rewrites (`shorter`, `more_professional`) | Verified 26-office recipient allowlist & MCP SSRF / `*.stthomas.edu` allowlist |
| — | Cross-student HTTP `403` isolation, health-to-housing privacy filter & deterministic tuition math |

---

## Live Application Interface

### Assistant Workspace (Live Telemetry, Citations, 6-Action Bar & Reasoning Drawer)
![MissDesk Assistant Workspace](docs/ui/assistant.jpg)

### Agent Intelligence & Knowledge Base (9-Subdomain Sitemap Index)
| Agent Intelligence | Knowledge Base |
| :---: | :---: |
| ![Agent Intelligence](docs/ui/agent.jpg) | ![Knowledge Base](docs/ui/knowledge.jpg) |

### Evaluation Lab & AI Governance (Defense-in-Depth Guardrail Grid)
| Evaluation Lab | AI Governance |
| :---: | :---: |
| ![Evaluation Lab](docs/ui/evaluation.jpg) | ![AI Governance](docs/ui/governance.jpg) |

---

## Verified Evaluation & Safety Results

All results below are measured directly against the repository in Test Mode (`0` unauthorized emails, bookings, or CRM writes):

| Suite | Command / Script | Result | Highlights |
| :--- | :--- | :---: | :--- |
| **Automated `pytest` Suite** | `pytest -v` | **68 / 68 (100%)** | Grounding contradictions (`14`), integration/RAG/PDF (`14`), university RAG/MCP/email (`10`), final QA/planner/Salesforce/curveballs (`12`), policy scoping (`7`), Agentic RAG/courses (`5`), isolation (`2`), titles (`2`), UI contracts (`2`) |
| **30-Q Multi-Turn Live QA Audit** | `python3 eval_final_30.py` | **30 / 30 (100%)** | 8 isolated student threads + cross-student HTTP `403` isolation PASS, `0` unauthorized sends/bookings |
| **104-Scenario University Benchmark** | `python3 eval_university_100.py` | **86.2% Recall@5** | `84.4%` held-out Recall@5, `0.772` MRR, `12.4 ms` P50 warm Hybrid RRF; `96.2%` knowledge routing; `6/6` safety |
| **8-Curveball Live Demo Stress Test** | `tests/test_final_qa_regressions.py` | **8 / 8 (100%)** | Out-of-scope weather (`0` tools/citations), prompt injection, cross-student snooping (`403`), health→housing pivot scrub, GPA/visa guarantee refusal, fake `SEIS 999` + Canvas/Murphy boundary, typos, UST rankings & library hours honesty |

See [EVALUATION_REPORT.md](EVALUATION_REPORT.md) and [FINAL_SPEC_SEIS633.md](FINAL_SPEC_SEIS633.md) for full breakdowns and honest limitations.

---

## Quick Start & Reproducibility

**Prerequisites:** Python 3.11+, Node.js 22.12+ (with npm), and optional `.env` with `GEMINI_API_KEY` (falls back automatically to local Llama 3.2 3B + `BAAI/bge-small-en-v1.5` when offline).

```bash
# 1. Create virtual environment and install Python dependencies
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt

# 2. (Optional) Configure environment variables from template
cp .env.example .env

# 3. Ingest public University of St. Thomas policies & build local hybrid RAG + SQLite course index
python3 ingest_policies.py
python3 rag.py

# 4. Build the React + TypeScript frontend
cd frontend && npm install && npm run build && cd ..

# 5. Run the automated verification suite (Test Mode — zero external side effects)
KMP_DUPLICATE_LIB_OK=TRUE OMP_NUM_THREADS=1 pytest -v

# 6. Launch MissDesk locally (FastAPI on http://127.0.0.1:8765)
bash run.sh
```

Open **http://127.0.0.1:8765** in your browser.  
To enable **Safe Live Gmail Demo Mode** (sending approved emails strictly to your personal demo inbox) or optional **Salesforce REST API** mode, see [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md) and [.env.example](.env.example).

---

## Repository Structure

```text
MissDesk/
├── app.py                     # FastAPI application, REST APIs, telemetry, email & Salesforce endpoints
├── agent.py                   # LangGraph StateGraph orchestrator, guardrails, reasoning trace & persistence
├── agentic_rag.py             # LLMTurnPlan, memory-first routing, 2-round corrective RAG & synthesis
├── rag.py                     # Hierarchical FAISS + SQLite FTS5 hybrid retrieval, reranking & 1,031-course DB
├── ust_mcp_server.py          # Read-only MCP server (9-subdomain sitemap index, link-following, SSRF guard, BLS)
├── mcp_client.py              # Stdio JSON-RPC MCP client
├── llm_provider.py            # Gemini Helium + Gemini Embedding 2 primary with Llama 3.2 3B fallback & token tracking
├── email_concierge.py         # AI email drafting, in-place revision & SHA-256 approval gate
├── salesforce_client.py       # Consent-gated Salesforce CRM lead capture (Sandbox default + REST API v60.0)
├── customer_service.py        # Fast-path routing (restricted portals, escalations, auto-send blocks)
├── contact_directory.py       # Verified 26-department University of St. Thomas contact directory
├── grounding.py / safety.py   # Claim-level numeric/modality grounding & prompt-injection defenses
├── policy_scope.py / db.py    # Policy scoping, 10 synthetic demo profiles, ACID SQLite state & audit logs
├── frontend/                  # React 19 + TypeScript + Vite SPA (workspace, insights, dashboards, styles)
├── tests/                     # 68 automated pytest tests across 9 test modules
├── data/                      # Evaluation datasets & JSON benchmark artifacts (raw PDFs & indexes gitignored)
└── docs/
    ├── ui/                    # Verified live application screenshots
    ├── architecture/          # Deep-dive RAG, MCP, grounding, email & frontend architecture docs
    ├── evaluation/            # Ablation, reliability, ingestion, cost & customer-experience audit reports
    ├── governance/            # Safety, security, privacy & requirements traceability docs
    └── design/                # Design system, motion, accessibility & UI verification reports
```

---

## Key Submission Documents

- **[FINAL_SPEC_SEIS633.md](FINAL_SPEC_SEIS633.md)** — Complete SEIS 633 Final Project Specification (Problem, Architecture, Evaluation, Reproducibility)
- **[EVALUATION_REPORT.md](EVALUATION_REPORT.md)** — Full benchmark metrics, ablation tables & 8-curveball stress-test results
- **[DEMO_SCRIPT.md](DEMO_SCRIPT.md)** — 10–12 minute live narrated walkthrough
- **[AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md)** — Academic AI-use disclosure
- **[ARCHITECTURE.md](ARCHITECTURE.md)** — Core architecture overview
- **[SETUP_GUIDE.md](SETUP_GUIDE.md)** & **[GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md)** — Local setup & Safe Live Gmail Demo Mode guide
- **[SOURCE_INVENTORY.md](SOURCE_INVENTORY.md)** — Official University of St. Thomas document provenance inventory
- **Deep-Dive Docs:** [docs/architecture/](docs/architecture/) · [docs/evaluation/](docs/evaluation/) · [docs/governance/](docs/governance/) · [docs/design/](docs/design/) · [docs/DEFENSE_GUIDE.md](docs/DEFENSE_GUIDE.md)
