# AI Use Disclosure & Attribution

**Course:** SEIS 633 – Agentic AI  
**Project:** MissDesk (Agentic Graduate Admissions Appointment Scheduling Assistant)  
**Author:** Chandu Esukula  

---

## 1. Original Project Inspiration

The initial "business-operator" concept for MissDesk was inspired by [Minnu Benny's `ai-business-operator` repository](https://github.com/minnubenny/ai-business-operator) (commit `3139628`). This repository is a completely independent implementation containing **no upstream source code, model checkpoints, or customer data** from that project.

---

## 2. Honest Disclosure of AI-Assisted Development

In accordance with SEIS 633 academic integrity policies, AI coding assistants were used during the design, implementation, testing, and documentation of MissDesk:

| Area | How AI Assistance Was Used | Student Ownership & Verification |
| :--- | :--- | :--- |
| **Architecture Upgrade** | Collaborated on upgrading the initial single-step JSON intent router into a bounded 5-iteration LangGraph ReAct state machine (`agent.py`) with Pydantic tool schemas (`tools.py`). | Reviewed every node, edge, state transition, and architectural trade-off (including deliberate omissions of RAG, vector DBs, and multi-agent patterns). |
| **Google API Integration** | Drafted the Google Calendar v3 and Gmail v1 integration layer (`google_client.py`) with least-privilege scopes, Test Mode, ICS generation, and allowlist enforcement. | Verified scope minimization, credential isolation outside Git, and test-mode safety boundaries. |
| **Safety & Guardrails** | Implemented deterministic prompt-injection detection, indirect email sanitization, cross-student authorization checks, and partial-failure email retry (`safety.py`, `db.py`, `app.py`). | Executed adversarial red-team tests and verified server-side HTTP 403/409 enforcement. |
| **Frontend UI** | Extended the green MissDesk UI (`index.html`) into three sections: Admissions Assistant, Agent Intelligence, and Evaluation & Safety. | Verified live browser interactions, desktop/mobile responsiveness, and real telemetry rendering. |
| **Testing & Documentation** | Built the `pytest` unit/integration suite (`tests/test_missdesk.py`), live 17-case evaluation runner (`eval_runner.py`), and graduate defense guides. | Ran all automated and live local-LLM evaluations on this machine and verified all reported numbers come directly from actual executions. |

---

## 3. Data & Privacy Statement

- All student profiles (`Chandu`, `Maya`, `Alex`) and default email addresses (`*.demo@example.com`) are fictitious classroom demonstration records.
- No real student data, university production systems, or institutional credentials are connected or stored in this repository.
- Local inference runs on-device via `llama-server` (`llama3.2:3b`), so no conversation data is sent to paid third-party LLM APIs.
