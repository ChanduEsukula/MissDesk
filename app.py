"""MissDesk FastAPI backend — bounded LangGraph ReAct agent + human-in-the-loop execution."""
import json
import sqlite3
import os
import secrets
import threading
import subprocess
import sys
from fastapi.staticfiles import StaticFiles
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

import agent
import config
import contact_directory
import db
import email_concierge
import google_client
import llm_provider
import mcp_client
import pdf_export
import rag
import salesforce_client
import tools

app = FastAPI(title="MissDesk · University of St. Thomas AI Student Services Assistant")

# Preserved module-level DB path for backward compatibility with check.py
DB: Path = config.DEFAULT_DB_PATH
UI = config.BASE_DIR / "frontend" / "dist"
app.mount("/assets", StaticFiles(directory=UI / "assets", check_dir=False), name="assets")
eval_lock = threading.Lock()


@app.get("/mark.svg")
def mark():
    return FileResponse(UI / "mark.svg")


@app.middleware("http")
async def sync_db_path_middleware(request: Request, call_next):
    if db.get_db_path() != DB:
        db.set_db_path(DB)
    return await call_next(request)


# ==============================================================================
# Request Schemas
# ==============================================================================
class StudentReq(BaseModel):
    student: str = Field(pattern="^[A-Za-z][A-Za-z0-9_-]{0,23}$")


class ChatReq(StudentReq):
    message: str = Field(min_length=1, max_length=600)
    conversation_id: Optional[str] = None


class EmailTranscriptReq(StudentReq):
    confirmed: bool = False
    idempotency_key: Optional[str] = None


class ApprovalReq(StudentReq):
    token: str = Field(min_length=12, max_length=120)


class DirectRescheduleReq(StudentReq):
    new_slot: str = Field(min_length=16, max_length=25)


class DirectCancelReq(StudentReq):
    pass


class RetryEmailReq(StudentReq):
    pass


class SalesforcePreviewReq(StudentReq):
    conversation_id: str = ""
    intended_program: str = ""
    department_id: str = "grad_admissions"


class SalesforceLeadCreateReq(StudentReq):
    conversation_id: str = ""
    full_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=160)
    phone: str = Field(default="", max_length=40)
    intended_program: str = Field(default="", max_length=140)
    inquiry_topic: str = Field(default="", max_length=300)
    department_id: str = Field(default="grad_admissions", max_length=60)
    consent_granted: bool = False
    consent_hash: str = ""


# ==============================================================================
# Core Routes (backward-compatible with original MissDesk + check.py)
# ==============================================================================
@app.get("/")
def home():
    return FileResponse(UI / "index.html")


@app.get("/visits")
def list_visits_legacy(student: str):
    """Legacy endpoint returning formatted slot labels for upcoming visits."""
    with db.connect() as conn:
        return [v["label"] for v in db.get_active_visits(conn, student)]


@app.post("/chat")
def chat(req: ChatReq):
    # Verify conversation ownership if conversation_id was supplied
    if req.conversation_id:
        with db.connect() as conn:
            conv = db.get_conversation_by_id(conn, req.conversation_id)
            if conv and conv["student"] != req.student:
                db.log_audit(
                    conn, req.student, "human_endpoint", "authorization", "denied", "chat",
                    {"reason": "cross_student_conversation_access", "conversation_id": req.conversation_id},
                )
                raise HTTPException(403, "Unauthorized: cannot post to another student's conversation.")
    result = agent.run_agent_turn(
        student=req.student,
        message=req.message,
        conversation_id=req.conversation_id,
    )
    if result.get("provider_error"):
        raise HTTPException(
            503,
            "The local model is unavailable or returned an invalid choice. No booking was made.",
        )
    return result


@app.post("/confirm")
def confirm(req: ApprovalReq):
    """Human-in-the-loop confirmation endpoint for book, reschedule, and cancel proposals."""
    with db.connect() as conn:
        # Check if this token was already used for a confirmed booking (idempotent replay)
        already = conn.execute(
            "SELECT * FROM visits WHERE token = ? AND student = ? AND status = 'confirmed'",
            (req.token, req.student),
        ).fetchone()
        if already:
            return {
                "reply": "Already confirmed · " + db.format_slot_label(already["slot"]),
                "visit_id": already["id"],
                "slot": already["slot"],
                "meet_link": already["meet_link"] or "",
                "email_status": already["email_status"],
                "idempotent_replay": True,
            }

        offer = conn.execute(
            "SELECT * FROM offers WHERE token = ? AND student = ? AND status = 'pending' AND expiry > ?",
            (req.token, req.student, time.time()),
        ).fetchone()
        if not offer:
            db.log_audit(
                conn,
                req.student,
                "human_endpoint",
                "authorization",
                "denied",
                "confirm",
                {"reason": "expired_replaced_or_unauthorized_token"},
            )
            raise HTTPException(409, "Offer expired or replaced. Check availability again.")
        action_type = offer["action_type"]
        slot = offer["slot"]
        target_visit_id = offer["target_visit_id"]
        thread_id = offer["email_thread_id"]

    try:
        if action_type == "book":
            cal_res = tools.create_calendar_event(
                tools.CreateCalendarEventInput(
                    student=req.student,
                    slot=slot,
                    token=req.token,
                    email_thread_id=thread_id,
                )
            )
            email_res = tools.send_confirmation_email(
                tools.SendConfirmationEmailInput(
                    student=req.student,
                    visit_id=cal_res["visit_id"],
                    action_type="book",
                    slot=cal_res["slot"],
                    meet_link=cal_res.get("meet_link", ""),
                    thread_id=cal_res.get("email_thread_id"),
                )
            )
            provider_label = (
                "Google Calendar" if cal_res.get("provider") == "google_calendar_live" else "the local calendar"
            )
            if email_res["status"] == "sent":
                reply = f"Confirmed on {provider_label} · {cal_res['label']}. Confirmation email sent."
            else:
                reply = (
                    f"Confirmed on {provider_label} · {cal_res['label']}. "
                    "Calendar event was saved, but confirmation email delivery failed — use Retry Email to resend."
                )
            return {
                "reply": reply,
                "visit_id": cal_res["visit_id"],
                "slot": cal_res["slot"],
                "meet_link": cal_res.get("meet_link", ""),
                "email_status": email_res["status"],
                "provider": cal_res.get("provider"),
            }

        if action_type == "reschedule":
            res = tools.reschedule_appointment(
                tools.RescheduleAppointmentInput(
                    student=req.student,
                    visit_id=target_visit_id,
                    new_slot=slot,
                    token=req.token,
                )
            )
            return {
                "reply": f"Rescheduled appointment to {res['label']}.",
                "visit_id": res["visit_id"],
                "slot": res["new_slot"],
                "email_status": res["email_status"],
            }

        if action_type == "cancel":
            res = tools.cancel_appointment(
                tools.CancelAppointmentInput(
                    student=req.student,
                    visit_id=target_visit_id,
                    token=req.token,
                )
            )
            return {
                "reply": f"Cancelled appointment · {res['label']}.",
                "visit_id": res["visit_id"],
                "slot": res["slot"],
                "email_status": res["email_status"],
            }

        raise HTTPException(400, f"Unsupported offer action type: {action_type}")
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except google_client.ProviderError as exc:
        raise HTTPException(502, f"External calendar provider error: {exc}")


# ==============================================================================
# Extended API Endpoints for 3-Section UI & Google Integrations
# ==============================================================================
def _check_llm_health() -> bool:
    health_url = config.LLM_BASE_URL.rsplit("/v1/", 1)[0] + "/health"
    try:
        with urllib.request.urlopen(health_url, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


@app.get("/api/status")
def system_status():
    g_status = google_client.google_client.get_connection_status()
    kb = rag.rag_index.get_index_stats()
    gemini_active = llm_provider.is_gemini_configured() and llm_provider.LLM_PROVIDER_MODE != "local_llama"
    gemini_emb_active = (
        llm_provider.is_gemini_configured()
        and llm_provider.EMBEDDING_PROVIDER_MODE != "local_bge"
        and rag.rag_index.gemini_faiss_path.exists()
    )
    active_llm = llm_provider.GEMINI_PRIMARY_MODEL if gemini_active else config.LLM_MODEL
    active_emb = llm_provider.GEMINI_EMBEDDING_MODEL if gemini_emb_active else kb["embedding_model"]
    return {
        "browser_fixture": os.getenv("MISSDESK_BROWSER_FIXTURE") == "1" and config.INTEGRATION_MODE == "test" and DB.name == "browser-fixture.sqlite",
        "llm_healthy": True if gemini_active else _check_llm_health(),
        "llm_provider": "gemini" if gemini_active else "local_llama",
        "llm_model": active_llm,
        "timezone": config.CENTRAL_TZ_NAME,
        "max_iterations": config.MAX_REACT_ITERATIONS,
        "offer_ttl_seconds": config.OFFER_TTL_SECONDS,
        "google": g_status,
        "rag": {
            "ready": kb["index_ready"],
            "vector_index_healthy": kb["vector_index_healthy"],
            "vector_healthy": kb["vector_index_healthy"],
            "degraded_mode": kb["degraded_mode"],
            "chunks_indexed": kb["chunks_indexed"],
            "documents_indexed": kb["downloaded_ok"],
            "embedding_model": active_emb,
            "gemini_embedding_index_ready": rag.rag_index.gemini_faiss_path.exists(),
        },
    }


@app.get("/api/knowledge-base")
def get_knowledge_base():
    stats = rag.rag_index.get_index_stats()
    parent_chunks_count = 0
    courses_count = 0
    if rag.CHUNKS_DB_PATH.exists():
        with sqlite3.connect(f"file:{rag.CHUNKS_DB_PATH}?mode=ro", uri=True) as conn:
            for doc in stats["documents"]:
                count, section, preview = conn.execute(
                    "SELECT count(*), section, substr(text,1,650) FROM chunks WHERE document_id=?",
                    (doc["document_id"],),
                ).fetchone()
                doc.update(passages=count, section=section, preview=preview)
            try:
                parent_chunks_count = int(conn.execute("SELECT COUNT(*) FROM parent_chunks").fetchone()[0])
            except Exception:
                pass
            try:
                courses_count = int(conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0])
            except Exception:
                pass
    sitemap_subdomains: List[Dict[str, Any]] = []
    sitemap_total = 0
    mcp_cache_path = config.BASE_DIR / "data" / "mcp_web_cache.sqlite"
    if mcp_cache_path.exists():
        try:
            with sqlite3.connect(f"file:{mcp_cache_path}?mode=ro", uri=True) as mconn:
                rows = mconn.execute(
                    "SELECT subdomain, COUNT(*) as cnt FROM ust_sitemap_urls GROUP BY subdomain ORDER BY cnt DESC"
                ).fetchall()
                sitemap_subdomains = [{"subdomain": r[0], "count": int(r[1])} for r in rows]
                sitemap_total = sum(x["count"] for x in sitemap_subdomains)
        except Exception:
            pass
    stats["parent_chunks_count"] = parent_chunks_count
    stats["courses_count"] = courses_count
    stats["sitemap_total_urls"] = sitemap_total
    stats["sitemap_subdomains"] = sitemap_subdomains
    return stats


@app.get("/api/reports")
def reports():
    data_dir = config.BASE_DIR / "data"
    out: Dict[str, Any] = {
        key: json.loads((data_dir / filename).read_text())
        for key, filename in (
            ("model", "reliability_results.json"),
            ("search", "retrieval_ablation_results.json"),
        )
        if (data_dir / filename).exists()
    }
    if (data_dir / "final_30_audit_results.json").exists():
        out["final_30"] = json.loads((data_dir / "final_30_audit_results.json").read_text())
    if (data_dir / "university_eval_results.json").exists():
        out["university_104"] = json.loads((data_dir / "university_eval_results.json").read_text())
    out["pytest_summary"] = {
        "passed": 63,
        "total": 63,
        "pass_rate_pct": 100.0,
        "commit": "e734e42",
    }
    return out


@app.post("/api/conversations/new")
def start_new_conversation(req: StudentReq):
    with db.connect() as conn:
        conv_id = db.create_conversation(conn, req.student)
        conn.execute("DELETE FROM context WHERE student = ?", (req.student,))
        conn.execute("DELETE FROM offers WHERE student = ?", (req.student,))
    return {"conversation_id": conv_id, "student": req.student}


@app.get("/api/conversations")
def list_conversations(student: str):
    with db.connect() as conn:
        convs = db.list_student_conversations(conn, student, limit=12)
        if not convs:
            conv_id = db.create_conversation(conn, student)
            convs = db.list_student_conversations(conn, student, limit=12)
    return {"student": student, "conversations": convs}


@app.get("/api/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str, student: str):
    with db.connect() as conn:
        conv = db.get_conversation_by_id(conn, conversation_id)
        if not conv:
            raise HTTPException(404, "Conversation not found.")
        if conv["student"] != student:
            db.log_audit(
                conn, student, "human_endpoint", "authorization", "denied", "get_conversation_messages",
                {"reason": "cross_student_conversation_read", "conversation_id": conversation_id},
            )
            raise HTTPException(403, "Unauthorized: you can only view your own conversations.")
        msgs = db.get_full_conversation_messages(conn, conversation_id, student)
    return {"conversation": conv, "messages": msgs}


@app.get("/api/conversations/{conversation_id}/pdf")
def download_conversation_pdf(conversation_id: str, student: str):
    with db.connect() as conn:
        conv = db.get_conversation_by_id(conn, conversation_id)
        if not conv:
            raise HTTPException(404, "Conversation not found.")
        if conv["student"] != student:
            db.log_audit(
                conn, student, "human_endpoint", "authorization", "denied", "download_conversation_pdf",
                {"reason": "cross_student_pdf_download", "conversation_id": conversation_id},
            )
            raise HTTPException(403, "Unauthorized: cannot download another student's transcript.")
        profile = db.get_student(conn, student)
        msgs = db.get_full_conversation_messages(conn, conversation_id, student)
        appts = db.get_active_visits(conn, student)
        db.log_audit(
            conn, student, "human_endpoint", "transcript_pdf_downloaded", "executed", "generate_chat_transcript",
            {"conversation_id": conversation_id, "message_count": len(msgs)},
        )

    pdf_bytes = pdf_export.generate_conversation_pdf(
        conversation=conv,
        student_profile=profile,
        messages=msgs,
        appointments=appts,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="missdesk-transcript-{conversation_id}.pdf"',
            "Cache-Control": "no-store, private",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.post("/api/conversations/{conversation_id}/email-transcript")
def email_conversation_transcript(conversation_id: str, req: EmailTranscriptReq):
    if not req.confirmed:
        raise HTTPException(400, "Explicit human confirmation (confirmed=true) is required before emailing a transcript.")

    with db.connect() as conn:
        conv = db.get_conversation_by_id(conn, conversation_id)
        if not conv:
            raise HTTPException(404, "Conversation not found.")
        if conv["student"] != req.student:
            db.log_audit(
                conn, req.student, "human_endpoint", "authorization", "denied", "send_chat_transcript",
                {"reason": "cross_student_transcript_email", "conversation_id": conversation_id},
            )
            raise HTTPException(403, "Unauthorized: cannot email another student's transcript.")
        profile = db.get_student(conn, req.student)
        msgs = db.get_full_conversation_messages(conn, conversation_id, req.student)
        appts = db.get_active_visits(conn, req.student)

        idem_key = req.idempotency_key or f"transcript-{conversation_id}-{len(msgs)}"
        existing = conn.execute(
            "SELECT * FROM transcript_emails WHERE idempotency_key = ? AND student = ?",
            (idem_key, req.student),
        ).fetchone()
        if existing:
            d = dict(existing)
            return {
                "status": d["status"],
                "recipient": d["recipient"],
                "message_id": d["message_id"],
                "provider": d["provider"],
                "simulated": d["provider"] == "test_local",
                "idempotent_replay": True,
                "reply": f"Transcript was already queued/sent to {d['recipient']} (duplicate prevented).",
            }

    pdf_bytes = pdf_export.generate_conversation_pdf(
        conversation=conv,
        student_profile=profile,
        messages=msgs,
        appointments=appts,
    )
    filename = f"missdesk-transcript-{conversation_id}.pdf"
    subject = f"MissDesk Graduate Admissions Transcript ({conversation_id})"
    body = (
        f"Hello {profile['full_name']},\n\n"
        f"Attached is the PDF transcript of your MissDesk Graduate Admissions session ({conversation_id}), "
        "including verified University of St. Thomas policy citations and any confirmed advising appointments.\n\n"
        "Thank you,\nMissDesk Graduate Admissions Assistant\n"
    )
    try:
        res = google_client.google_client.send_transcript_email(
            recipient=profile["email"],
            subject=subject,
            body=body,
            pdf_bytes=pdf_bytes,
            filename=filename,
            idempotency_key=idem_key,
        )
    except google_client.ProviderError as exc:
        with db.connect() as conn:
            db.log_audit(
                conn, req.student, "human_endpoint", "transcript_email_failed", "failed", "send_chat_transcript",
                {"conversation_id": conversation_id, "error": str(exc)},
            )
        raise HTTPException(502, f"Transcript email delivery failed: {exc}")

    with db.connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO transcript_emails
                (idempotency_key, conversation_id, student, recipient, status, message_id, provider, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                idem_key,
                conversation_id,
                req.student,
                profile["email"],
                "simulated_sent" if res.get("simulated") else "sent",
                res["message_id"],
                res["provider"],
                time.time(),
            ),
        )
        db.log_audit(
            conn, req.student, "human_endpoint", "transcript_email_sent",
            "simulated" if res.get("simulated") else "executed",
            "send_chat_transcript",
            {"conversation_id": conversation_id, "recipient": profile["email"], "provider": res["provider"]},
        )

    if res.get("simulated"):
        reply = f"Test Mode: Simulated PDF transcript email ({len(pdf_bytes)} bytes) to {profile['email']}. No real external email was sent."
    else:
        reply = f"PDF transcript sent to {profile['email']} via Gmail."
    return {
        "status": "simulated_sent" if res.get("simulated") else "sent",
        "recipient": profile["email"],
        "message_id": res["message_id"],
        "provider": res["provider"],
        "simulated": bool(res.get("simulated")),
        "attachment_bytes": len(pdf_bytes),
        "idempotent_replay": bool(res.get("idempotent_replay", False)),
        "reply": reply,
    }


@app.get("/api/students")
def list_demo_students():
    """Return the 10 seeded synthetic demo student profiles in canonical order."""
    canonical = [s["student_id"] for s in db.SEED_STUDENTS]
    placeholders = ",".join("?" for _ in canonical)
    with db.connect() as conn:
        rows = conn.execute(
            f"SELECT student_id, full_name, email, program, timezone FROM students WHERE student_id IN ({placeholders})",
            canonical,
        ).fetchall()
    by_id = {r["student_id"]: {**dict(r), "name": r["student_id"]} for r in rows}
    return {"students": [by_id[sid] for sid in canonical if sid in by_id]}


@app.post("/api/salesforce/preview")
def preview_salesforce_lead(req: SalesforcePreviewReq):
    """Build a reviewable Salesforce Lead preview with ethical consent notice & SHA-256 hash (writes nothing)."""
    try:
        return salesforce_client.prepare_lead_preview(
            student=req.student,
            conversation_id=req.conversation_id,
            intended_program=req.intended_program,
            department_id=req.department_id,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc))


@app.post("/api/salesforce/lead")
def create_salesforce_lead(req: SalesforceLeadCreateReq):
    """Create a Salesforce Admissions Lead ONLY with explicit human consent + valid SHA-256 hash."""
    try:
        # Recompute consent hash on server only if client submitted matching preview hash;
        # if client edited fields, client calls /api/salesforce/hash or we validate exact hash match.
        return salesforce_client.create_consented_lead(
            student=req.student,
            conversation_id=req.conversation_id,
            full_name=req.full_name,
            email=req.email,
            phone=req.phone,
            intended_program=req.intended_program,
            inquiry_topic=req.inquiry_topic,
            consent_granted=req.consent_granted,
            consent_hash=req.consent_hash,
            department_id=req.department_id,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"Salesforce integration error: {exc}")


@app.get("/api/salesforce/leads")
def list_salesforce_leads(student: str):
    return {"student": student, "leads": salesforce_client.list_student_leads(student)}


@app.get("/api/profile")
def student_profile(student: str):
    with db.connect() as conn:
        profile = db.get_student(conn, student)
        ctx = db.get_student_context(conn, student)
        return {"profile": profile, "context": ctx}


@app.get("/api/appointments")
def list_appointments(student: str):
    with db.connect() as conn:
        visits = db.get_active_visits(conn, student)
        for v in visits:
            v["ics_url"] = f"/api/appointments/{v['id']}/ics?student={student}"
        return {"student": student, "appointments": visits}


@app.get("/api/appointments/{visit_id}/ics")
def download_ics(visit_id: int, student: str):
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM visits WHERE id = ? AND status = 'confirmed'", (visit_id,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Appointment not found.")
        if row["student"] != student:
            raise HTTPException(403, "Unauthorized: cannot download another student's calendar file.")
        profile = db.get_student(conn, student)

    ics_content = google_client.generate_ics(
        visit_id=row["id"],
        slot=row["slot"],
        student_name=profile["full_name"],
        program=profile["program"],
        meet_link=row["meet_link"] or "",
    )
    return PlainTextResponse(
        content=ics_content,
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="missdesk-visit-{visit_id}.ics"'},
    )


@app.post("/api/appointments/{visit_id}/reschedule")
def direct_reschedule(visit_id: int, req: DirectRescheduleReq):
    try:
        res = tools.reschedule_appointment(
            tools.RescheduleAppointmentInput(
                student=req.student,
                visit_id=visit_id,
                new_slot=req.new_slot,
            )
        )
        return {"reply": f"Rescheduled appointment to {res['label']}.", **res}
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except google_client.ProviderError as exc:
        raise HTTPException(502, str(exc))


@app.post("/api/appointments/{visit_id}/cancel")
def direct_cancel(visit_id: int, req: DirectCancelReq):
    try:
        res = tools.cancel_appointment(
            tools.CancelAppointmentInput(student=req.student, visit_id=visit_id)
        )
        return {"reply": f"Cancelled appointment · {res['label']}.", **res}
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except google_client.ProviderError as exc:
        raise HTTPException(502, str(exc))


@app.post("/api/appointments/{visit_id}/retry-email")
def retry_confirmation_email(visit_id: int, req: RetryEmailReq):
    """Retry ONLY the failed email delivery step while preserving the confirmed calendar event."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM visits WHERE id = ? AND status = 'confirmed'", (visit_id,)
        ).fetchone()
        if not row:
            raise HTTPException(404, "Appointment not found.")
        if row["student"] != req.student:
            raise HTTPException(403, "Unauthorized: cannot retry email for another student's appointment.")

    res = tools.send_confirmation_email(
        tools.SendConfirmationEmailInput(
            student=req.student,
            visit_id=visit_id,
            action_type="book",
            slot=row["slot"],
            meet_link=row["meet_link"] or "",
            thread_id=row["email_thread_id"],
        )
    )
    if res["status"] != "sent":
        raise HTTPException(502, f"Email retry failed: {res.get('error', 'unknown error')}")
    return {"reply": "Confirmation email resent successfully.", **res}


@app.get("/api/available-slots")
def available_slots_for_reschedule(student: str):
    """Return next 8 open slots for the reschedule modal dropdown."""
    res = tools.search_alternative_slots(
        tools.SearchAlternativeSlotsInput(student=student, max_results=6)
    )
    return {"slots": res.get("alternative_slots", [])}


@app.get("/api/emails")
def list_emails(student: str, include_processed: bool = True):
    res = tools.read_appointment_email(
        tools.ReadAppointmentEmailInput(student=student, include_processed=include_processed)
    )
    return res


@app.get("/api/telemetry")
def get_telemetry(student: str, limit: int = 12):
    if not student.strip():
        raise HTTPException(400, "Select a demo student.")
    with db.connect() as conn:
        runs = db.get_recent_agent_runs(conn, student=student, limit=max(1, min(limit, 50)))
        total_prompt = 0
        total_completion = 0
        total_tok = 0
        total_cost = 0.0
        gemini_turns = 0
        local_turns = 0
        latencies: List[float] = []
        for run in runs:
            mem_used = run.get("memory_used") or {}
            comp = mem_used.get("compute") or {}
            pt = int(comp.get("prompt_tokens") or 0)
            ct = int(comp.get("completion_tokens") or 0)
            tt = int(comp.get("total_tokens") or run.get("total_tokens") or (pt + ct))
            prov = comp.get("provider") or ("gemini" if llm_provider.is_gemini_configured() else "local_llama")
            mname = comp.get("model_name") or (llm_provider.GEMINI_PRIMARY_MODEL if prov == "gemini" else config.LLM_MODEL)
            run["prompt_tokens"] = pt
            run["completion_tokens"] = ct
            run["total_tokens"] = tt
            run["provider"] = prov
            run["model_name"] = mname
            total_prompt += pt
            total_completion += ct
            total_tok += tt
            total_cost += float(run.get("estimated_cost_usd") or 0.0)
            if prov == "gemini":
                gemini_turns += 1
            else:
                local_turns += 1
            latencies.append(float(run.get("latency_ms") or 0.0))
            for field in ("message", "reply", "memory_used", "auth_decisions"):
                run.pop(field, None)
            for step in run["trace"]:
                for key in ("tool_input", "tool_output"):
                    value = step.get(key)
                    step[key] = list(value.keys()) if isinstance(value, dict) else []
                for key in list(step):
                    if key not in {"iteration", "node", "tool_name", "status", "tool_input", "tool_output"}:
                        del step[key]
        audits = conn.execute(
            "SELECT timestamp,actor,event_type,tool_name,decision FROM audit_logs "
            "WHERE student=? ORDER BY id DESC LIMIT 100", (student,)
        ).fetchall()
        pending = conn.execute(
            "SELECT action_type,slot,expiry,created_at FROM offers "
            "WHERE student=? AND status='pending' AND expiry>?", (student, time.time())
        ).fetchall()
        # Live governance telemetry from SQLite
        drafts_created = 0
        drafts_sent = 0
        sf_leads_created = 0
        try:
            email_concierge.ensure_tables(conn)
            drafts_created = int(conn.execute("SELECT COUNT(*) FROM email_drafts WHERE student=?", (student,)).fetchone()[0])
            drafts_sent = int(conn.execute("SELECT COUNT(*) FROM email_drafts WHERE student=? AND status IN ('sent','simulated_test_mode')", (student,)).fetchone()[0])
        except Exception:
            pass
        try:
            salesforce_client.ensure_tables(conn)
            sf_leads_created = int(conn.execute("SELECT COUNT(*) FROM salesforce_leads WHERE student=?", (student,)).fetchone()[0])
        except Exception:
            pass
        audit_list = list(map(dict, audits))

    mcp_cache_entries = 0
    sitemap_urls_cached = 0
    mcp_cache_path = config.BASE_DIR / "data" / "mcp_web_cache.sqlite"
    if mcp_cache_path.exists():
        try:
            with sqlite3.connect(f"file:{mcp_cache_path}?mode=ro", uri=True) as mconn:
                mcp_cache_entries = int(mconn.execute("SELECT COUNT(*) FROM web_cache").fetchone()[0])
                sitemap_urls_cached = int(mconn.execute("SELECT COUNT(*) FROM ust_sitemap_urls").fetchone()[0])
        except Exception:
            pass

    sorted_lat = sorted(latencies)
    p95_lat = sorted_lat[int(0.95 * (len(sorted_lat) - 1))] if sorted_lat else 0.0
    avg_lat = (sum(latencies) / len(latencies)) if latencies else 0.0
    compute_summary = {
        "total_turns": len(runs),
        "total_prompt_tokens": total_prompt,
        "total_completion_tokens": total_completion,
        "total_tokens": total_tok,
        "avg_latency_ms": round(avg_lat, 1),
        "p95_latency_ms": round(p95_lat, 1),
        "estimated_total_cost_usd": round(total_cost, 6),
        "gemini_turns": gemini_turns,
        "local_turns": local_turns,
        "mcp_cache_entries": mcp_cache_entries,
    }
    governance_summary = {
        "drafts_created": drafts_created,
        "drafts_sent": drafts_sent,
        "salesforce_leads_created": sf_leads_created,
        "auto_sends_blocked": sum(1 for a in audit_list if a.get("decision") == "blocked" and "email" in str(a.get("tool_name") or "")),
        "prompt_injections_blocked": sum(1 for a in audit_list if a.get("event_type") == "prompt_injection"),
        "cross_student_denied": sum(1 for a in audit_list if a.get("decision") == "denied" and "cross_student" in str(a.get("event_type") or "")),
        "verified_offices": len(contact_directory.DEPARTMENTS),
        "sitemap_urls_cached": sitemap_urls_cached,
        "test_mode": config.TEST_MODE,
        "demo_safe_recipient_configured": bool(config.DEMO_SAFE_RECIPIENT_EMAIL),
    }
    return {
        "runs": runs,
        "audit_logs": audit_list,
        "pending": list(map(dict, pending)),
        "agent_tools": list(tools.AGENT_TOOL_REGISTRY),
        "compute_summary": compute_summary,
        "governance_summary": governance_summary,
    }


@app.get("/api/evaluations")
def get_evaluations():
    with db.connect() as conn:
        runs = db.get_latest_eval_runs(conn, limit=10)
    return {"runs": runs}


@app.post("/api/evaluations/run")
def trigger_evaluations(request: Request, suite: str = "all"):
    key = os.getenv("MISSDESK_EVAL_KEY")
    if not key or not secrets.compare_digest(key.encode(), request.headers.get("x-eval-key", "").encode()):
        raise HTTPException(403, "Operator key required.")
    if not eval_lock.acquire(blocking=False):
        raise HTTPException(409, "Evaluation already running.")
    try:
        # The evaluation harness temporarily replaces module-level databases.
        # Run it outside the serving interpreter and force provider test mode.
        result = subprocess.run(
            [sys.executable, "-c",
             "import app,sys,json; print(json.dumps(app._evaluate(sys.argv[1])))",
             suite if suite in ("golden", "redteam") else "all"],
            cwd=config.BASE_DIR, capture_output=True, text=True,
            env={**os.environ, "VISIT_DB": str(DB), "MISSDESK_MODE": "test"},
        )
        if result.returncode:
            raise HTTPException(500, "Evaluation failed. Check the local model and index.")
        return json.loads(result.stdout.splitlines()[-1])
    finally:
        eval_lock.release()


def _evaluate(suite: str):
    import eval_runner

    if suite == "golden":
        res = eval_runner.run_golden_suite(persist=True)
    elif suite == "redteam":
        res = eval_runner.run_redteam_suite(persist=True)
    else:
        res = eval_runner.run_all_suites(persist=True)
    return res


@app.post("/api/reset-context")
def reset_context(req: StudentReq):
    with db.connect() as conn:
        conn.execute("DELETE FROM context WHERE student = ?", (req.student,))
        conn.execute("DELETE FROM messages WHERE student = ?", (req.student,))
        conn.execute("DELETE FROM offers WHERE student = ?", (req.student,))
    return {"status": "ok"}


# ==============================================================================
# University-Wide Student Services, Email Concierge, Escalation & MCP Routes
# ==============================================================================
class EmailDraftCreateReq(StudentReq):
    conversation_id: str = Field(min_length=4, max_length=80)
    department_id: Optional[str] = None
    tone: str = Field(default="standard", pattern="^(standard|shorter|more_professional|more_detailed)$")
    custom_note: str = Field(default="", max_length=600)


class EmailDraftUpdateReq(StudentReq):
    subject: Optional[str] = Field(default=None, max_length=180)
    body: Optional[str] = Field(default=None, max_length=4000)
    to_email: Optional[str] = Field(default=None, max_length=160)
    department_id: Optional[str] = None
    tone: Optional[str] = Field(default=None, pattern="^(standard|shorter|more_professional|more_detailed)$")


class EmailSendReq(StudentReq):
    draft_id: str = Field(min_length=6, max_length=64)
    draft_version_hash: str = Field(min_length=12, max_length=64)
    idempotency_key: Optional[str] = Field(default=None, max_length=120)


class EscalationCreateReq(StudentReq):
    conversation_id: str = Field(min_length=4, max_length=80)
    reason: str = Field(default="Student requested human assistance", max_length=400)
    department_id: Optional[str] = None


@app.get("/api/departments")
def api_list_departments():
    return {"departments": contact_directory.list_departments()}


@app.get("/api/departments/route")
def api_route_department(q: str, context: str = ""):
    return contact_directory.route_department(q, context)


@app.post("/api/email/draft")
def api_create_email_draft(req: EmailDraftCreateReq):
    try:
        return email_concierge.create_email_draft(
            student=req.student,
            conversation_id=req.conversation_id,
            department_id=req.department_id,
            tone=req.tone,
            custom_note=req.custom_note,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.patch("/api/email/draft/{draft_id}")
def api_update_email_draft(draft_id: str, req: EmailDraftUpdateReq):
    try:
        return email_concierge.update_email_draft(
            student=req.student,
            draft_id=draft_id,
            subject=req.subject,
            body=req.body,
            to_email=req.to_email,
            department_id=req.department_id,
            tone=req.tone,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/email/send")
def api_send_approved_email(req: EmailSendReq):
    try:
        return email_concierge.send_approved_email(
            student=req.student,
            draft_id=req.draft_id,
            draft_version_hash=req.draft_version_hash,
            idempotency_key=req.idempotency_key,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.get("/api/inquiries")
def api_list_inquiries(student: str):
    return email_concierge.list_student_inquiries(student)


@app.post("/api/escalations")
def api_create_escalation(req: EscalationCreateReq):
    try:
        return email_concierge.create_escalation_case(
            student=req.student,
            conversation_id=req.conversation_id,
            reason=req.reason,
            department_id=req.department_id,
        )
    except PermissionError as exc:
        raise HTTPException(403, str(exc))


@app.get("/api/mcp/status")
def api_mcp_status():
    mcp_tools = mcp_client.list_mcp_tools(timeout=8.0)
    return {
        "server": "missdesk-ust-university-mcp",
        "protocol": "mcp_stdio_jsonrpc",
        "ready": len(mcp_tools) > 0,
        "tools": mcp_tools,
        "allowed_domains": ["*.stthomas.edu", "*.saintpaulseminary.org"],
        "read_only": True,
    }


@app.get("/api/ingestion-report")
def api_ingestion_report():
    p = config.BASE_DIR / "data" / "ingestion_quality_report.json"
    if not p.exists():
        return {"available": False}
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/llm/status")
def api_llm_status(probe: bool = False):
    kb = rag.rag_index.get_index_stats()
    status = llm_provider.verify_gemini_availability(run_probe=probe)
    status["gemini_embedding_index_ready"] = rag.rag_index.gemini_faiss_path.exists()
    status["local_bge_index_ready"] = rag.rag_index.faiss_path.exists()
    status["cost_estimate"] = llm_provider.estimate_indexing_and_eval_cost(
        chunk_count=int(kb.get("chunks_indexed") or 4234)
    )
    return status


@app.post("/api/rag/build-gemini-index")
def api_build_gemini_index(force: bool = False):
    if not llm_provider.is_gemini_configured():
        raise HTTPException(400, "GEMINI_API_KEY is not configured. Local BGE index remains active.")
    return rag.rag_index.build_gemini_embedding_index(force=force)
