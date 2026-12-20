# AI Governance & Safety Controls — MissDesk

## Core Principle
**The LLM proposes; deterministic Python validates and authorizes.** No retrieved PDF, webpage, email, or student message can override application security boundaries.

## Enforced Controls
1. **Strict Tool Allowlists (`safety.py`):** 20 read-only/proposal tools in `READ_AND_PROPOSE_TOOLS`; 6 consequential write tools (`create_calendar_event`, `send_confirmation_email`, `reschedule_appointment`, `cancel_appointment`, `send_chat_transcript`, `send_approved_email`) strictly blocked from LLM execution.
2. **Human-in-the-Loop Approval:**
   - Appointments require single-use, TTL-bounded approval tokens (`POST /confirm`).
   - Departmental emails require explicit user review and click bound to `draft_version_hash = sha256(to | subject | body)` (`POST /api/email/send`); any edit invalidates prior approval (HTTP `409`).
3. **Recipient & Header Security:** Separate verified `@stthomas.edu` departmental inbox allowlist (`contact_directory.VERIFIED_UNIVERSITY_RECIPIENTS`) + demo allowlist; CR/LF/NUL header injection blocked (HTTP `400`); arbitrary external recipients blocked (HTTP `403`).
4. **MCP Website Security (`ust_mcp_server.py`):** Strict `*.stthomas.edu` / `*.saintpaulseminary.org` allowlist, authenticated portal blocking (`my.stthomas.edu`, `login.*`, `canvas.*`), SSRF private/loopback IP blocking, redirect re-validation, `robots.txt` respect, rate limiting, `512 KB` cap, HTML + indirect prompt-injection sanitization.
5. **Scoped Memory & Cross-Student Isolation:** Conversations, memory (`conversation_memory`), drafts, appointments, and PDFs are strictly scoped by `(student, conversation_id)` with HTTP `403` enforcement.
6. **Data Minimization & Test Mode:** Defaults to `MISSDESK_MODE=test` with synthetic student profiles (`Chandu`, `Maya`, `Alex`) and public UST documents. API keys are never exposed to the browser, logs, or telemetry. No regulatory certification (FERPA/GDPR/SOC 2) is claimed.
