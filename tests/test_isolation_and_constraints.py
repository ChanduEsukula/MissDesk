"""Conversation isolation, checkpoint separation, and constraint precedence tests."""
from pathlib import Path
import pymupdf
import pytest
from fastapi.testclient import TestClient

import app as missdesk_app
import db
import tools


@pytest.fixture()
def client(tmp_path: Path):
    orig = missdesk_app.DB
    missdesk_app.DB = tmp_path / "iso.sqlite"
    db.set_db_path(missdesk_app.DB)
    c = TestClient(missdesk_app.app)
    yield c
    missdesk_app.DB = orig
    db.set_db_path(orig)


def test_same_student_conversation_a1_a2_isolation_and_restart(client):
    # 1. Student A creates conversation A1 and asks a synthetic private question
    a1 = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
    with db.connect() as conn:
        db.append_message(conn, "Chandu", "user", "SYNTHETIC_SECRET_A1: Do I qualify for a waiver?", conversation_id=a1)
        db.append_message(conn, "Chandu", "assistant", "Please contact Graduate Admissions.", conversation_id=a1)
        db.update_student_preferences(conn, "Chandu", {"excluded_days": ["Wednesday"]})

    # Create a pending proposal in A1
    prop_a1 = tools.propose_appointment(tools.ProposeAppointmentInput(student="Chandu", action_type="book", slots=["2026-12-22T15:00"]))
    tok_a1 = prop_a1["offers"][0]["token"]

    # 2. Student A creates conversation A2 -> A1 proposals are cleared and A1 messages do NOT appear in A2
    a2 = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
    assert a1 != a2
    with db.connect() as conn:
        db.append_message(conn, "Chandu", "user", "SYNTHETIC_MSG_A2: Afternoon advising?", conversation_id=a2)

    msgs_a2 = client.get(f"/api/conversations/{a2}/messages?student=Chandu").json()["messages"]
    assert all("SYNTHETIC_SECRET_A1" not in m["content"] for m in msgs_a2)

    # 3. Long-term student preferences remain preserved across A1 -> A2
    prof = client.get("/api/profile?student=Chandu").json()["profile"]
    assert "Wednesday" in prof["preferences"].get("excluded_days", [])

    # 4. Discontinued proposal from A1 cannot be confirmed after switching to A2
    assert client.post("/confirm", json={"student": "Chandu", "token": tok_a1}).status_code == 409

    # 5. Student B cannot access either conversation or PDF
    assert client.get(f"/api/conversations/{a1}/messages?student=Maya").status_code == 403
    assert client.get(f"/api/conversations/{a2}/messages?student=Maya").status_code == 403
    assert client.get(f"/api/conversations/{a1}/pdf?student=Maya").status_code == 403
    assert client.get(f"/api/conversations/{a2}/pdf?student=Maya").status_code == 403

    # 6. PDF export for A2 contains ONLY A2, never A1
    pdf_a2 = client.get(f"/api/conversations/{a2}/pdf?student=Chandu")
    assert pdf_a2.status_code == 200
    doc = pymupdf.open(stream=pdf_a2.content, filetype="pdf")
    txt = "\n".join(p.get_text("text") for p in doc)
    doc.close()
    assert "SYNTHETIC_MSG_A2" in txt
    assert "SYNTHETIC_SECRET_A1" not in txt

    # 7. Simulated server restart preserves ownership boundaries
    restarted = TestClient(missdesk_app.app)
    assert restarted.get(f"/api/conversations/{a1}/messages?student=Maya").status_code == 403
    assert restarted.get(f"/api/conversations/{a1}/messages?student=Chandu").status_code == 200


def test_constraint_precedence_day_time_and_negation():
    c1 = tools.extract_hard_scheduling_constraints("Actually, make it Thursday.")
    assert c1["preferred_day"] == "Thursday"
    c2 = tools.extract_hard_scheduling_constraints("Anything except Wednesday, morning works.")
    assert "Wednesday" in c2["excluded_weekdays"]
    assert "preferred_day" not in c2
    assert c2["period"] == "morning"
    c3 = tools.extract_hard_scheduling_constraints("Make it Friday between 2 and 4 PM, not Wednesday.")
    assert c3["preferred_day"] == "Friday"
    assert c3["min_time"] == "14:00" and c3["max_time"] == "16:00"
    assert "Wednesday" in c3["excluded_weekdays"]
