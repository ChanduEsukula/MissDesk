# Final Project Specification — MissDesk (SEIS 633: Agentic AI)

## 1. Use Case & Problem Definition (Falsifiable Scope)

**Problem:** Prospective graduate students frequently email or message admissions offices with fragmented, multi-turn scheduling constraints (*"Can I meet someone next week?"*, *"After lunch"*, *"Anything except Wednesday"*, *"I work until 2"*, *"Actually, make it Thursday"*). Manual back-and-forth creates delays, double-bookings, and missed constraints, while unconstrained LLM bots risk hallucinating open slots, leaking other students' schedules, or sending unauthorized emails.

**Falsifiable Objective:** Build **MissDesk**, a bounded graduate admissions appointment scheduling assistant that:
1. Interprets natural-language scheduling constraints across multi-turn conversations and labeled incoming emails.
2. Uses a LangGraph ReAct loop (`Observe → Decide → Select Tool → Execute Tool → Observe Result → Replan or Finish`, max 5 iterations) powered by local Llama 3.2 3B to check real availability, detect conflicts, and autonomously search constraint-preserving alternatives.
3. Enforces a strict human-in-the-loop (HITL) and server-side authorization boundary so **zero** bookings, reschedules, cancellations, or outbound emails can execute without explicit student confirmation.
4. Persists memory, appointments, and audit logs in SQLite, integrates with official Google Calendar v3 and Gmail v1 APIs (with a safe default Test Mode and allowlisted demo recipients), and exposes observable telemetry and real evaluation metrics in a 3-section UI.

---

## 2. Alignment with SEIS 633 Grading Rubric

| Rubric Criterion | Points | How MissDesk Satisfies It |
| :--- | :---: | :--- |
| **Use Case & Problem Definition** | 15 | Narrow, real, falsifiable graduate admissions scheduling problem with measurable outcome & trajectory criteria. |
| **Architecture & Component Justification** | 20 | LangGraph ReAct graph, Pydantic tools, SQLite ACID/uniqueness, deterministic safety layer, and explicit justification for omitting RAG, vector DBs, and multi-agent systems (`ARCHITECTURE.md`). |
| **Working Demonstration** | 25 | Live local Llama 3.2 3B + FastAPI + 3-section green UI demonstrating multi-turn scheduling, conflict replanning, HITL booking, `.ics` export, reschedule/cancel, and real-time Agent Intelligence trace (`SEVEN_MINUTE_DEMO.md`). |
| **Evaluation & Safety** | 15 | 10 golden cases + 7 domain-specific red-team & recovery cases scored on both outcome and tool trajectory, separating `passed`, `behavioral_failure`, `provider_blocked`, and `unverified` (`EVALUATION_REPORT.md`). |
| **Documentation & Communication** | 5 | Complete runnable code + 8 focused markdown documents including honest AI disclosure (`AI_USE_DISCLOSURE.md`) and 20-Q&A defense guide (`BEGINNER_DEFENSE_GUIDE.md`). |

---

## 3. Core Technical Requirements Checklist

- **Genuine Agentic Loop:** LangGraph `StateGraph` with conditional edges, `SqliteSaver` checkpointing, max 5 iterations, bounded retries, explicit termination reasons.
- **10 Pydantic-Validated Tools:** 6 read/propose tools (`get_student_profile`, `read_appointment_email`, `check_calendar_availability`, `search_alternative_slots`, `get_existing_appointments`, `propose_appointment`) strictly separated from 4 consequential execution tools (`create_calendar_event`, `send_confirmation_email`, `reschedule_appointment`, `cancel_appointment`).
- **Real Google APIs:** Official `google-api-python-client` integration for Google Calendar FreeBusy/Events (Meet link + post-creation verification + `.ics` download) and Gmail label reading/drafting/sending (message-ID idempotency + allowlist), with safe default Test Mode.
- **Memory & Safety:** Short-term conversation history, persistent student preferences, HITL approval with 10-minute expiry, idempotent confirmation tokens, SQLite partial unique index (`WHERE status='confirmed'`), cross-student 403 protection, direct & indirect email prompt-injection defenses, partial transaction recovery (calendar preserved + isolated email retry), and immutable audit logging.
- **3-Section Green UI:** Admissions Assistant, Agent Intelligence (animated LangGraph execution graph + observable trace, tokens, latency, cost, memory, auth decisions), and Evaluation & Safety (live persisted metrics).
