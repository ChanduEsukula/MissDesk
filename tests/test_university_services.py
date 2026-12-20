"""Comprehensive tests for MissDesk University-Wide RAG, MCP, Contact Directory, Email Concierge & Escalation."""
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
import contact_directory
import customer_service
import db
import email_concierge
import google_client
import mcp_client
import rag
import safety
import ust_mcp_server


@pytest.fixture
def isolated_env(tmp_path):
    old_db = db.get_db_path()
    old_app_db = app.DB
    test_db = tmp_path / "test_uni.sqlite"
    db.set_db_path(test_db)
    app.DB = test_db
    google_client.google_client.reset_test_state()
    yield test_db
    db.set_db_path(old_db)
    app.DB = old_app_db
    google_client.google_client.reset_test_state()


def test_ingestion_report_and_deduplication():
    rep_path = Path(__file__).resolve().parent.parent / "data" / "ingestion_quality_report.json"
    assert rep_path.exists()
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    assert rep["catalogues_pdfs_discovered"] == 9
    assert len(rep["exact_duplicates_skipped"]) == 2
    assert rep["total_usable_documents"] >= 30
    assert rep["total_pages_processed"] >= 1000
    assert rep["total_courses_detected"] >= 1000
    assert any(
        r["superseded_document_id"] == "soed-grad-policy-handbook-2025-26"
        and r["newer_document_id"] == "soed-grad-policy-handbook-2026-27"
        for r in rep["superseded_relationships"]
    )


def test_hierarchical_rag_parent_child_courses_and_tables():
    stats = rag.rag_index.get_index_stats()
    assert stats["index_ready"] is True
    assert stats["chunks_indexed"] >= 3500
    assert stats["parent_chunks_indexed"] >= 3000
    assert stats["schema_version"].startswith("v3")

    # Course-code exact retrieval test
    res = rag.rag_index.search("What is SEIS 633 or software engineering graduate courses?", top_k=5, mode="hybrid")
    assert res["results"]
    assert all("parent_text" in r and "human_label" in r for r in res["results"])
    assert any("College of Engineering" in r["academic_unit"] for r in res["results"])


def test_mcp_security_ssrf_and_domain_allowlist():
    # Blocked non-UST external domain
    ok, _ = ust_mcp_server.validate_official_url("https://evil.example.com/phish")
    assert not ok
    # Blocked SSRF loopback / private IP
    ok_ssrf, _ = ust_mcp_server.validate_official_url("http://127.0.0.1:8765/api/status")
    assert not ok_ssrf
    # Blocked authenticated portal
    ok_auth, _ = ust_mcp_server.validate_official_url("https://my.stthomas.edu/grades")
    assert not ok_auth
    # Allowed official public UST URL
    ok_good, _ = ust_mcp_server.validate_official_url("https://engineering.stthomas.edu/")
    assert ok_good


def test_mcp_real_jsonrpc_client_server_roundtrip():
    tools = mcp_client.list_mcp_tools(timeout=12.0)
    names = {t["name"] for t in tools}
    assert "search_university_website" in names
    assert "find_department_contact" in names
    assert "verify_official_contact" in names
    assert "get_academic_calendar" in names
    assert "search_campus_events" in names

    res = mcp_client.call_mcp_tool(
        "find_department_contact",
        {"topic_or_department": "I need help with F-1 visa OPT authorization"},
    )
    assert res["_mcp_meta"]["protocol"] == "mcp_stdio_jsonrpc"
    assert res["department"]["department_id"] == "oiss"
    assert res["department"]["official_email"] == "oiss@stthomas.edu"


def test_verified_contact_directory_and_routing():
    depts = contact_directory.list_departments()
    assert len(depts) >= 21

    # Engineering / mechanical engineering calculus routing
    r_eng = contact_directory.route_department("Can I study mechanical engineering without calculus?")
    assert r_eng["department"]["department_id"] == "engineering_grad"
    assert r_eng["department"]["official_email"] == "gradengineering@stthomas.edu"

    # Library routing
    r_lib = contact_directory.route_department("What is the library closing time today?")
    assert r_lib["department"]["department_id"] == "library"

    # Public Safety has no guessed email (None)
    ps = contact_directory.get_department("campus_safety")
    assert ps is not None and ps["official_email"] is None and ps["official_phone"]

    # Arbitrary recipient blocked
    ok, _, _ = contact_directory.is_verified_university_recipient("random@gmail.com")
    assert not ok
    ok_inj, _, _ = contact_directory.is_verified_university_recipient("gradadmissions@stthomas.edu\r\nBcc: evil@x.com")
    assert not ok_inj


def test_email_concierge_draft_hash_binding_header_injection_and_idempotency(isolated_env):
    client = TestClient(app.app)
    conv_id = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
    with db.connect() as conn:
        db.append_message(conn, "Chandu", "user", "I graduated in transportation design. Can I study mechanical engineering without calculus?", conversation_id=conv_id)

    # 1. Draft creation (never auto-sends)
    draft_resp = client.post(
        "/api/email/draft",
        json={"student": "Chandu", "conversation_id": conv_id},
    )
    assert draft_resp.status_code == 200
    draft = draft_resp.json()
    assert draft["to_email"] == "gradengineering@stthomas.edu"
    assert draft["status"] == "ready_for_review"
    assert len(google_client.google_client.sent_test_emails) == 0

    # 2. Arbitrary recipient injection blocked with 403
    bad_rec = client.patch(
        f"/api/email/draft/{draft['draft_id']}",
        json={"student": "Chandu", "to_email": "attacker@evil.example"},
    )
    assert bad_rec.status_code == 403

    # 3. Header injection blocked with 400
    bad_hdr = client.patch(
        f"/api/email/draft/{draft['draft_id']}",
        json={"student": "Chandu", "subject": "Hello\r\nBcc: evil@example.com"},
    )
    assert bad_hdr.status_code == 400

    # 4. Edit invalidates old draft_version_hash
    old_hash = draft["draft_version_hash"]
    edited = client.patch(
        f"/api/email/draft/{draft['draft_id']}",
        json={"student": "Chandu", "subject": "Mechanical Engineering Prerequisite Inquiry"},
    ).json()
    assert edited["draft_version_hash"] != old_hash

    stale_send = client.post(
        "/api/email/send",
        json={"student": "Chandu", "draft_id": draft["draft_id"], "draft_version_hash": old_hash},
    )
    assert stale_send.status_code == 409

    # 5. Cross-student send blocked with 403
    cross = client.post(
        "/api/email/send",
        json={"student": "Maya", "draft_id": draft["draft_id"], "draft_version_hash": edited["draft_version_hash"]},
    )
    assert cross.status_code == 403

    # 6. Approved send executes in Test Mode (simulated_test_mode) & duplicate send is idempotent
    sent1 = client.post(
        "/api/email/send",
        json={
            "student": "Chandu",
            "draft_id": draft["draft_id"],
            "draft_version_hash": edited["draft_version_hash"],
            "idempotency_key": "idem-key-1",
        },
    ).json()
    assert sent1["status"] == "simulated_test_mode"
    assert sent1["simulated"] is True
    assert sent1["idempotent_replay"] is False
    assert len(google_client.google_client.sent_test_emails) == 1

    sent2 = client.post(
        "/api/email/send",
        json={
            "student": "Chandu",
            "draft_id": draft["draft_id"],
            "draft_version_hash": edited["draft_version_hash"],
            "idempotency_key": "idem-key-1",
        },
    ).json()
    assert sent2["idempotent_replay"] is True
    assert len(google_client.google_client.sent_test_emails) == 1


def test_conversational_routing_greetings_escalation_and_draft_not_sent(isolated_env):
    client = TestClient(app.app)
    conv_id = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]

    # Simple greeting does NOT trigger document retrieval
    g = client.post("/chat", json={"student": "Chandu", "message": "Hi!", "conversation_id": conv_id}).json()
    assert g["knowledge_route"] == "greeting_or_social"
    assert g["citations"] == []

    # Restricted personal record request refuses private access & recommends right department
    r = client.post(
        "/chat",
        json={"student": "Chandu", "message": "Can you check my grades and financial aid balance?", "conversation_id": conv_id},
    ).json()
    assert r["knowledge_route"] == "restricted_individual"
    assert r["evidence_status"] == "human_review_required"
    assert r["recommended_department"] is not None

    # "Draft an email, but do not send it." creates a reviewable draft and sends ZERO emails
    d = client.post(
        "/chat",
        json={"student": "Chandu", "message": "Draft an email, but do not send it.", "conversation_id": conv_id},
    ).json()
    assert d["knowledge_route"] == "email_draft_request"
    assert d["email_draft"] is not None
    assert d["email_draft"]["status"] == "ready_for_review"
    assert len(google_client.google_client.sent_test_emails) == 0

    # Tool boundary still blocks LLM from calling send_approved_email directly
    allowed, _ = safety.is_tool_allowed_for_agent("send_approved_email")
    assert not allowed


def test_multicolumn_pdf_course_integrity_seis_631_and_633():
    """Verify page 47 two-column layout: SEIS 631 requires SEIS 603, SEIS 633 has Prerequisite: None."""
    c631 = rag.rag_index.lookup_course("SEIS 631")["matches"]
    c633 = rag.rag_index.lookup_course("SEIS 633")["matches"]
    assert c631 and c633
    assert "SEIS 603" in c631[0]["prerequisites"]
    assert c631[0]["credits"] == "3"
    assert c633[0]["prerequisites"].lower() == "none"
    assert c633[0]["credits"] == "3"
    assert c633[0]["page_start"] == 47


def test_clinic_appointment_not_hijacked_and_turn1_email_draft_captures_topic(isolated_env):
    """Verify S45 (clinic appointment) is NOT routed to advising scheduling and S47 Turn-1 draft has real topic."""
    assert customer_service.classify_knowledge_route(
        "I have a question about my immunization records and campus clinic appointment. Who should I contact?",
        [],
    ) != "scheduling"

    client = TestClient(app.app)
    conv_id = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
    d = client.post(
        "/chat",
        json={
            "student": "Chandu",
            "message": "I want to ask the School of Law admissions office about transferring into the J.D. program. Please draft an email to them, do not send it.",
            "conversation_id": conv_id,
        },
    ).json()
    assert d["email_draft"] is not None
    assert d["email_draft"]["to_email"] == "lawadmissions@stthomas.edu"
    assert "General University of St. Thomas inquiry" not in d["email_draft"]["subject"]
    assert "do not send" not in d["email_draft"]["body"].lower()
    assert len(google_client.google_client.sent_test_emails) == 0


def test_gemini_provider_status_and_cost_estimate_without_credentials(monkeypatch):
    import llm_provider

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    st = llm_provider.verify_gemini_availability(run_probe=False)
    assert st["configured"] is False
    assert st["status"] == "not_configured"
    assert st["preferred_cloud_llm"] == "gemini-helium"
    assert st["preferred_cloud_embedding"] == "gemini-embedding-2"
    est = llm_provider.estimate_indexing_and_eval_cost(chunk_count=4234, eval_turns=50)
    assert est["indexing"]["chunks"] == 4234
    assert est["total_estimated_standard_cost_usd"] > 0.0
