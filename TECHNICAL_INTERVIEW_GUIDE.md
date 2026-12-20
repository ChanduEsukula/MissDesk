# Technical Interview Guide — MissDesk Architecture & Engineering Decisions

## 1. Why Single-Orchestrator Agentic RAG Instead of Multi-Agent Swarms?
A single LangGraph orchestrator with specialized deterministic/read-only nodes (`observe_and_guard`, `intent_and_plan`, concurrent `adaptive_retrieval`, bounded `corrective_retrieval`, `evidence_evaluation`, `finalize`) minimizes latency, token overhead, and failure modes while keeping full observability and checkpointing (`SqliteSaver`).

## 2. The Multi-Column PDF Failure (Real Engineering War Story)
In our audit (`S27`), `pymupdf`'s `get_text("text", sort=True)` interleaved two side-by-side columns on page 47 of the Engineering catalog at `y=206`: left-column `SEIS 631 (Prerequisite: SEIS 603)` bled into right-column `SEIS 633 AGENTIC AI (Prerequisite: None)`. Fix: block-coordinate 2-column detection (`extract_page_text_layout_aware`) + a structured SQLite `courses` table (1,031 verified course records) wired directly into `/chat`.

## 3. Adaptive vs. Corrective RAG
- **Adaptive RAG** chooses the right source upfront (SQLite `courses` DB for exact course attributes, Hybrid FAISS+FTS5 for policies, Live MCP for time-sensitive campus info, Contact Directory for office routing).
- **Corrective RAG** checks *after* retrieval whether the retrieved evidence actually answers every requested fact — triggering bounded query rewriting, structured lookup, or automatic live MCP fallback when facts are missing.

## 4. Production Safety & Governance
- **LLM proposes, Python authorizes:** Consequential tools are impossible for the LLM to invoke directly.
- **Draft-version hash binding:** Approval is bound to `sha256(to | subject | body)`; editing invalidates prior approval.
- **MCP SSRF & allowlist hardening:** DNS IP validation, redirect re-validation, authenticated portal blocking, `robots.txt` checks, and indirect prompt-injection sanitization.
