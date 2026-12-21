"""Consent-Gated Salesforce Admissions Lead Capture for MissDesk.

Responsible & Ethical AI Governance Invariants:
- NEVER auto-creates a CRM lead from an LLM decision.
- Requires explicit student consent (`consent_granted=True`) bound to the deterministic
  SHA-256 hash of `(full_name, email, phone, intended_program, inquiry_topic)`.
- Strictly strips sensitive/unrelated health, clinic, immunization, or Well-Being context
  before populating any CRM lead description.
- Defaults to Salesforce Sandbox / Test Mode (`SF-LEAD-...` recorded locally in SQLite)
  and optionally posts to `/services/data/v60.0/sobjects/Lead` when `TEST_MODE=false`
  and `SALESFORCE_INSTANCE_URL` + `SALESFORCE_ACCESS_TOKEN` are configured.
"""
import hashlib
import os
import re
import sqlite3
import time
import uuid
from typing import Any, Dict, List, Optional

import httpx

import config
import db
import email_concierge

SALESFORCE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS salesforce_leads (
    lead_id TEXT PRIMARY KEY,
    student TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    intended_program TEXT NOT NULL DEFAULT '',
    inquiry_topic TEXT NOT NULL DEFAULT '',
    department_id TEXT NOT NULL DEFAULT 'grad_admissions',
    consent_granted INTEGER NOT NULL DEFAULT 1,
    consent_hash TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'test_sandbox',
    sf_record_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'created_sandbox',
    created_at REAL NOT NULL
);
"""

ETHICAL_CONSENT_NOTICE = (
    "Only the fields shown below (Name, Email, Phone, Intended Program, and Brief Inquiry Topic) "
    "will be shared with University of St. Thomas Admissions solely for admissions follow-up. "
    "Sensitive or unrelated chat history (such as health, immunization, or Well-Being questions) "
    "is automatically excluded. You may opt out at any time."
)


def ensure_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(SALESFORCE_SCHEMA_SQL)


def compute_consent_hash(
    full_name: str,
    email: str,
    phone: str,
    intended_program: str,
    inquiry_topic: str,
) -> str:
    raw = "|".join(
        [
            (full_name or "").strip(),
            (email or "").strip().lower(),
            (phone or "").strip(),
            (intended_program or "").strip(),
            (inquiry_topic or "").strip(),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def sanitize_lead_topic(messages: List[Dict[str, Any]], fallback_program: str = "") -> str:
    """Build a concise admissions inquiry topic while strictly stripping sensitive health/Well-Being context."""
    scoped = email_concierge._filter_messages_after_pivot(messages, department_id="grad_admissions")
    pts: List[str] = []
    for m in scoped:
        if m.get("role") != "user":
            continue
        txt = email_concierge._strip_meta_email_commands(m.get("content", ""))
        if not txt or len(txt) < 4:
            continue
        if email_concierge.HEALTH_SENSITIVE_RE.search(txt):
            continue
        pts.append(txt[:140])
    joined = "; ".join(pts[-3:]) if pts else (f"Interested in {fallback_program}" if fallback_program else "Graduate admissions inquiry")
    # Secondary defensive scrub against any residual health terms
    cleaned = email_concierge.HEALTH_SENSITIVE_RE.sub("", joined)
    return re.sub(r"\s+", " ", cleaned).strip(" ;,.-")[:260] or "Graduate admissions inquiry"


def prepare_lead_preview(
    student: str,
    conversation_id: str,
    intended_program: str = "",
    department_id: str = "grad_admissions",
) -> Dict[str, Any]:
    """Prepare a reviewable, unsubmitted Salesforce Lead preview with SHA-256 consent hash."""
    with db.connect() as conn:
        ensure_tables(conn)
        profile = db.get_student(conn, student)
        conv = db.get_conversation_by_id(conn, conversation_id) if conversation_id else None
        if conv and conv["student"] != student:
            raise PermissionError("Unauthorized: cannot prepare a CRM lead from another student's conversation.")
        messages = db.get_full_conversation_messages(conn, conversation_id, student) if conv else []

    prog = (intended_program or profile.get("program") or "Graduate Admissions").strip()
    topic = sanitize_lead_topic(messages, fallback_program=prog)
    full_name = profile.get("full_name") or student
    email = profile.get("email") or f"{student.lower()}.demo@example.com"
    phone = ""
    chash = compute_consent_hash(full_name, email, phone, prog, topic)
    live_configured = bool(
        (not config.TEST_MODE)
        and os.getenv("SALESFORCE_INSTANCE_URL", "").strip()
        and os.getenv("SALESFORCE_ACCESS_TOKEN", "").strip()
    )
    import contact_directory
    dept_info = contact_directory.get_department(department_id or "grad_admissions") or {}
    return {
        "student": student,
        "conversation_id": conversation_id,
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "intended_program": prog,
        "inquiry_topic": topic,
        "department_id": department_id or "grad_admissions",
        "department_name": dept_info.get("department_name") or "University of St. Thomas Admissions",
        "consent_hash": chash,
        "consent_notice": ETHICAL_CONSENT_NOTICE,
        "mode": "salesforce_live" if live_configured else "salesforce_sandbox_test",
    }


def create_consented_lead(
    student: str,
    conversation_id: str,
    full_name: str,
    email: str,
    phone: str,
    intended_program: str,
    inquiry_topic: str,
    consent_granted: bool,
    consent_hash: str,
    department_id: str = "grad_admissions",
) -> Dict[str, Any]:
    """Create a Salesforce Admissions Lead ONLY after explicit human consent + SHA-256 hash verification."""
    if not consent_granted:
        with db.connect() as conn:
            db.log_audit(
                conn, student, "human_endpoint", "salesforce_consent_missing", "denied", "create_salesforce_lead",
                {"reason": "Explicit consent checkbox is required."},
            )
        raise PermissionError("Explicit student consent is required before sharing details with Admissions.")

    # Defensive scrub of sensitive health terms before hashing/storing
    safe_topic = re.sub(r"\s+", " ", email_concierge.HEALTH_SENSITIVE_RE.sub("", inquiry_topic or "")).strip(" ;,.-")
    if not safe_topic:
        safe_topic = f"Admissions inquiry for {intended_program or 'University of St. Thomas'}"

    expected_hash = compute_consent_hash(full_name, email, phone, intended_program, inquiry_topic)
    if not consent_hash or consent_hash != expected_hash:
        with db.connect() as conn:
            db.log_audit(
                conn, student, "human_endpoint", "salesforce_hash_mismatch", "denied", "create_salesforce_lead",
                {"reason": "Lead fields changed after consent hash was computed."},
            )
        raise ValueError("Lead details changed after review. Please re-confirm consent and submit again.")

    if not email or "@" not in email or any(ch in email for ch in ("\r", "\n", "\x00")):
        raise ValueError("Please provide a valid email address.")

    lead_id = f"SF-LEAD-{uuid.uuid4().hex[:10].upper()}"
    sf_instance = os.getenv("SALESFORCE_INSTANCE_URL", "").strip().rstrip("/")
    sf_token = os.getenv("SALESFORCE_ACCESS_TOKEN", "").strip()
    use_live = (not config.TEST_MODE) and bool(sf_instance and sf_token)

    sf_record_id = lead_id
    mode = "salesforce_sandbox_test"
    status = "created_sandbox"

    if use_live:
        parts = (full_name or student).strip().split(None, 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else "Prospective Student"
        payload = {
            "FirstName": first_name[:40],
            "LastName": last_name[:80],
            "Company": "University of St. Thomas Prospective Student",
            "Email": email.strip(),
            "Phone": phone.strip(),
            "LeadSource": "MissDesk AI Assistant",
            "Description": f"Intended Program: {intended_program}\nInquiry: {safe_topic}\nConsent Hash: {consent_hash}",
        }
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                f"{sf_instance}/services/data/v60.0/sobjects/Lead",
                headers={"Authorization": f"Bearer {sf_token}", "Content-Type": "application/json"},
                json=payload,
            )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Salesforce API returned HTTP {resp.status_code}: {resp.text[:160]}")
        sf_record_id = (resp.json() or {}).get("id") or lead_id
        mode = "salesforce_live"
        status = "created_live"

    now = time.time()
    with db.connect() as conn:
        ensure_tables(conn)
        with conn:
            conn.execute(
                """
                INSERT INTO salesforce_leads (
                    lead_id, student, conversation_id, full_name, email, phone,
                    intended_program, inquiry_topic, department_id,
                    consent_granted, consent_hash, mode, sf_record_id, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
                """,
                (
                    lead_id, student, conversation_id, full_name.strip(), email.strip().lower(),
                    phone.strip(), intended_program.strip(), safe_topic, department_id,
                    consent_hash, mode, sf_record_id, status, now,
                ),
            )
        db.log_audit(
            conn,
            student,
            "human_endpoint",
            "salesforce_lead_created",
            "executed" if use_live else "simulated",
            "create_salesforce_lead",
            {
                "lead_id": lead_id,
                "sf_record_id": sf_record_id,
                "intended_program": intended_program,
                "mode": mode,
                "consent_hash": consent_hash,
            },
        )

    return {
        "lead_id": lead_id,
        "sf_record_id": sf_record_id,
        "student": student,
        "conversation_id": conversation_id,
        "full_name": full_name.strip(),
        "email": email.strip().lower(),
        "phone": phone.strip(),
        "intended_program": intended_program.strip(),
        "inquiry_topic": safe_topic,
        "mode": mode,
        "status": status,
        "consent_hash": consent_hash,
        "message": (
            f"Salesforce Lead created ({sf_record_id}) via Salesforce REST API."
            if use_live
            else f"Salesforce Admissions Lead created in Sandbox/Test Mode ({lead_id}). Consent verified and logged."
        ),
    }


def list_student_leads(student: str, limit: int = 20) -> List[Dict[str, Any]]:
    with db.connect() as conn:
        ensure_tables(conn)
        rows = conn.execute(
            "SELECT * FROM salesforce_leads WHERE student = ? ORDER BY created_at DESC LIMIT ?",
            (student, limit),
        ).fetchall()
    return [dict(r) for r in rows]
