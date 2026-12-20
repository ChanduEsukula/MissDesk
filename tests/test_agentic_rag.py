"""Tests for Adaptive + Corrective Agentic RAG, Gemini Embedding 2 formatting, and Production /chat Course DB."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

import agentic_rag
import app
import db
import google_client
import llm_provider
import rag


@pytest.fixture
def isolated_env(tmp_path):
    old_db = db.get_db_path()
    old_app_db = app.DB
    test_db = tmp_path / "test_agentic.sqlite"
    db.set_db_path(test_db)
    app.DB = test_db
    google_client.google_client.reset_test_state()
    yield test_db
    db.set_db_path(old_db)
    app.DB = old_app_db
    google_client.google_client.reset_test_state()


def test_gemini_embedding_2_asymmetric_formatting_and_validation():
    assert llm_provider.format_gemini_query("SEIS 633 prerequisites") == "task: search result | query: SEIS 633 prerequisites"
    assert llm_provider.format_gemini_document("CoE Catalog", "SEIS 633 has no prerequisites.") == "title: CoE Catalog | text: SEIS 633 has no prerequisites."

    # Independent Content objects (never merged into 1 document)
    contents = llm_provider._build_independent_contents(["doc A", "doc B", "doc C"])
    assert len(contents) == 3

    # Vector validation passes on unit-normalized finite matrix and rejects NaN / count mismatch / zero norm
    good = np.eye(3, dtype="float32")
    rep = llm_provider.validate_embedding_matrix(good, expected_count=3, expected_dim=3)
    assert rep["unit_normalized"] is True and rep["all_finite"] is True

    with pytest.raises(ValueError):
        llm_provider.validate_embedding_matrix(good, expected_count=2, expected_dim=3)
    bad_nan = good.copy()
    bad_nan[0, 0] = np.nan
    with pytest.raises(ValueError):
        llm_provider.validate_embedding_matrix(bad_nan, expected_count=3, expected_dim=3)


def test_gemini_helium_pricing_and_unknown_model_reporting():
    # Official standard pricing: Gemini Helium $1.50/$7.50 per 1M; Gemini Embedding 2 $0.20 per 1M
    assert llm_provider.estimate_cost_usd("gemini-helium", 1_000_000, 1_000_000) == 9.0
    assert llm_provider.estimate_cost_usd("gemini-embedding-2", 1_000_000, 0) == 0.2
    # Unknown model must return None (never silently $0.00)
    assert llm_provider.estimate_cost_usd("unknown-future-model-x", 500_000, 100_000) is None


def test_structured_course_lookup_variations_and_prerequisite_statuses():
    for variant in ("SEIS 633", "SEIS633", "seis-633", "Agentic AI"):
        res = rag.rag_index.lookup_course(variant)
        assert res["status"] == "exact_match", f"Failed on variant {variant}"
        m = res["matches"][0]
        assert m["course_code"] == "SEIS 633"
        assert m["credits"] == "3"
        assert m["prerequisite_status"] == "explicit_no_prerequisites"
        assert m["page_start"] == 47

    # Abbreviated course number with conversation prefix
    res_ctx = rag.rag_index.lookup_course("What do I need before taking 631?", context_prefix="SEIS")
    assert res_ctx["status"] == "exact_match"
    assert res_ctx["matches"][0]["course_code"] == "SEIS 631"
    assert res_ctx["matches"][0]["prerequisite_status"] == "prerequisite_listed"
    assert "SEIS 603" in res_ctx["matches"][0]["prerequisites"]


def test_corrective_rag_triggers_mcp_fallback_on_missing_facts(isolated_env):
    """Verify EvidenceEvaluation detects missing facts and selects corrective actions cleanly."""
    plan = agentic_rag.TurnPlan(
        primary_intent="course_lookup",
        requested_facts=["prerequisites"],
        course_codes=["SEIS 633"],
        required_tools=["search_policy_documents"],
    )
    # Related passage that does NOT answer prerequisite -> must NOT be sufficient
    ev1 = agentic_rag.evaluate_evidence_sufficiency(
        plan=plan,
        course_records=[],
        rag_passages=[{"document_id": "coe-grad-course-catalog", "text": "SEIS 633 is a required course in the MS AI program."}],
        mcp_results=[],
        attempted_actions=[],
    )
    assert ev1.evidence_sufficient is False
    assert "prerequisites" in ev1.missing_facts
    assert ev1.recommended_next_action == "corrective_course_lookup"

    # Once structured course record is retrieved -> sufficient!
    c633 = rag.rag_index.lookup_course("SEIS 633")["matches"]
    ev2 = agentic_rag.evaluate_evidence_sufficiency(
        plan=plan,
        course_records=c633,
        rag_passages=[],
        mcp_results=[],
        attempted_actions=["corrective_course_lookup"],
    )
    assert ev2.evidence_sufficient is True
    assert ev2.missing_facts == []


def test_production_chat_connects_structured_course_db_and_memory(isolated_env):
    """Verify actual /chat endpoint uses structured SQLite course DB (not just isolated helper tests)."""
    client = TestClient(app.app)
    conv_id = client.post("/api/conversations/new", json={"student": "Chandu"}).json()["conversation_id"]
    r = client.post(
        "/chat",
        json={"student": "Chandu", "message": "What are the prerequisites for SEIS 633?", "conversation_id": conv_id},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["knowledge_route"] == "agentic_corrective_rag"
    assert d["agentic_telemetry"]["course_records_count"] >= 1
    assert any(t["tool_name"] == "lookup_course" for t in d["detailed_trace"])
    assert "no prerequisite" in d["reply"].lower() or "none" in d["reply"].lower()
    assert "603" not in d["reply"]
