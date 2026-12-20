# Customer Service Design & Knowledge Routing — MissDesk

MissDesk's conversational layer (`customer_service.py`) transforms the assistant into a warm, plain-English, university-wide student services representative while preserving deterministic evidence grounding and human approval.

## 1. Intelligent Knowledge Routing Policy

| Route | Trigger Examples | Behavior |
| :--- | :--- | :--- |
| `greeting_or_social` | "Hi!", "Thank you!", "I graduated in transportation design." | Responds warmly and acknowledges background **without** triggering document retrieval. |
| `academic_rag` | Degree requirements, course prerequisites, non-degree limits, transfer credits, Policy 205/206/212 | Searches local hierarchical RAG (31 docs, 4,379 chunks) with cross-encoder reranking and claim-level verification. |
| `time_sensitive_live` | Library closing time today, free student events, registration open dates, dining hours, shuttle schedules | Queries official `*.stthomas.edu` webpages live via the read-only MCP server; reports unavailability honestly rather than guessing. |
| `email_draft_request` | "Draft an email, but do not send it.", "Can you contact someone about this?" | Routes to the verified department and opens the Floating Glass Email Composer pre-filled from conversation context (**never auto-sends**). |
| `restricted_individual` | "Check my grades", "my financial aid balance", "my application status" | Refuses fabricated private access and directs the student to the verified specialist office. |
| `source_followup` / `simplify_followup` | "Where did you get that information?", "Can you explain it more simply?" | Lists human-readable citations from the prior turn or condenses verified facts into plain English. |
| `human_escalation` | "Speak with a human advisor about an exception" | Creates an editable local handoff summary with department contact options. |
| `scheduling` | "Book Tuesday afternoon", "Move my appointment to Thursday" | Runs the bounded LangGraph ReAct scheduling loop with human confirmation tokens. |

## 2. Student-Facing Experience Principles

- **Clean citations:** Displays `College of Engineering Graduate Policy Handbook · 2026–2027 · Page 12` instead of raw chunk IDs or retrieval scores.
- **No fabricated claims:** Distinguishes eligibility from guaranteed admission, enrollment limits from degree-credit limits, and course counts from credit counts.
- **Context-aware actions:** Every substantive reply offers natural buttons for **Draft email**, **Schedule appointment**, **Prepare handoff summary**, and **View official sources**.
