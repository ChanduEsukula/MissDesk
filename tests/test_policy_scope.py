"""Regression coverage for conversational policy retrieval and answer quality."""
from dataclasses import asdict

import pytest

import grounding
import policy_scope as ps
import rag


def after(message):
    scope = ps.resolve(message, [])
    return [{"role": "assistant", "metadata": {"policy_scope": asdict(scope)}}]


@pytest.mark.parametrize("spelling", ["course", "coruse"])
def test_followup_retains_program_without_reusing_an_unrelated_query(spelling):
    history = after("Can I take one graduate software class as a non-degree student?")
    q = f"Can I take a {spelling} and not get a degree?"
    scope = ps.resolve(q, history)
    assert scope.source == "seis-take-single-class"
    assert "course" in scope.query(q)
    assert "limit" not in scope.query(q)
    assert ps.resolve("How many of those classes?", history).focus == "limit"
    assert ps.resolve("How many non-degree courses?", []).program == ""


def test_switching_program_or_topic_overrides_memory():
    history = after("How many non-degree software classes can I take?")
    assert ps.resolve("What about MSW?", history).source == "ssw-nondegree-web"
    assert ps.resolve("What about MSW?", history).focus == "limit"
    assert ps.resolve("What about auditing a course?", history).topic == "auditor"
    assert ps.resolve("Can I book a meeting?", history) == ps.Scope()
    assert not ps.resolve("What about nursing?", history).program
    assert ps.resolve("What about my tuition?", history).topic == "tuition"


def test_scoped_search_uses_current_evidence_and_can_abstain():
    scope = ps.resolve("How many non-degree graduate software classes?", [])
    question = "What is the limit?"
    page = dict(document_id=scope.source, chunk_id="example", academic_unit="College of Engineering",
                applicable_program="Software", section="Non-degree", page_start=1, page_end=1,
                text="Non-degree students may take a maximum of three graduate courses.")
    answer, _ = rag.synthesize_grounded_answer(question, [page], scope=scope)
    assert "three graduate courses" in answer.answer
    assert answer.citations[0].excerpt == page["text"]
    assert ps.extract(question, scope, dict(page, injection_sanitized=True)) is None
    assert ps.extract(question, scope, dict(page, document_id="ssw-nondegree-web")) is None
    missing, _ = rag.synthesize_grounded_answer(question, [], scope=scope)
    assert not missing.citations and missing.evidence_status == "insufficient_evidence"


def test_wrong_program_and_reversed_eligibility_cannot_be_supported():
    page = {"text": "Counseling Psychology students can apply nine credits."}
    assert grounding.verify_claim_against_passage(
        "Software students can apply nine credits in Counseling Psychology.", page
    )[0] != "supported"
    assert grounding.verify_claim_against_passage(
        "Students are eligible for federal financial aid.",
        {"text": "Students are not eligible for federal financial aid."},
    )[0] == "contradicted"


def test_citation_cleanup_and_abbreviations():
    claims = grounding.decompose_claims(
        "According to [1] and [2], Applicants need a U.S. degree. "
        "St. Thomas accepts applications [3]."
    )
    assert claims == ["Applicants need a U.S. degree.", "St. Thomas accepts applications."]


def test_ambiguous_limit_asks_for_program():
    question = "How many non-degree credits may I take?"
    result, _ = rag.synthesize_grounded_answer(question, [], scope=ps.resolve(question, []))
    assert "Which graduate program" in result.answer
    assert not result.citations
    assert result.evidence_status != "source_backed"
