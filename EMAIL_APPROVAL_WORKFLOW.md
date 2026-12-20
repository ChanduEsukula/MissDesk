# AI Email Concierge & Human Approval Workflow — MissDesk

Implemented in `email_concierge.py`, `app.py` (`/api/email/draft`, `PATCH /api/email/draft/{id}`, `POST /api/email/send`), and the Floating Glass Email Composer modal in `frontend/workspace.tsx`.

## 1. Approval & Security Invariants

1. **Never Auto-Sends:** `send_approved_email` is classified in `safety.CONSEQUENTIAL_TOOLS` and blocked from the LLM tool boundary.
2. **Draft-Version Hash Binding:** Every draft computes `draft_version_hash = sha256(to_email | subject | body)[:24]`. Clicking **Send email** submits this exact hash; any modification to recipient, subject, or body invalidates prior approval (HTTP `409`).
3. **Strict Recipient Policy:** Only verified University of St. Thomas departmental inboxes (`contact_directory.VERIFIED_UNIVERSITY_RECIPIENTS`) or demo allowlist addresses are accepted. Arbitrary recipients return HTTP `403` and are audit-logged.
4. **Header Injection Protection:** CR (`\r`), LF (`\n`), and NUL (`\x00`) characters in `To`, `Subject`, or `Reply-To` are rejected (HTTP `400`).
5. **Idempotent Delivery:** Every send binds an `idempotency_key`; duplicate clicks return `idempotent_replay: true` without resending.
6. **Transparent Sender Identity:** Clearly identifies `"MissDesk Assistant on behalf of <Student> (Reply-To: <student_email>)"` — never impersonates the student.
7. **Test Mode Default:** Defaults to `simulated_test_mode` (`MISSDESK_MODE=test`), recording simulated deliveries locally without sending real external emails.

## 2. Real Delivery States

- `ready_for_review` → `sending` → `simulated_test_mode` (Test Mode) or `sent` (Live OAuth Mode) or `failed` (draft preserved for retry/copy).
