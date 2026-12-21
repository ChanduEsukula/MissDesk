"""AI Email Concierge & Structured Human Escalation for MissDesk.

Security & Governance invariants:
- Drafts summarize the actual conversation without inventing student facts, private records,
  or exposing hidden agent reasoning.
- Explicit human approval is bound to the exact SHA-256 hash of (recipient, subject, body).
  Editing any field invalidates prior approval.
- Strict recipient validation: only verified University of St. Thomas departmental inboxes
  (contact_directory.VERIFIED_UNIVERSITY_RECIPIENTS) or demo allowlist addresses are permitted.
- Header injection protection blocks CR/LF/NUL in all email headers.
- Idempotency key & state machine prevent duplicate sends.
- Defaults to Test Mode (simulated_test_mode); never sends real emails without live OAuth mode.
- Escalation cases never claim an external university ticket was created.
"""
import hashlib
import json
import re
import sqlite3
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

import config
import contact_directory
import db
import google_client
import llm_provider
import safety

EMAIL_CONCIERGE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS email_drafts (
    draft_id TEXT PRIMARY KEY,
    student TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    department_id TEXT NOT NULL,
    department_name TEXT NOT NULL,
    from_identity TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    to_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    draft_version_hash TEXT NOT NULL,
    tone TEXT NOT NULL DEFAULT 'standard',
    status TEXT NOT NULL DEFAULT 'ready_for_review',
    verified_source_url TEXT NOT NULL DEFAULT '',
    idempotency_key TEXT UNIQUE,
    provider TEXT NOT NULL DEFAULT '',
    message_id TEXT NOT NULL DEFAULT '',
    error_message TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    sent_at REAL
);

CREATE TABLE IF NOT EXISTS escalation_cases (
    case_id TEXT PRIMARY KEY,
    student TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    department_id TEXT NOT NULL,
    department_name TEXT NOT NULL,
    reason TEXT NOT NULL,
    student_question TEXT NOT NULL,
    conversation_context TEXT NOT NULL,
    sources_consulted_json TEXT NOT NULL DEFAULT '[]',
    confirmed_info_json TEXT NOT NULL DEFAULT '[]',
    unresolved_questions_json TEXT NOT NULL DEFAULT '[]',
    recommended_action TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'prepared_local',
    linked_draft_id TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
"""


def ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(EMAIL_CONCIERGE_SCHEMA_SQL)


def compute_draft_hash(to_email: str, subject: str, body: str) -> str:
    raw = f"{(to_email or '').strip().lower()}|{(subject or '').strip()}|{(body or '').strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def validate_email_headers(to_email: str, subject: str, reply_to: str = "") -> Tuple[bool, str]:
    """Reject CR/LF/NUL header injection and malformed recipient/subject fields."""
    for label, val in (("recipient", to_email), ("subject", subject), ("reply_to", reply_to)):
        if val and any(ch in val for ch in ("\r", "\n", "\x00")):
            return False, f"Blocked potential email header injection in {label}."
    if not to_email or "@" not in to_email or len(to_email) > 160:
        return False, "Invalid recipient email address."
    if not subject or not subject.strip() or len(subject.strip()) > 180:
        return False, "Subject must be between 1 and 180 characters."
    return True, "Headers valid."


def validate_authorized_recipient(to_email: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Validate recipient against verified university inboxes OR student demo allowlist."""
    ok_uni, reason_uni, dept = contact_directory.is_verified_university_recipient(to_email)
    if ok_uni:
        return True, reason_uni, dept
    ok_demo, reason_demo = safety.is_recipient_allowlisted(to_email)
    if ok_demo:
        return True, reason_demo, None
    return False, reason_uni, None


def _strip_meta_email_commands(text: str) -> str:
    """Remove chat meta-instructions like 'Please draft an email to them, do not send it.' and leading greetings only."""
    cleaned = re.sub(
        r"^\s*(?:hey+|hi+|hello+|thanks?(?:\s+you)?|ok(?:ay)?|actually\s+nvm|nvm|never\s*mind)[!.,\s]+",
        "",
        text or "",
        flags=re.I,
    )
    cleaned = re.sub(
        r"\b(?:please\s+|pls\s+)?(?:draft|write|compose|prepare)\s+(?:an?\s+)?email(?:\s+pls|\s+please)?(?:\s+to\s+(?:them|the\s+appropriate\s+department))?(?:\s+for\s+me)?[,.]?\s*(?:but\s+)?(?:do\s+not\s+send(?:\s+it)?|don'?t\s+send(?:\s+it)?)?[.!]?",
        "",
        cleaned,
        flags=re.I,
    )
    cleaned = re.sub(r"\b(?:do\s+not\s+send(?:\s+it)?|don'?t\s+send(?:\s+it)?|make\s+it\s+shorter|make\s+it\s+more\s+(?:professional|detailed))\b[.!]?", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(?:can\s+you\s+contact\s+someone\s+about\s+this|can\s+i\s+talk\s+to\s+someone|who\s+should\s+i\s+contact)[.?!]*", "", cleaned, flags=re.I)
    return re.sub(r"\s+", " ", cleaned).strip(" ,.-")


HEALTH_SENSITIVE_RE = re.compile(
    r"\b(?:immunization|vaccine|clinic|well-?being|health\s+services|medical|doctor|counseling\s+center)\b",
    re.I,
)
TOPIC_PIVOT_RE = re.compile(
    r"\b(?:actually\s+nvm|never\s*mind|nvm|forget\s+that|instead\s*,?\s*tell\s+me\s+about|switch\s+to)\b",
    re.I,
)


def _filter_messages_after_pivot(messages: List[Dict[str, Any]], department_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Drop messages from before an explicit topic pivot AND exclude unrelated health context from non-health handoffs."""
    # Find the last explicit topic pivot in user messages
    pivot_idx = 0
    for idx, m in enumerate(messages):
        if m.get("role") == "user" and TOPIC_PIVOT_RE.search(m.get("content", "")):
            pivot_idx = idx
    sliced = messages[pivot_idx:]
    if department_id and department_id != "health_services":
        filtered = []
        for m in sliced:
            content = m.get("content", "")
            if HEALTH_SENSITIVE_RE.search(content):
                continue
            filtered.append(m)
        return filtered
    return sliced


def _summarize_conversation_points(
    messages: List[Dict[str, Any]],
    current_message: str = "",
    department_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract concise, factual user questions and verified sources from active-topic conversation history."""
    scoped_msgs = _filter_messages_after_pivot(messages, department_id=department_id)
    user_msgs = [m["content"].strip() for m in scoped_msgs if m.get("role") == "user" and m.get("content", "").strip()]
    if current_message and current_message.strip() and (not user_msgs or user_msgs[-1] != current_message.strip()):
        user_msgs.append(current_message.strip())
    substantive = []
    for u in user_msgs:
        s = _strip_meta_email_commands(u)
        if s and len(s) >= 6:
            substantive.append(s)
    core_questions = substantive[-4:] if substantive else ["General University of St. Thomas inquiry"]
    sources: List[Dict[str, str]] = []
    seen_urls = set()
    for m in scoped_msgs:
        if m.get("role") != "assistant":
            continue
        meta = m.get("metadata") or {}
        for c in meta.get("citations") or []:
            u = c.get("source_url") or ""
            lbl = c.get("human_label") or c.get("title") or ""
            if u and u not in seen_urls:
                seen_urls.add(u)
                sources.append({"label": lbl, "url": u})
    return {
        "core_questions": core_questions,
        "latest_question": core_questions[-1] if core_questions else "General University of St. Thomas inquiry",
        "sources": sources[:4],
    }


def _compose_email_body(
    student_name: str,
    student_email: str,
    dept_name: str,
    summary: Dict[str, Any],
    tone: str = "standard",
    custom_note: str = "",
) -> Tuple[str, str]:
    """Generate a genuine, concise, contextual inquiry email using the active LLM (with safe fallback)."""
    questions = summary["core_questions"]
    primary_topic = summary["latest_question"]
    tone_desc = {
        "shorter": "very brief and concise (3-4 sentences max)",
        "more_professional": "formal, polished, and respectful",
        "more_detailed": "thorough, clearly bulleting each question and any sources already consulted",
        "standard": "warm, clear, and professional (one short paragraph or 2-3 clean sentences)",
    }.get(tone, "warm, clear, and professional")

    try:
        sys_p = (
            "You are MissDesk's AI Email Concierge for the University of St. Thomas (Minnesota). "
            "Draft a clean, natural email FROM the student TO the specified university department.\n"
            "STRICT RULES:\n"
            "- Output JSON with exactly two string keys: {\"subject\": \"...\", \"body\": \"...\"}.\n"
            "- Summarize ONLY the student's actual question(s) and academic background explicitly provided below.\n"
            "- NEVER include chat instructions like 'Please draft an email' or 'do not send it'.\n"
            "- NEVER invent GPAs, test scores, graduation dates, student IDs, or private records not provided.\n"
            "- Keep the subject line under 75 characters and specific to the student's inquiry.\n"
            f"- Sign off with the student's name ({student_name}) and Reply-To ({student_email}).\n"
            f"- Tone: {tone_desc}."
        )
        src_txt = ", ".join(s["label"] for s in summary["sources"]) if summary["sources"] else "None"
        u_p = (
            f"Department: {dept_name}\n"
            f"Student name: {student_name}\n"
            f"Student reply-to email: {student_email}\n"
            f"Student's inquiry points: {json.dumps(questions)}\n"
            f"Sources already consulted: {src_txt}\n"
            f"Additional student note: {custom_note.strip() or 'None'}\n"
            "Return ONLY valid JSON: {\"subject\": \"...\", \"body\": \"...\"}."
        )
        raw, _, _ = llm_provider.generate_text(system_prompt=sys_p, user_prompt=u_p, max_tokens=320)
        # Extract JSON object cleanly
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            parsed = json.loads(m.group(0))
            subj = re.sub(r"[\r\n]+", " ", str(parsed.get("subject") or "")).strip()[:120]
            body = str(parsed.get("body") or "").strip()
            if subj and body and "do not send" not in body.lower() and "draft an email" not in body.lower():
                return subj, body
    except Exception:
        pass

    # Clean, sanitized fallback (never leaks raw chat meta-instructions)
    words = re.sub(r"\s+", " ", primary_topic).strip(" ?.").split()
    short_topic = " ".join(words[:10])[:70]
    subject = f"Student Inquiry: {short_topic}" if short_topic else f"Inquiry for {dept_name}"
    bullets = "\n".join(f"- {q}" for q in questions)
    body = (
        f"Hello {dept_name} Team,\n\n"
        f"I am reaching out with a question regarding:\n{bullets}\n"
        f"{chr(10) + custom_note.strip() + chr(10) if custom_note.strip() else ''}\n"
        f"Could you please share guidance on the applicable requirements and next steps?\n\n"
        f"Thank you,\n{student_name}\nReply-To: {student_email}"
    )
    return subject, body


def _rewrite_existing_draft(
    current_subject: str,
    current_body: str,
    dept_name: str,
    instruction: str,
    tone: str = "standard",
) -> Tuple[str, str]:
    """Revise an existing draft in place from its current text while preserving recipient, program, and meaning."""
    tone_desc = {
        "shorter": "concise and noticeably shorter (2-3 brief sentences max, keeping all core questions and program name)",
        "more_professional": "formal, polished, and respectful",
        "more_detailed": "clear and slightly more detailed with clean bullet points",
        "standard": "warm, clear, and concise",
    }.get(tone, "warm, clear, and concise")
    try:
        sys_p = (
            "You are MissDesk's AI Email Concierge for the University of St. Thomas (Minnesota). "
            "Revise the EXISTING email draft below according to the student's instruction.\n"
            "STRICT RULES:\n"
            "- Output ONLY valid JSON: {\"subject\": \"...\", \"body\": \"...\"}.\n"
            "- Preserve the exact program name, recipient department, student questions, sign-off, and Reply-To.\n"
            "- Do NOT change the meaning of any question or invent new facts.\n"
            "- Never include chat meta-commands like 'make it shorter' or 'don't send it'.\n"
            f"- Style target: {tone_desc}."
        )
        u_p = (
            f"Department: {dept_name}\n"
            f"Student revision instruction: {instruction}\n"
            f"CURRENT SUBJECT: {current_subject}\n"
            f"CURRENT BODY:\n{current_body}\n\n"
            "Return ONLY valid JSON: {\"subject\": \"...\", \"body\": \"...\"}."
        )
        raw, _, _ = llm_provider.generate_text(system_prompt=sys_p, user_prompt=u_p, max_tokens=280)
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            parsed = json.loads(m.group(0))
            subj = re.sub(r"[\r\n]+", " ", str(parsed.get("subject") or current_subject)).strip()[:120]
            body = str(parsed.get("body") or "").strip()
            if subj and body and body != current_body:
                return subj, body
    except Exception:
        pass
    # Deterministic safe fallback if LLM is unavailable: shorten paragraphs cleanly
    lines = [ln.strip() for ln in current_body.splitlines() if ln.strip()]
    if tone == "shorter" and len(lines) > 4:
        short_body = "\n\n".join([lines[0], lines[1][:220].rstrip(".") + ".", "\n".join(lines[-2:])])
        return current_subject, short_body
    return current_subject, current_body


def get_latest_active_draft(student: str, conversation_id: str) -> Optional[Dict[str, Any]]:
    """Return the latest unsent email draft for this student and conversation (strictly scoped)."""
    with db.connect() as conn:
        ensure_tables(conn)
        row = conn.execute(
            """
            SELECT * FROM email_drafts
            WHERE student = ? AND conversation_id = ?
              AND status NOT IN ('sent', 'simulated_test_mode')
            ORDER BY updated_at DESC LIMIT 1
            """,
            (student, conversation_id),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["department"] = contact_directory.get_department(d["department_id"])
    return d


def revise_email_draft_in_place(
    student: str,
    draft_id: str,
    instruction: str,
    tone: Optional[str] = None,
) -> Dict[str, Any]:
    """Revise an existing unsent draft in place, recompute its SHA-256 hash, and keep it unsent."""
    with db.connect() as conn:
        ensure_tables(conn)
        row = conn.execute("SELECT * FROM email_drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        if not row:
            raise ValueError("Email draft not found.")
        d = dict(row)
        if d["student"] != student:
            raise PermissionError("Unauthorized: cannot revise another student's email draft.")
        if d["status"] in ("sent", "simulated_test_mode"):
            raise ValueError("This email has already been sent and cannot be edited.")

    eff_tone = tone or ("shorter" if re.search(r"\b(?:shorter|brief|concise|condense)\b", instruction, re.I) else d["tone"])
    new_subject, new_body = _rewrite_existing_draft(
        current_subject=d["subject"],
        current_body=d["body"],
        dept_name=d["department_name"],
        instruction=instruction,
        tone=eff_tone,
    )
    return update_email_draft(
        student=student,
        draft_id=draft_id,
        subject=new_subject,
        body=new_body,
        tone=eff_tone,
    )


def create_email_draft(
    student: str,
    conversation_id: str,
    department_id: Optional[str] = None,
    tone: str = "standard",
    custom_note: str = "",
    current_message: str = "",
) -> Dict[str, Any]:
    """Create a reviewable email draft populated from actual conversation context."""
    with db.connect() as conn:
        ensure_tables(conn)
        profile = db.get_student(conn, student)
        conv = db.get_conversation_by_id(conn, conversation_id)
        if conv and conv["student"] != student:
            raise PermissionError("Cannot draft an email from another student's conversation.")
        messages = db.get_full_conversation_messages(conn, conversation_id, student) if conv else []
        summary = _summarize_conversation_points(messages, current_message=current_message, department_id=department_id)

        if department_id:
            dept = contact_directory.get_department(department_id) or contact_directory.DEPARTMENTS_BY_ID["grad_admissions"]
            rationale = f"Selected department: {dept['department_name']}."
        else:
            routed = contact_directory.route_department(
                summary["latest_question"], " ".join(summary["core_questions"])
            )
            dept = routed["department"]
            rationale = routed["rationale"]

        to_email = dept.get("official_email") or ""
        subject, body = _compose_email_body(
            student_name=profile["full_name"],
            student_email=profile["email"],
            dept_name=dept["department_name"],
            summary=summary,
            tone=tone,
            custom_note=custom_note,
        )
        draft_id = f"draft-{uuid.uuid4().hex[:10]}"
        version_hash = compute_draft_hash(to_email, subject, body)
        now = time.time()
        from_identity = (
            f"MissDesk Assistant on behalf of {profile['full_name']} (Reply-To: {profile['email']})"
        )
        status = "ready_for_review" if to_email else "no_public_email_use_contact_page"

        with conn:
            conn.execute(
                """
                INSERT INTO email_drafts (
                    draft_id, student, conversation_id, department_id, department_name,
                    from_identity, reply_to, to_email, subject, body,
                    draft_version_hash, tone, status, verified_source_url,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    draft_id, student, conversation_id, dept["department_id"], dept["department_name"],
                    from_identity, profile["email"], to_email, subject, body,
                    version_hash, tone, status, dept["source_url"], now, now,
                ),
            )
        db.log_audit(
            conn,
            student,
            "email_concierge",
            "email_draft_created",
            "allowed",
            "draft_email",
            {"draft_id": draft_id, "department_id": dept["department_id"], "to_email": to_email, "tone": tone},
        )

    return {
        "draft_id": draft_id,
        "student": student,
        "conversation_id": conversation_id,
        "department": dept,
        "routing_rationale": rationale,
        "from_identity": from_identity,
        "reply_to": profile["email"],
        "to_email": to_email,
        "subject": subject,
        "body": body,
        "draft_version_hash": version_hash,
        "tone": tone,
        "status": status,
        "verified_source_url": dept["source_url"],
        "sources_referenced": summary["sources"],
        "mode": "live" if google_client.google_client.is_live_ready() else "test",
    }


def update_email_draft(
    student: str,
    draft_id: str,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    to_email: Optional[str] = None,
    department_id: Optional[str] = None,
    tone: Optional[str] = None,
) -> Dict[str, Any]:
    """Update a draft, recompute its approval-bound version hash, and validate recipient/headers."""
    with db.connect() as conn:
        ensure_tables(conn)
        row = conn.execute("SELECT * FROM email_drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        if not row:
            raise ValueError("Email draft not found.")
        d = dict(row)
        if d["student"] != student:
            raise PermissionError("Unauthorized: cannot modify another student's email draft.")
        if d["status"] in ("sent", "simulated_test_mode"):
            raise ValueError("This email has already been sent and cannot be edited.")

        new_dept_id = d["department_id"]
        new_dept_name = d["department_name"]
        new_to = d["to_email"]
        new_source_url = d["verified_source_url"]

        if department_id and department_id != d["department_id"]:
            dept = contact_directory.get_department(department_id)
            if not dept:
                raise ValueError(f"Unknown department '{department_id}'.")
            new_dept_id = dept["department_id"]
            new_dept_name = dept["department_name"]
            new_to = dept.get("official_email") or ""
            new_source_url = dept["source_url"]
        elif to_email is not None and to_email.strip() != d["to_email"]:
            ok_rec, rec_reason, matched_dept = validate_authorized_recipient(to_email)
            if not ok_rec:
                db.log_audit(
                    conn, student, "email_concierge", "recipient_blocked", "denied", "update_email_draft",
                    {"draft_id": draft_id, "attempted_to": to_email, "reason": rec_reason},
                )
                raise PermissionError(rec_reason)
            new_to = to_email.strip().lower()
            if matched_dept:
                new_dept_id = matched_dept["department_id"]
                new_dept_name = matched_dept["department_name"]
                new_source_url = matched_dept["source_url"]

        new_tone = tone or d["tone"]
        new_subject = subject if subject is not None else d["subject"]
        new_body = body if body is not None else d["body"]

        if tone and tone != d["tone"] and subject is None and body is None:
            new_subject, new_body = _rewrite_existing_draft(
                current_subject=d["subject"],
                current_body=d["body"],
                dept_name=new_dept_name,
                instruction=f"Rewrite with tone: {tone}",
                tone=tone,
            )

        if new_to:
            hdr_ok, hdr_reason = validate_email_headers(new_to, new_subject, d["reply_to"])
            if not hdr_ok:
                raise ValueError(hdr_reason)

        new_hash = compute_draft_hash(new_to, new_subject, new_body)
        now = time.time()
        with conn:
            conn.execute(
                """
                UPDATE email_drafts
                SET department_id=?, department_name=?, to_email=?, subject=?, body=?,
                    draft_version_hash=?, tone=?, status='ready_for_review',
                    verified_source_url=?, updated_at=?
                WHERE draft_id=?
                """,
                (
                    new_dept_id, new_dept_name, new_to, new_subject, new_body,
                    new_hash, new_tone, new_source_url, now, draft_id,
                ),
            )
        updated = dict(conn.execute("SELECT * FROM email_drafts WHERE draft_id = ?", (draft_id,)).fetchone())
    updated["department"] = contact_directory.get_department(updated["department_id"])
    return updated


def send_approved_email(
    student: str,
    draft_id: str,
    draft_version_hash: str,
    idempotency_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Send an explicitly human-approved email draft with version-hash binding and idempotency."""
    with db.connect() as conn:
        ensure_tables(conn)
        row = conn.execute("SELECT * FROM email_drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        if not row:
            raise ValueError("Email draft not found.")
        d = dict(row)
        if d["student"] != student:
            db.log_audit(
                conn, student, "human_endpoint", "authorization", "denied", "send_approved_email",
                {"reason": "cross_student_email_send", "draft_id": draft_id},
            )
            raise PermissionError("Unauthorized: cannot send another student's email draft.")

        # Idempotent replay check
        if d["status"] in ("sent", "simulated_test_mode") or (
            idempotency_key and d.get("idempotency_key") == idempotency_key
        ):
            return {
                "draft_id": draft_id,
                "status": d["status"],
                "to_email": d["to_email"],
                "subject": d["subject"],
                "message_id": d["message_id"],
                "provider": d["provider"],
                "simulated": d["status"] == "simulated_test_mode",
                "idempotent_replay": True,
                "message": "This email was already sent. Duplicate send prevented.",
            }

        if d["status"] == "sending":
            return {
                "draft_id": draft_id,
                "status": "sending",
                "idempotent_replay": True,
                "message": "Email send is already in progress.",
            }

        # Version-hash binding: reject stale approval if draft was modified after review
        expected_hash = compute_draft_hash(d["to_email"], d["subject"], d["body"])
        if draft_version_hash != expected_hash or draft_version_hash != d["draft_version_hash"]:
            db.log_audit(
                conn, student, "human_endpoint", "stale_approval_rejected", "denied", "send_approved_email",
                {"draft_id": draft_id},
            )
            raise ValueError("Draft was modified after approval. Please review the updated draft and click Send email again.")

        # Header injection + verified recipient validation
        hdr_ok, hdr_reason = validate_email_headers(d["to_email"], d["subject"], d["reply_to"])
        if not hdr_ok:
            raise ValueError(hdr_reason)
        rec_ok, rec_reason, _ = validate_authorized_recipient(d["to_email"])
        if not rec_ok:
            db.log_audit(
                conn, student, "human_endpoint", "recipient_blocked", "denied", "send_approved_email",
                {"draft_id": draft_id, "to_email": d["to_email"], "reason": rec_reason},
            )
            raise PermissionError(rec_reason)

        idem = idempotency_key or f"email-{draft_id}-{expected_hash[:12]}"
        with conn:
            conn.execute(
                "UPDATE email_drafts SET status='sending', idempotency_key=?, updated_at=? WHERE draft_id=?",
                (idem, time.time(), draft_id),
            )

    # Execute delivery via GoogleIntegrationClient (Test Mode by default — never sends real email in dev/test!)
    try:
        if google_client.google_client.simulate_email_failure:
            raise google_client.ProviderError("Email provider temporarily unavailable (simulated failure).")

        use_live_gmail = (not config.TEST_MODE) and google_client.google_client.is_live_ready()
        actual_recipient = d["to_email"]
        actual_subject = d["subject"]
        demo_redirected = False

        if not use_live_gmail:
            msg_id = f"test-inquiry-{uuid.uuid4().hex[:10]}"
            provider = "test_local"
            final_status = "simulated_test_mode"
            google_client.google_client.sent_test_emails.append(
                {
                    "message_id": msg_id,
                    "to": d["to_email"],
                    "reply_to": d["reply_to"],
                    "subject": d["subject"],
                    "body": d["body"],
                    "department": d["department_name"],
                    "sent_at": time.time(),
                    "mode": "test_local",
                }
            )
        else:
            # Authorized live Gmail send (only when TEST_MODE=false + OAuth token present).
            # If DEMO_SAFE_RECIPIENT_EMAIL is set, redirect ONLY to that personal/demo inbox so no real UST office is ever emailed!
            if config.DEMO_SAFE_RECIPIENT_EMAIL:
                actual_recipient = config.DEMO_SAFE_RECIPIENT_EMAIL
                actual_subject = f"[MissDesk Live Demo — Intended Office: {d['to_email']}] {d['subject']}"
                demo_redirected = True
            import base64
            import email.message

            msg = email.message.EmailMessage()
            msg["To"] = actual_recipient
            msg["Reply-To"] = d["reply_to"]
            msg["Subject"] = actual_subject
            msg.set_content(d["body"])
            raw_b64 = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
            svc = google_client.google_client._gmail_service()
            sent = svc.users().messages().send(userId="me", body={"raw": raw_b64}).execute()
            msg_id = sent.get("id", f"gmail-{uuid.uuid4().hex[:8]}")
            provider = "gmail_live_demo_redirect" if demo_redirected else "gmail_live"
            final_status = "sent"

        now = time.time()
        with db.connect() as conn:
            ensure_tables(conn)
            with conn:
                conn.execute(
                    """
                    UPDATE email_drafts
                    SET status=?, provider=?, message_id=?, error_message='', sent_at=?, updated_at=?
                    WHERE draft_id=?
                    """,
                    (final_status, provider, msg_id, now, now, draft_id),
                )
            db.log_audit(
                conn,
                student,
                "human_endpoint",
                "departmental_email_sent",
                "executed",
                "send_approved_email",
                {
                    "draft_id": draft_id,
                    "to_email": d["to_email"],
                    "actual_recipient": actual_recipient,
                    "demo_redirected": demo_redirected,
                    "department": d["department_name"],
                    "status": final_status,
                    "provider": provider,
                    "message_id": msg_id,
                },
            )
        return {
            "draft_id": draft_id,
            "status": final_status,
            "to_email": d["to_email"],
            "actual_recipient": actual_recipient,
            "demo_redirected": demo_redirected,
            "department_name": d["department_name"],
            "subject": d["subject"],
            "message_id": msg_id,
            "provider": provider,
            "simulated": final_status == "simulated_test_mode",
            "idempotent_replay": False,
            "message": (
                f"Email simulated in Test Mode to {d['department_name']} ({d['to_email']}). No live external email was sent."
                if final_status == "simulated_test_mode"
                else (
                    f"Sent via Gmail (ID: {msg_id}) to safe demo inbox ({actual_recipient}) — intended office: {d['to_email']}."
                    if demo_redirected
                    else f"Sent via Gmail (ID: {msg_id}) to {d['department_name']} ({d['to_email']})."
                )
            ),
        }
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        with db.connect() as conn:
            ensure_tables(conn)
            with conn:
                conn.execute(
                    "UPDATE email_drafts SET status='failed', error_message=?, idempotency_key=NULL, updated_at=? WHERE draft_id=?",
                    (err[:300], time.time(), draft_id),
                )
            db.log_audit(
                conn, student, "human_endpoint", "departmental_email_failed", "error", "send_approved_email",
                {"draft_id": draft_id, "error": err[:200]},
            )
        return {
            "draft_id": draft_id,
            "status": "failed",
            "to_email": d["to_email"],
            "error": err,
            "draft_preserved": True,
            "message": "Email could not be sent right now. Your draft has been preserved so you can retry or copy it.",
        }


def list_student_inquiries(student: str, limit: int = 20) -> Dict[str, Any]:
    """Return accurate student inquiry history (email drafts + local escalation cases)."""
    with db.connect() as conn:
        ensure_tables(conn)
        drafts = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM email_drafts WHERE student = ? ORDER BY updated_at DESC LIMIT ?",
                (student, limit),
            ).fetchall()
        ]
        cases = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM escalation_cases WHERE student = ? ORDER BY updated_at DESC LIMIT ?",
                (student, limit),
            ).fetchall()
        ]
    for c in cases:
        c["sources_consulted"] = json.loads(c.pop("sources_consulted_json", "[]") or "[]")
        c["confirmed_info"] = json.loads(c.pop("confirmed_info_json", "[]") or "[]")
        c["unresolved_questions"] = json.loads(c.pop("unresolved_questions_json", "[]") or "[]")
    import salesforce_client
    leads = salesforce_client.list_student_leads(student, limit=limit)
    return {"student": student, "email_drafts": drafts, "escalation_cases": cases, "salesforce_leads": leads}


def create_escalation_case(
    student: str,
    conversation_id: str,
    reason: str = "Student requested human assistance",
    department_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an editable, local human-handoff case summary (never transmits without approval)."""
    with db.connect() as conn:
        ensure_tables(conn)
        conv = db.get_conversation_by_id(conn, conversation_id)
        if conv and conv["student"] != student:
            raise PermissionError("Unauthorized: cannot escalate another student's conversation.")
        messages = db.get_full_conversation_messages(conn, conversation_id, student) if conv else []
        summary = _summarize_conversation_points(messages, department_id=department_id)

        if department_id:
            dept = contact_directory.get_department(department_id) or contact_directory.DEPARTMENTS_BY_ID["grad_admissions"]
        else:
            dept = contact_directory.route_department(
                f"{reason} {summary['latest_question']}", " ".join(summary["core_questions"])
            )["department"]

        scoped_msgs = _filter_messages_after_pivot(messages, department_id=dept["department_id"])
        confirmed = [
            m["content"][:220]
            for m in scoped_msgs
            if m.get("role") == "assistant" and (m.get("metadata") or {}).get("evidence_status") == "source_backed"
        ][-3:]
        unresolved = summary["core_questions"][-3:]
        recommended_action = (
            f"Email {dept['department_name']} ({dept['official_email']})"
            if dept.get("official_email")
            else f"Call {dept['department_name']} at {dept['official_phone']} or visit {dept['official_webpage']}"
        )
        case_id = f"case-{uuid.uuid4().hex[:10]}"
        now = time.time()
        with conn:
            conn.execute(
                """
                INSERT INTO escalation_cases (
                    case_id, student, conversation_id, department_id, department_name,
                    reason, student_question, conversation_context,
                    sources_consulted_json, confirmed_info_json, unresolved_questions_json,
                    recommended_action, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'prepared_local', ?, ?)
                """,
                (
                    case_id,
                    student,
                    conversation_id,
                    dept["department_id"],
                    dept["department_name"],
                    reason,
                    summary["latest_question"],
                    " | ".join(summary["core_questions"]),
                    json.dumps(summary["sources"]),
                    json.dumps(confirmed),
                    json.dumps(unresolved),
                    recommended_action,
                    now,
                    now,
                ),
            )
        db.log_audit(
            conn, student, "human_escalation", "escalation_prepared", "allowed", "prepare_escalation",
            {"case_id": case_id, "department_id": dept["department_id"], "reason": reason[:140]},
        )

    return {
        "case_id": case_id,
        "status": "prepared_local",
        "note": "Saved locally for your review. No university ticket has been created and nothing has been sent.",
        "department": dept,
        "reason": reason,
        "student_question": summary["latest_question"],
        "conversation_context": " | ".join(summary["core_questions"]),
        "sources_consulted": summary["sources"],
        "confirmed_info": confirmed,
        "unresolved_questions": unresolved,
        "recommended_action": recommended_action,
        "options": [
            {"id": "email_department", "label": f"Email {dept['department_name']}", "available": bool(dept.get("official_email"))},
            {"id": "schedule_appointment", "label": "Schedule appointment", "available": True},
            {"id": "call_department", "label": f"Call {dept['official_phone']}", "available": bool(dept.get("official_phone"))},
            {"id": "visit_website", "label": "Visit official website", "url": dept["official_webpage"], "available": True},
            {"id": "copy_summary", "label": "Copy summary", "available": True},
        ],
    }
