# MissDesk System Architecture

MissDesk is a **bounded single-agent ReAct system** built with **LangGraph**, **Pydantic**, **FastAPI**, **SQLite**, **local Hybrid RAG (FAISS + SQLite FTS5 + `BAAI/bge-small-en-v1.5`)**, **ReportLab PDF export**, **local Llama 3.2 3B**, and official **Google Calendar & Gmail APIs**.

```mermaid
flowchart LR
    UI["4-Section Green Web UI (index.html)"] --> API["FastAPI Backend (app.py)"]
    API --> Guard["Observe & Guard (safety.py + db.py)"]
    Guard -->|Blocked| Fin["Finalize & Telemetry"]
    Guard -->|Allowed| Decide["Reason & Decide (Local Llama 3.2 3B)"]
    Decide -->|call_tool| Exec["Execute Tool (10 Read/Propose Tools)"]
    Exec -->|Policy RAG| RAG["Hybrid RAG (FAISS + FTS5 + RRF) + Citation Verifier"]
    RAG --> Fin
    Exec -->|Pending Approval| Fin
    Exec -->|Observe / Replan| Decide
    Decide -->|respond / max_iter| Fin
    Fin --> DB[("SQLite DB + SqliteSaver")]
    UI -->|Human Confirm| HITL["Consequential Endpoints (/confirm, /reschedule, /cancel, /pdf, /email-transcript)"]
    HITL --> PDF["ReportLab In-Memory PDF (pdf_export.py)"]
    HITL --> GAPI["Google Calendar v3 & Gmail v1 (or Test Mode)"]
    HITL --> DB
```

## Key Architectural Principles
1. **RAG for Unstructured Policies, SQL for Relational Transactions:** 24 official University of St. Thomas documents (563 pages → 1,347 chunks) are searched via local Hybrid RRF (`rag.py`); appointments, tokens, sessions, and audit logs use ACID SQLite with atomic partial unique slot enforcement (`db.py`). See [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md).
2. **Strict Tool Separation:** The LLM can invoke 10 read-only/proposal tools (`search_policy_documents`, `compare_program_policies`, `check_source_currency`, `prepare_human_escalation`, `check_calendar_availability`, `search_alternative_slots`, `get_existing_appointments`, `propose_appointment`, `read_appointment_email`, `get_student_profile`), and can **never** directly invoke the 5 consequential execution tools (`create_calendar_event`, `send_confirmation_email`, `reschedule_appointment`, `cancel_appointment`, `send_chat_transcript`).
3. **Deterministic Guardrails & Grounding:** Hard scheduling constraints (`tools.extract_hard_scheduling_constraints`), citation verification against `source_manifest.json`, untrusted-document/email sanitization, cross-student HTTP `403` isolation, and PDF rendering remain 100% deterministic Python. See [SECURITY_AND_PRIVACY.md](SECURITY_AND_PRIVACY.md).
4. **Deliberately Omitted Components:** Hosted vector DBs, multi-agent hierarchies, and paid cloud LLM APIs.
