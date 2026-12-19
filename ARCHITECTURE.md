# MissDesk System Architecture

## 1. High-Level Overview

MissDesk is a **bounded single-agent ReAct system** built with **LangGraph**, **Pydantic**, **FastAPI**, **SQLite**, **local Llama 3.2 3B**, and official **Google Calendar & Gmail APIs**.

```mermaid
flowchart LR
    UI["Green Web UI (3 Sections)"] --> API["FastAPI Backend (app.py)"]
    API --> Guard["Observe & Guard (safety.py + db.py)"]
    Guard -->|Blocked| Fin["Finalize & Telemetry"]
    Guard -->|Allowed| Decide["Reason & Decide (Local Llama 3.2 3B)"]
    Decide -->|call_tool| Exec["Execute Tool (Pydantic + Tool Boundary)"]
    Exec -->|Pending Approval| Fin
    Exec -->|Observe Result / Replan| Decide
    Decide -->|respond / max_iter| Fin
    Fin --> DB[("SQLite DB + LangGraph SqliteSaver")]
    UI -->|Explicit Human Confirm| HITL["Server-Side Execution (/confirm, /reschedule, /cancel)"]
    HITL --> GAPI["Google Calendar v3 & Gmail v1 (or Test Mode)"]
    HITL --> DB
```

---

## 2. LLM vs. Deterministic Responsibilities

A core design principle of MissDesk is the strict separation between **probabilistic reasoning (LLM)** and **deterministic enforcement (Python + SQLite)**:

| Responsibility | Owner | Why |
| :--- | :--- | :--- |
| Interpreting natural-language requests, relative dates, exclusions, and paraphrases | **LLM (Llama 3.2 3B)** | Language understanding requires semantic flexibility, not brittle regex tables. |
| Choosing which read-only/proposal tool to invoke next and replanning after observing a conflict | **LLM inside LangGraph ReAct loop** | Enables genuine Observe → Decide → Act → Observe → Replan behavior. |
| Date arithmetic, business-day resolution, timezone (`America/Chicago`), and slot filtering | **Deterministic Python (`tools.py`)** | LLMs frequently miscalculate calendar dates and weekday alignments. |
| Prompt injection blocking, untrusted email sanitization, cross-student authorization, recipient allowlist | **Deterministic Python (`safety.py`)** | Security boundaries must never rely on LLM compliance. |
| Booking, rescheduling, cancelling, and sending confirmation emails | **Deterministic Server Endpoints (`/confirm`, `/api/appointments/*`)** | Enforces human-in-the-loop approval, token expiry, idempotency, and SQLite uniqueness. |
| Preventing double bookings under concurrent requests | **SQLite Partial Unique Index (`idx_visits_active_slot`)** | Database-level `BEGIN IMMEDIATE` + `UNIQUE(slot) WHERE status='confirmed'` is atomic. |

---

## 3. LangGraph State Machine (`agent.py`)

- **State (`AgentState`)**: Tracks student profile, active constraints, conversation history, tool observations, trace steps, pending approval offers, authorization decisions, iteration count (bounded to `MAX_REACT_ITERATIONS = 5`), token usage, and termination reason.
- **Checkpointing**: Uses `langgraph.checkpoint.sqlite.SqliteSaver` keyed by `thread_id = student-<id>` so graph state checkpoints persist across turns.
- **Nodes**:
  1. `observe_and_guard`: Loads student profile, persistent preferences, and recent conversation turns from SQLite; runs direct prompt-injection and cross-student authorization checks.
  2. `reason_and_decide`: Calls local `llama-server` with a strict JSON Schema (`REACT_STEP_SCHEMA`) to select the next tool or compose a final response. Includes duplicate-call prevention and bounded retry.
  3. `execute_tool`: Enforces `safety.is_tool_allowed_for_agent()` (blocking any consequential tool), validates inputs via Pydantic, executes the tool, and records sanitized telemetry.
  4. `finalize`: Persists updated constraints/preferences, conversation turn, `agent_runs` telemetry, and `audit_logs`.
- **Conditional Edges**:
  - `observe_and_guard` → `finalize` (if blocked) or `reason_and_decide`.
  - `reason_and_decide` → `execute_tool` (if `call_tool` and within iteration/retry bounds) or `finalize`.
  - `execute_tool` → `finalize` (human-approval handoff when `propose_appointment` creates offers) or `reason_and_decide` (ReAct observation/replanning loop).

---

## 4. Tool Separation (10 Tools in `tools.py`)

### Agent-Callable Read-Only & Proposal Tools (1–6)
1. `get_student_profile`
2. `read_appointment_email` (sanitizes untrusted email bodies & tracks Gmail `message_id` idempotency)
3. `check_calendar_availability` (merges SQLite + Google Calendar FreeBusy API)
4. `search_alternative_slots` (preserves all exclusions and time bounds during conflict recovery)
5. `get_existing_appointments`
6. `propose_appointment` (issues short-lived 10-minute HITL tokens for `book`, `reschedule`, or `cancel`)

### Consequential Execution Tools (7–10, Server-Side Only After Human Confirmation)
7. `create_calendar_event` (rechecks availability immediately before writing, creates + verifies Google Calendar event, rolls back DB if calendar fails)
8. `send_confirmation_email` (enforces `MISSDESK_ALLOWLIST_EMAILS`, idempotent per visit/action/slot; if email fails, preserves calendar event and marks `email_status='failed'` for isolated retry)
9. `reschedule_appointment` (verifies student ownership, rechecks new slot, updates DB + Google Calendar + email)
10. `cancel_appointment` (verifies student ownership, deletes Google Calendar event, marks visit cancelled, sends notice)

---

## 5. Deliberately Omitted Components (Architectural Trade-Offs)

- **No RAG / Vector Database:** All domain state (student profiles, office hours, appointments, preferences, audit logs) is small, structured, and relational. SQLite provides exact ACID queries and uniqueness guarantees; embedding search would add latency, approximate retrieval errors, and unnecessary infrastructure.
- **No Multi-Agent Architecture:** A single bounded ReAct agent with 6 well-scoped read/proposal tools cleanly handles scheduling, conflict replanning, email reading, and lookup within 1–3 iterations. Splitting into multiple agents would increase local Llama 3B latency, coordination errors, and debugging complexity without improving accuracy.
- **No Paid Cloud LLM or Cloud Hosting:** Running `llama3.2:3b` locally via `llama-server` keeps inference cost at `$0.00`, preserves privacy, and ensures deterministic offline classroom demos.
