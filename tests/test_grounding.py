"""Claim-level grounding & numeric/semantic verification regression tests (Phase 2 audit)."""
import pytest

import rag


def _make_chunk(
    text: str,
    doc_id: str = "coe-grad-policy-handbook-current",
    title: str = "College of Engineering Graduate Policy Handbook (Current)",
    unit: str = "College of Engineering",
    page: int = 5,
):
    return {
        "chunk_id": f"{doc_id}::p{page}-p{page}::c0",
        "document_id": doc_id,
        "title": title,
        "academic_unit": unit,
        "applicable_program": unit,
        "section": "Graduate Non-Degree Policy",
        "page_start": page,
        "page_end": page,
        "source_url": "https://engineering.stthomas.edu/_media-library/_documents/pdfs/coe-graduate-policy-handbook.pdf",
        "academic_year": "2026-2027",
        "text": text,
        "excerpt": text,
        "retrieval_score": 0.031,
    }


def test_repro_reviewer_case_a_wrong_small_number_contradicted():
    chunk = _make_chunk("A maximum of four courses may be taken.")
    res = rag.verify_and_ground_policy_answer("How many courses?", "The maximum is 2 courses.", [chunk])
    assert res.evidence_status in ("insufficient_evidence", "conflicting_sources")
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in res.claims)
    assert "2 courses" not in res.answer.lower()


def test_repro_reviewer_case_b_wrong_large_number_contradicted():
    chunk = _make_chunk("A maximum of four courses may be taken.")
    res = rag.verify_and_ground_policy_answer("How many courses?", "The maximum is 97 courses.", [chunk])
    assert res.evidence_status == "insufficient_evidence"
    assert res.evidence_status != "partially_supported"
    assert any(c.verification_status == "contradicted" for c in res.claims)
    assert "97 courses" not in res.answer.lower()


def test_four_courses_supported():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("How many graduate courses?", "Students may take four graduate courses.", [chunk])
    assert res.evidence_status == "source_backed"
    assert len(res.claims) >= 1 and all(c.verification_status == "supported" for c in res.claims)


def test_two_courses_at_most_contradicted():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("How many graduate courses?", "Students may take two graduate courses at most.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in res.claims)


def test_courses_vs_credits_unit_mismatch_rejected():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("How many graduate credits?", "Students may take four graduate credits.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status in ("unsupported", "contradicted") for c in res.claims)


def test_unverified_course_to_credit_conversion_rejected():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("How many credits?", "Students may take twelve graduate credits.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status in ("unsupported", "contradicted") for c in res.claims)


def test_optional_may_vs_mandatory_must_contradicted():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("Must I take four?", "Students must take four graduate courses.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in res.claims)


def test_maximum_vs_unlimited_contradicted():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("Is there a limit?", "Students may take unlimited graduate courses.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in res.claims)


def test_maximum_vs_minimum_contradicted():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    res = rag.verify_and_ground_policy_answer("What is the limit?", "Students may take a minimum of four graduate courses.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in res.claims)


def test_may_apply_vs_automatically_count_rejected():
    chunk = _make_chunk("Coursework may apply toward a future degree.")
    res = rag.verify_and_ground_policy_answer(
        "Will it count?", "All coursework will automatically count toward the degree.", [chunk]
    )
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status in ("unsupported", "contradicted") for c in res.claims)


def test_mandatory_advisor_approval_vs_optional_contradicted():
    chunk = _make_chunk("Students must obtain advisor approval.")
    res = rag.verify_and_ground_policy_answer("Do I need approval?", "Advisor approval is optional.", [chunk])
    assert res.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in res.claims)


def test_fraction_normalization_supported_and_contradicted():
    chunk = _make_chunk("No more than one-third of total credits may apply toward a graduate degree.")
    ok = rag.verify_and_ground_policy_answer("What is the credit limit?", "No more than 1/3 of total credits may apply toward a graduate degree.", [chunk])
    assert ok.evidence_status == "source_backed"
    bad = rag.verify_and_ground_policy_answer("What is the credit limit?", "No more than 1/2 of total credits may apply toward a graduate degree.", [chunk])
    assert bad.evidence_status != "source_backed"
    assert any(c.verification_status == "contradicted" for c in bad.claims)


def test_number_only_in_page_or_policy_id_does_not_support_claim():
    chunk = _make_chunk(
        "Admission requires a bachelor's degree from an accredited institution.",
        doc_id="ust-policy-205",
        title="Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205)",
        unit="University-Wide",
        page=4,
    )
    res_page = rag.verify_and_ground_policy_answer("How many courses?", "Students may take 4 courses.", [chunk])
    assert res_page.evidence_status != "source_backed"
    res_pid = rag.verify_and_ground_policy_answer("How many credits?", "Students may take 205 credits.", [chunk])
    assert res_pid.evidence_status != "source_backed"


def test_partial_support_strips_unsupported_claim():
    chunk = _make_chunk("Students may take a maximum of four graduate courses.")
    draft = "Students may take four graduate courses. Tuition is completely free for all applicants."
    res = rag.verify_and_ground_policy_answer("Courses and tuition?", draft, [chunk])
    assert res.evidence_status == "partially_supported"
    assert "four graduate courses" in res.answer.lower()
    assert "tuition is completely free" not in res.answer.lower()
