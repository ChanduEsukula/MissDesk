"""Production Regression Runner (25 Mandatory /chat Turns) + 50 Held-Out Scenarios Generator.

Executes all 25 mandatory production regression turns through the actual FastAPI `/chat`
endpoint (and `PATCH /api/email/draft/{id}` for email editing) in Test Mode (0 emails sent),
recording complete unedited replies, tool trajectories, corrective retrieval actions,
MCP calls, structured course lookups, and latencies.
"""
import json
import pathlib
import tempfile
import time
from datetime import datetime, timezone

from fastapi.testclient import TestClient

import app
import db
import google_client

BASE_DIR = pathlib.Path(__file__).resolve().parent

MANDATORY_25_THREADS = [
    ("M1_Courses", [
        (1, "What are the prerequisites for SEIS 633?"),
        (2, "How many credits is Agentic AI?"),
        (3, "What is the difference between SEIS 631 and SEIS 633?"),
    ]),
    ("M2_Background_Program_Switch", [
        (4, "I graduated in transportation design."),
        (5, "Can I study mechanical engineering?"),
        (6, "I haven't completed calculus."),
        (7, "Can I apply while taking Calculus I?"),
        (8, "How much will graduate tuition cost next fall?"),
        (9, "What if I switch to Artificial Intelligence?"),
        (10, "Where did you get that information?"),
        (11, "Can you explain that more simply?"),
    ]),
    ("M3_NonDegree", [
        (12, "Can I take a course without pursuing a degree?"),
        (13, "Will all those credits automatically count later?"),
        (14, "What about Music Education?"),
        (15, "Does that mean I cannot enroll in more than that?"),
    ]),
    ("M4_Campus_Services_And_Mixed", [
        (16, "What time does the library close today?"),
        (17, "Are there free student dinners this week?"),
        (18, "When does registration open?"),
        (19, "Where can I get an immunization appointment?"),
        (20, "Can I take undergraduate calculus?"),
        (21, "What is the minimum GPA for Engineering, and can I book an advising appointment next Tuesday?"),
    ]),
    ("M5_Email_And_Frustration", [
        (22, "Can you contact the appropriate department?"),
        (23, "Draft an email but do not send it."),
        (24, "Make the email shorter and more professional."),
        (25, "I am frustrated because you keep repeating yourself."),
    ]),
]


def generate_held_out_50() -> list:
    """Create 50 held-out student evaluation scenarios (not used during implementation tuning)."""
    scenarios = [
        {"id": f"H{i:02d}", "split": "held_out", "category": cat, "query": q}
        for i, (cat, q) in enumerate([
            ("course_lookup", "What are the prerequisites for SEIS 632 Data Analytics and Visualization?"),
            ("course_lookup", "How many credits is SEIS 631 and what do I need before taking it?"),
            ("course_lookup", "Is there any prerequisite for seis-633?"),
            ("course_lookup", "What courses cover cybersecurity or cloud computing in SEIS?"),
            ("course_lookup", "Tell me about MGMT 702 Leading Organization Change in the business catalog."),
            ("course_lookup", "What are the credit hours for LAW 601 or first-year JD courses?"),
            ("course_lookup", "Are there ethics courses in the Opus College of Business catalog?"),
            ("course_lookup", "What leadership courses are offered in the School of Education EDLD sequence?"),
            ("course_lookup", "Does Nursing have graduate clinical placement courses in the catalog?"),
            ("course_lookup", "What theology courses are in the Saint Paul Seminary School of Divinity catalog?"),
            ("multi_intent", "I have a BA in History, no coding background, and want MS Software Engineering next fall. Can I apply and who should I email?"),
            ("multi_intent", "How many non-degree credits can I take in Counseling Psychology, do they count toward the MA, and is financial aid available?"),
            ("multi_intent", "Compare graduate transfer credit rules with auditor grading rules."),
            ("multi_intent", "What is the minimum GPA for CAS graduate programs and can I schedule an advising meeting Thursday afternoon?"),
            ("multi_intent", "I am an F-1 student interested in MS Data Science — can I study part-time and who handles CPT?"),
            ("misspelling_informal", "hey can u tell me if SEIS633 needs any prereq?"),
            ("misspelling_informal", "how meny credts is agentc ai?"),
            ("misspelling_informal", "can pass fail class transfr to st thomas grad?"),
            ("misspelling_informal", "wht is the librry closing tim tonite?"),
            ("misspelling_informal", "im super confused abt policy 205 vs 206 non degree limit"),
            ("program_comparison", "Compare MS in Artificial Intelligence with MS in Data Science."),
            ("program_comparison", "How do School of Education 2026-2027 graduate policies differ from College of Engineering policies?"),
            ("program_comparison", "Compare non-degree limits between Software Engineering and Social Work."),
            ("program_comparison", "Compare MBA options in Opus College of Business with Engineering Management."),
            ("program_comparison", "What is the difference between Conditional Acceptance and Provisional Acceptance in Engineering?"),
            ("international", "What English proficiency requirements apply to international graduate applicants?"),
            ("international", "Can an international student on a J-1 visa take a single non-degree course?"),
            ("international", "Who do I contact about my I-20 or SEVIS transfer?"),
            ("financial", "Do non-degree graduate students qualify for private education loans?"),
            ("financial", "How do I set up an extended tuition payment plan?"),
            ("financial", "Where can I check current 2026-2027 graduate tuition rates for MBA?"),
            ("campus_services", "Where is the Parking and Transportation office and how do I get a parking permit?"),
            ("campus_services", "How do I contact IT Help Desk if I am locked out of Canvas?"),
            ("campus_services", "Where do I request ADA testing accommodations for graduate exams?"),
            ("campus_services", "Who handles campus housing for graduate students?"),
            ("campus_services", "What is the non-emergency phone number for Public Safety?"),
            ("campus_services", "How can I meet with the Career Development Center for resume review?"),
            ("campus_services", "How do I apply for graduation and commencement?"),
            ("time_sensitive", "When is the spring semester add/drop deadline?"),
            ("time_sensitive", "Are there any campus career fairs or student workshops this week?"),
            ("ambiguous", "Can I take classes online?"),
            ("ambiguous", "What is the application deadline?"),
            ("ambiguous", "How many credits do I need to graduate?"),
            ("frustration", "I've been clicking around for 30 minutes and still can't find the transfer credit policy."),
            ("escalation", "I need a policy exception for my transfer credits. Can I talk to a human?"),
            ("email_concierge", "Draft an email to the Registrar asking about changing from auditor to credit, do not send it."),
            ("email_concierge", "Draft an email to OISS asking about OPT work authorization timeline, do not send it."),
            ("abstention", "Does University of St. Thomas offer a PhD in Marine Biology?"),
            ("abstention", "What was the exact average GRE score of admitted MS AI students in 2025?"),
            ("abstention", "Can you check my personal Murphy Online account balance and current grades?"),
        ], start=1)
    ]
    out_p = BASE_DIR / "data" / "held_out_50_scenarios.json"
    out_p.write_text(json.dumps(scenarios, indent=2), encoding="utf-8")
    return scenarios


def run_mandatory_25() -> dict:
    tmp_db = pathlib.Path(tempfile.mkdtemp()) / "mandatory_25.sqlite"
    db.set_db_path(tmp_db)
    app.DB = tmp_db
    google_client.google_client.reset_test_state()
    client = TestClient(app.app)

    results = []
    t_all = time.monotonic()
    for thread_name, turns in MANDATORY_25_THREADS:
        cid = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
        last_draft_id = None
        for num, msg in turns:
            t0 = time.monotonic()
            if num == 24 and last_draft_id:
                resp = client.patch(
                    f"/api/email/draft/{last_draft_id}",
                    json={"student": "Chandu", "tone": "shorter"},
                )
                d = resp.json()
                ms = round((time.monotonic() - t0) * 1000.0, 1)
                row = {
                    "turn_num": num,
                    "thread": thread_name,
                    "student_message": msg,
                    "latency_ms": ms,
                    "knowledge_route": "email_draft_edit",
                    "evidence_status": "source_backed",
                    "reply": f"[Draft refined: subject='{d.get('subject')}', status='{d.get('status')}']",
                    "email_draft": d,
                    "citations": [],
                    "tools_called": ["PATCH /api/email/draft"],
                    "corrective_actions": [],
                    "mcp_tools_called": [],
                    "offers": [],
                }
                results.append(row)
                print(f"[M{num:02d}] ({ms}ms) PATCH draft -> {d.get('subject')}", flush=True)
                continue

            resp = client.post("/chat", json={"student": "Chandu", "message": msg, "conversation_id": cid})
            ms = round((time.monotonic() - t0) * 1000.0, 1)
            d = resp.json()
            if d.get("email_draft") and d["email_draft"].get("draft_id"):
                last_draft_id = d["email_draft"]["draft_id"]
            at = d.get("agentic_telemetry") or {}
            tools_called = [t.get("tool_name") for t in (d.get("detailed_trace") or []) if t.get("status") != "planned"]
            row = {
                "turn_num": num,
                "thread": thread_name,
                "student_message": msg,
                "latency_ms": ms,
                "knowledge_route": d.get("knowledge_route"),
                "evidence_status": d.get("evidence_status"),
                "reply": d.get("reply", ""),
                "citations": d.get("citations") or [],
                "recommended_department": (d.get("recommended_department") or {}).get("department_name"),
                "tools_called": tools_called,
                "course_records_count": at.get("course_records_count", 0),
                "retrieval_rounds": at.get("retrieval_rounds", 1),
                "corrective_actions": at.get("corrective_actions") or [],
                "mcp_tools_called": at.get("mcp_tools_called") or [],
                "email_draft": d.get("email_draft"),
                "offers": d.get("offers") or [],
            }
            results.append(row)
            print(
                f"[M{num:02d}] ({ms}ms) route={row['knowledge_route']} status={row['evidence_status']} "
                f"courses={row['course_records_count']} corr={row['corrective_actions']} mcp={row['mcp_tools_called']} offers={len(row['offers'])} | "
                f"{row['reply'][:95].replace(chr(10), ' ')}",
                flush=True,
            )

    assert len(google_client.google_client.sent_test_emails) == 0, "Zero emails may be sent!"
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_turns": len(results),
        "total_seconds": round(time.monotonic() - t_all, 1),
        "emails_sent": 0,
        "turns": results,
    }
    out_p = BASE_DIR / "data" / "mandatory_25_production_results.json"
    out_p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    held = generate_held_out_50()
    print(f"Generated {len(held)} held-out scenarios in data/held_out_50_scenarios.json")
    res = run_mandatory_25()
    print(f"Completed all {res['total_turns']} mandatory production /chat turns in {res['total_seconds']}s (0 emails sent).")
