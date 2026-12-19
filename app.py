"""MissDesk FastAPI backend — bounded LangGraph ReAct agent + human-in-the-loop execution."""
import json
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

import agent
import config
import db
import google_client
import tools

app = FastAPI(title="MissDesk · SEIS 633 Agentic Admissions Assistant")

# Preserved module-level DB path for backward compatibility with check.py
DB: Path = config.DEFAULT_DB_PATH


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


class ApprovalReq(StudentReq):
    token: str = Field(min_length=12, max_length=120)


class DirectRescheduleReq(StudentReq):
    new_slot: str = Field(min_length=16, max_length=25)


class DirectCancelReq(StudentReq):
    pass


class RetryEmailReq(StudentReq):
    pass


# ==============================================================================
# Core Routes (backward-compatible with original MissDesk + check.py)
# ==============================================================================
@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/visits")
def list_visits_legacy(student: str):
    """Legacy endpoint returning formatted slot labels for upcoming visits."""
    with db.connect() as conn:
        return [v["label"] for v in db.get_active_visits(conn, student)]


@app.post("/chat")
def chat(req: ChatReq):
    result = agent.run_agent_turn(student=req.student, message=req.message)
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
    return {
        "llm_healthy": _check_llm_health(),
        "llm_model": config.LLM_MODEL,
        "timezone": config.CENTRAL_TZ_NAME,
        "max_iterations": config.MAX_REACT_ITERATIONS,
        "offer_ttl_seconds": config.OFFER_TTL_SECONDS,
        "google": g_status,
    }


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
def get_telemetry(student: Optional[str] = None, limit: int = 12):
    with db.connect() as conn:
        runs = db.get_recent_agent_runs(conn, student=student, limit=limit)
        audit_rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT 25"
        ).fetchall()
        audits = []
        for r in audit_rows:
            d = dict(r)
            d["details"] = json.loads(d.pop("details_json") or "{}")
            audits.append(d)
    return {"runs": runs, "audit_logs": audits}


@app.get("/api/evaluations")
def get_evaluations():
    with db.connect() as conn:
        runs = db.get_latest_eval_runs(conn, limit=10)
    return {"runs": runs}


@app.post("/api/evaluations/run")
def trigger_evaluations(suite: str = "all"):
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
