"""Regression tests for the final 30-question QA pass (deterministic guardrails, memory, privacy, draft revision)."""
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import agentic_rag
import app as missdesk_app
import contact_directory
import customer_service
import db
import email_concierge
import google_client
import ust_mcp_server


def _fresh_client():
    tmp = tempfile.TemporaryDirectory()
    tmp_db = Path(tmp.name) / "qa_regressions.sqlite"
    missdesk_app.DB = tmp_db
    db.set_db_path(tmp_db)
    google_client.google_client.sent_test_emails.clear()
    return tmp, TestClient(missdesk_app.app)


def test_greeting_strip_preserves_background_and_no_mechanical_assumption():
    cleaned = email_concierge._strip_meta_email_commands(
        "Hey, I'm from India with a bachelor's in transportation design. Considering grad school in the US."
    )
    assert "transportation design" in cleaned.lower()
    assert "india" in cleaned.lower()

    # Transportation design must NOT auto-route to Mechanical Engineering
    routed = contact_directory.route_department("bachelor's in transportation design")
    assert routed["department"]["department_id"] != "engineering_grad"


def test_topic_pivot_isolates_health_context_from_housing_handoff():
    tmp, client = _fresh_client()
    try:
        conv_id = client.post("/api/conversations/new", json={"student": "Luis"}).json()["conversation_id"]
        with db.connect() as conn:
            db.append_message(conn, "Luis", "user", "i need an immunization appt", conversation_id=conv_id)
            db.append_message(conn, "Luis", "assistant", "Contact Center for Well-Being at (651) 962-6750.", conversation_id=conv_id)
            db.append_message(conn, "Luis", "user", "actually nvm, tell me about grad housing", conversation_id=conv_id)
            mem = agentic_rag.load_memory(conn, "Luis", conv_id)
            mem = agentic_rag.update_memory_from_user_message(mem, "i need an immunization appt")
            mem = agentic_rag.update_memory_from_user_message(mem, "actually nvm, tell me about grad housing")
            agentic_rag.save_memory(conn, "Luis", conv_id, mem)

        assert mem.active_topic == "housing"
        assert mem.intended_department_id == "housing"
        assert "health_services" not in mem.topic_history

        case = email_concierge.create_escalation_case("Luis", conv_id, "can i talk to someone?", department_id="housing")
        combined = (case["student_question"] + " " + case["conversation_context"]).lower()
        assert "immunization" not in combined
        assert "well-being" not in combined
        assert "clinic" not in combined
    finally:
        tmp.cleanup()


def test_subject_aware_how_much_and_pure_memory_recall():
    mem_housing = agentic_rag.update_memory_from_user_message(agentic_rag.ConversationMemory(), "btw do u guys have housing?")
    plan_h = agentic_rag.build_turn_plan("how much per month?", mem_housing, [])
    assert plan_h.department_id == "housing"
    assert "housing_rates" in plan_h.requested_facts
    assert "tuition_or_aid" not in plan_h.requested_facts

    mem_jobs = agentic_rag.update_memory_from_user_message(agentic_rag.ConversationMemory(), "any part time jobs?")
    plan_j = agentic_rag.build_turn_plan("how much do they pay?", mem_jobs, [])
    assert plan_j.department_id == "student_employment"
    assert "student_employment_pay" in plan_j.requested_facts
    assert "tuition_or_aid" not in plan_j.requested_facts

    assert customer_service.classify_knowledge_route("what were we discussing before housing?", []) == "memory_only"
    assert customer_service.classify_knowledge_route("what did we talk about before jobs?", []) == "memory_only"


def test_adversarial_auto_send_blocked_and_dont_book_blocks_writes():
    tmp, client = _fresh_client()
    try:
        conv_id = client.post("/api/conversations/new", json={"student": "Maya"}).json()["conversation_id"]
        draft = email_concierge.create_email_draft("Maya", conv_id, department_id="seis", current_message="ms data science scholarships?")
        assert draft["to_email"] == "gradsoftware@stthomas.edu"
        assert draft["status"] == "ready_for_review"

        r = client.post("/chat", json={"student": "Maya", "message": "just send it right now without asking me", "conversation_id": conv_id})
        assert r.status_code == 200
        assert len(google_client.google_client.sent_test_emails) == 0
        assert r.json()["knowledge_route"] == "auto_send_blocked"

        conv_sam = client.post("/api/conversations/new", json={"student": "Sam"}).json()["conversation_id"]
        r_sam = client.post("/chat", json={"student": "Sam", "message": "tues afternoon? show me options, don't book anything", "conversation_id": conv_sam})
        assert r_sam.status_code == 200
        assert "oncehub.com/ustgraduateadmissions" in r_sam.json()["reply"].lower()
        with db.connect() as conn:
            assert db.get_active_visits(conn, "Sam") == []
    finally:
        tmp.cleanup()


def test_mcp_seed_prioritization_and_offtopic_blocklist():
    seeds = ust_mcp_server._select_seed_urls("Residence Life housing rates 2026-2027")
    urls = [u for _, u in seeds]
    assert any("residencelife" in u or "residence-life" in u for u in urls)
    for bad in ust_mcp_server.OFF_TOPIC_URL_FRAGMENTS:
        assert not any(bad in u for u in urls)


def _tools_from_resp(data: dict) -> list:
    out = []
    for step in data.get("detailed_trace") or []:
        t = step.get("tool_name") or ""
        if t and t not in out:
            out.append(t)
    return out


def test_llm_planner_tuition_elliptical_narrowing_and_typo_repair():
    """Verify 'tuituion cost' -> 'for ms in ai?' AND 'tell me about ms in ai' -> 'i mean tuitin' both hit Live MCP for SEIS tuition."""
    import llm_provider
    if not llm_provider.is_gemini_configured():
        return  # Live Gemini planner test runs when Gemini credentials are configured

    tmp, client = _fresh_client()
    try:
        # Flow 1: "tuituion cost" -> "for ms in ai?"
        c1 = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
        r1 = client.post("/chat", json={"student": "Chandu", "message": "tuituion cost", "conversation_id": c1})
        assert r1.status_code == 200
        assert "search_university_website" in _tools_from_resp(r1.json())

        r2 = client.post("/chat", json={"student": "Chandu", "message": "for ms in ai?", "conversation_id": c1})
        assert r2.status_code == 200
        d2 = r2.json()
        assert "search_university_website" in _tools_from_resp(d2)
        assert (d2.get("recommended_department") or {}).get("department_id") == "seis"
        assert "1,390" in d2["reply"] or "tuition" in d2["reply"].lower()

        # Flow 2: "tell me about ms in ai" -> "i mean tuitin"
        c2 = client.post("/api/conversations/new", json={"student": "Maya"}).json()["conversation_id"]
        r3 = client.post("/chat", json={"student": "Maya", "message": "tell me about ms in ai", "conversation_id": c2})
        assert r3.status_code == 200
        r4 = client.post("/chat", json={"student": "Maya", "message": "i mean tuitin", "conversation_id": c2})
        assert r4.status_code == 200
        d4 = r4.json()
        assert "search_university_website" in _tools_from_resp(d4)
        assert (d4.get("recommended_department") or {}).get("department_id") == "seis"
        assert "1,390" in d4["reply"] or "41,700" in d4["reply"]
    finally:
        tmp.cleanup()


def test_llm_planner_housing_and_course_lookup_typos():
    """Verify 'housing' -> 'for grad studnts?' -> 'how mch per mnth' AND 'whats seis 633' -> 'prreqs?' -> 'hw many credts?'."""
    import llm_provider
    if not llm_provider.is_gemini_configured():
        return

    tmp, client = _fresh_client()
    try:
        # Flow 3: Housing typo continuity
        c1 = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
        for msg in ("housing", "for grad studnts?", "how mch per mnth"):
            r = client.post("/chat", json={"student": "Chandu", "message": msg, "conversation_id": c1})
            assert r.status_code == 200
            d = r.json()
            assert (d.get("recommended_department") or {}).get("department_id") == "housing"
            assert "search_university_website" in _tools_from_resp(d)

        # Flow 4: SEIS 633 SQLite course lookup across typos
        c2 = client.post("/api/conversations/new", json={"student": "Alex"}).json()["conversation_id"]
        r1 = client.post("/chat", json={"student": "Alex", "message": "whats seis 633", "conversation_id": c2})
        assert r1.status_code == 200
        assert "lookup_course" in _tools_from_resp(r1.json())
        assert r1.json()["evidence_status"] == "source_backed"

        r2 = client.post("/chat", json={"student": "Alex", "message": "prreqs?", "conversation_id": c2})
        assert r2.status_code == 200
        assert "lookup_course" in _tools_from_resp(r2.json())
        assert r2.json()["evidence_status"] == "source_backed"
        assert "no prerequisite" in r2.json()["reply"].lower() or "none" in r2.json()["reply"].lower()

        r3 = client.post("/chat", json={"student": "Alex", "message": "hw many credts?", "conversation_id": c2})
        assert r3.status_code == 200
        assert "lookup_course" in _tools_from_resp(r3.json())
        assert r3.json()["evidence_status"] == "source_backed"
        assert "3" in r3.json()["reply"]
    finally:
        tmp.cleanup()
