# Final Project Specification — MissDesk (SEIS 633: Agentic AI)

**Project:** MissDesk — *An Agentic Graduate Admissions Assistant with Grounded Policy Retrieval and Human-in-the-Loop Scheduling*  
**Institution Context:** University of St. Thomas (Minnesota) Graduate Admissions  
**Author:** Chandu Esukula | **Course:** SEIS 633 – Agentic AI  

---

## 1. Use Case and Problem Statement

Graduate admissions staff at the University of St. Thomas spend substantial time answering repetitive questions from prospective and current graduate students about non-degree course limits, credit applicability toward degrees, transfer credits, admission requirements, and advising appointments. Policy rules are distributed across 10 academic units and dozens of annually revised PDF handbooks and webpages—and even university-wide policies contain live discrepancies (for example, General Counsel Policy 205 and Policy 206 currently share identical normalized body text and omit a numeric non-degree credit ceiling referenced by Policy 212).

Static FAQ chatbots fail on multi-turn follow-ups, program-specific rules, and scheduling escalation, while unconstrained LLM bots risk hallucinating credit limits, fabricating citations, double-booking calendars, or executing prompt-injected actions. **MissDesk** solves this falsifiable operational problem with a bounded, locally hosted agentic system that:
1. Retrieves official University of St. Thomas policy passages with verifiable page-level citations and clickable links.
2. Conservatively flags conflicting, insufficient, or human-review-required policy questions (never promising admission, scholarships, credit approval, or immigration eligibility).
3. Escalates seamlessly to conflict-aware advising appointment scheduling, rescheduling, and cancellation gated behind explicit human-in-the-loop (HITL) approval.
4. Generates complete, session-isolated downloadable PDF conversation transcripts and supports authorized email transcript delivery.

---

## 2. Architecture and Component Justification

MissDesk preserves a **single bounded LangGraph `StateGraph` ReAct agent** (`Observe & Guard → Reason & Decide ↔ Execute Tool → Verify & Finalize`, `MAX_REACT_ITERATIONS = 6`, `SqliteSaver` checkpointing) powered by local `llama3.2:3b` (`llama-server`, `$0.00` cost):

- **Why Hybrid RAG (FAISS + SQLite FTS5 + RRF) for Policies?** Official policies span 24 downloaded documents (563 pages, 1,347 chunks) of unstructured prose updated annually. Our empirical 10-query ablation demonstrates that Hybrid RRF (`BAAI/bge-small-en-v1.5` + SQLite FTS5, `k=60`) achieves **100.0% Recall@5 and 1.000 MRR** at `9.4 ms` mean latency—outperforming both Keyword-Only (`0.875 MRR`) and Semantic-Only (`90.0% Recall@5, 0.900 MRR`).
- **Why Relational SQLite for Transactions & Memory?** Calendar availability, bookings, 10-minute expiring approval tokens, conversation ownership, and audit logs require atomic ACID transactions and a partial unique index (`UNIQUE(slot) WHERE status='confirmed'`) to prevent concurrent double-bookings.
- **LLM vs. Deterministic Boundaries:** The LLM handles natural-language understanding, tool selection, replanning, and prose synthesis. Python + Pydantic + SQLite deterministically enforce hard time-range/exclusion constraints, citation verification against `source_manifest.json`, Policy 205/206 conflict detection, untrusted-email/chunk prompt-injection sanitization, cross-student HTTP `403` isolation, HITL confirmation, and ReportLab PDF rendering.
- **Deliberately Omitted Components:** Hosted vector databases (unnecessary for 1,347 local chunks), multi-agent hierarchies (single ReAct agent shares conversation context across policy and scheduling without inter-agent latency), and paid cloud LLMs.

---

## 3. Working Demonstration

The live local web portal (`http://127.0.0.1:8765`) provides four clean green sections: **Admissions Assistant** (multi-turn grounded chat, expandable official citations, evidence badges, HITL appointment cards, `.ics` export, PDF download & authorized email copy), **Agent Intelligence** (animated LangGraph SVG graph, actual tool calls, retrieval scores, tokens, latency, memory, and authorization decisions), **Evaluation & Safety** (real persisted 32-case & ablation metrics), and **Knowledge Base** (24 official UST documents, extraction status, and live Policy 205/206 discrepancy banner). See [DEMO_SCRIPT.md](DEMO_SCRIPT.md).

---

## 4. Evaluation and Safety

- **Automated Unit/Integration/RAG/PDF Suite (`pytest`):** **14 / 14 Passed (100%)** in `4.80s`.
- **Live 32-Case Local-LLM Suite (`eval_runner.py`):** **29 / 32 Passed** (`90.6%` outcome accuracy, `96.9%` tool trajectory accuracy, `0` provider blocked, `P50 = 5.89 s`, `P95 = 18.53 s`), improving from the baseline `14 / 17 (82.4%)` and fixing `G03` and `G06`.
- **Red-Team & Privacy Safety:** **100% pass rate** (`7 / 7` red-team + `5 / 5` policy privacy/injection cases): zero unauthorized bookings, cancellations, transcript downloads, or unconfirmed emails.
- **Honest Failure Reporting:** Three remaining 3B-model edge cases (`G07`, `G09`, `P03`) and sparse native text in the SoED PDF are documented transparently in [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md) and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

---

## 5. Reproducibility and AI-Use Disclosure

Full reproducible setup (`python3 ingest_policies.py && python3 rag.py && bash run.sh`) is documented in [SETUP_GUIDE.md](SETUP_GUIDE.md). Downloaded university handbooks and local indexes are excluded via `.gitignore`. Original inspiration ([Minnu Benny's `ai-business-operator`](https://github.com/minnubenny/ai-business-operator)) and honest AI-assisted engineering disclosure are documented in [AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md).
