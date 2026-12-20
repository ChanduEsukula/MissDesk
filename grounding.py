"""Claim-level deterministic evidence verification for grounded RAG answers.

Replaces naive substring numeric matching with per-claim, per-passage verification:
- Typed EvidenceClaim records with verification_status and explanation
- Full numeric & fraction normalization (no small-number exemptions)
- Strict unit distinction (courses vs credits vs terms vs years vs GPA vs %)
- Bound polarity (maximum vs minimum vs unlimited)
- Modality & obligation (may/optional vs must/required/mandatory)
- Eligibility vs automatic approval ('may apply' vs 'automatically count')
- Cross-program contamination guard
- Conservative assembly: strips unsupported/contradicted claims or abstains
"""
import re
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

import policy_scope

ClaimVerificationStatus = Literal[
    "supported",
    "unsupported",
    "contradicted",
    "insufficient_evidence",
    "conflicting_evidence",
    "requires_human_review",
]

ClaimType = Literal[
    "numeric_limit",
    "modality_requirement",
    "eligibility_applicability",
    "general_policy",
]


class EvidenceClaim(BaseModel):
    claim_id: str
    claim_text: str
    claim_type: ClaimType
    academic_unit: str = "University-Wide"
    applicable_program: str = "Graduate Programs"
    supporting_chunk_ids: List[str] = Field(default_factory=list)
    supporting_document_ids: List[str] = Field(default_factory=list)
    verification_status: ClaimVerificationStatus
    verification_method: str = "deterministic_claim_alignment"
    explanation: str = ""
    requires_human_review: bool = False


WORD_TO_NUM: Dict[str, float] = {
    "zero": 0.0,
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
    "eleven": 11.0,
    "twelve": 12.0,
    "thirteen": 13.0,
    "fourteen": 14.0,
    "fifteen": 15.0,
    "sixteen": 16.0,
    "eighteen": 18.0,
    "twenty": 20.0,
    "twenty-four": 24.0,
    "thirty": 30.0,
    "thirty-six": 36.0,
    "forty": 40.0,
    "fifty": 50.0,
    "sixty": 60.0,
    "one-third": 1.0 / 3.0,
    "one third": 1.0 / 3.0,
    "two-thirds": 2.0 / 3.0,
    "two thirds": 2.0 / 3.0,
    "one-half": 0.5,
    "one half": 0.5,
    "half": 0.5,
    "one-quarter": 0.25,
    "one quarter": 0.25,
}

UNIT_CANONICAL: Dict[str, str] = {
    "course": "courses",
    "courses": "courses",
    "class": "courses",
    "classes": "courses",
    "credit": "credits",
    "credits": "credits",
    "credit hour": "credits",
    "credit hours": "credits",
    "semester hour": "credits",
    "semester hours": "credits",
    "term": "terms",
    "terms": "terms",
    "semester": "terms",
    "semesters": "terms",
    "year": "years",
    "years": "years",
    "gpa": "gpa",
    "%": "percent",
    "percent": "percent",
    "percentage": "percent",
}

STOPWORDS = frozenset(
    {
        "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
        "to", "of", "in", "on", "at", "for", "with", "by", "from", "as",
        "that", "this", "these", "those", "it", "its", "or", "and", "but",
        "if", "then", "than", "into", "about", "their", "they", "them",
        "you", "your", "we", "our", "student", "students", "university",
        "st", "thomas", "graduate", "program", "programs", "policy",
    }
)

ACADEMIC_UNIT_MENTIONS = [
    ("school of law", "School of Law"),
    ("school of education", "School of Education"),
    ("college of engineering", "College of Engineering"),
    ("opus college of business", "Opus College of Business"),
    ("school of social work", "School of Social Work"),
    ("school of nursing", "Susan S. Morrison School of Nursing"),
    ("public health", "Public Health (MPH)"),
    ("professional psychology", "Graduate School of Professional Psychology"),
    ("school of divinity", "Saint Paul Seminary School of Divinity"),
    ("college of arts and sciences", "College of Arts and Sciences"),
]

CONVERSATIONAL_SKIP_RE = re.compile(
    r"^(?:would you like|please let me know|feel free to|if you would like to schedule|i can also help)",
    re.I,
)


def strip_inline_citations(text: str) -> str:
    text = re.sub(r"(?i)\b(?:according to|as (?:stated|noted) in|based on|see)\s+(?:passage[s]?\s+)?\[\d+\](?:[ ,]*(?:and )?\[\d+\])*[,]?\s*", "", text or "")
    text = re.sub(r"\b[Pp]assages?\s*\[\d+\]\s+(?:states?|mentions?|says?)\s+(?:that\s+)?", "", text)
    text = re.sub(r"\s*\[\d+\]", "", text)
    return re.sub(r"\s+([,.!?])", r"\1", text).strip()


def decompose_claims(answer_text: str) -> List[str]:
    """Split a draft answer into clean sentence-level factual claims."""
    cleaned = strip_inline_citations(answer_text)
    if not cleaned:
        return []
    raw_sentences = re.split(r"(?<!\bSt\.)(?<!\b[A-Z]\.)(?<=[.!?])\s+|\n+", cleaned)
    claims: List[str] = []
    for s in raw_sentences:
        s = s.strip(" -•\t")
        if len(s) < 8:
            continue
        if CONVERSATIONAL_SKIP_RE.match(s):
            continue
        if s.endswith("?") and len(s.split()) <= 12:
            continue
        claims.append(s)
    return claims


def _detect_bound_qualifier(window: str) -> str:
    w = window.lower()
    if re.search(r"\b(?:minimum|at\s+least|no\s+fewer\s+than|no\s+less\s+than)\b", w):
        return "minimum"
    if re.search(r"\b(?:maximum|at\s+most|no\s+more\s+than|up\s+to|limit(?:ed)?\s+to|ceiling|cap)\b", w):
        return "maximum"
    return "unspecified"


def extract_numeric_unit_facts(text: str) -> List[Dict[str, Any]]:
    """Extract normalized (value, unit, qualifier) tuples from prose ONLY (ignoring Policy NNN IDs)."""
    # Remove explicit "Policy 205" / "Section 3" / "p. 12" / "AY 2026-2027" references so IDs never masquerade as limits
    scrubbed = re.sub(r"\b(?:policy|section|article|page|pp?\.?|ay)\s*\d+(?:\.\d+)?(?:-\d+)?\b", " ", text or "", flags=re.I)
    scrubbed = re.sub(r"\b20\d{2}\s*[-–]\s*20?\d{2}\b", " ", scrubbed)
    scrubbed = re.sub(r"\b(?:19|20)\d{2}\b", " ", scrubbed)

    facts: List[Dict[str, Any]] = []

    # 1. Fractions with optional 'of ... credits' (e.g. "1/3 of total credits", "one-third of total credits")
    frac_pat = re.compile(
        r"\b(one[- ]third|two[- ]thirds|one[- ]half|one[- ]quarter|half|\d+\s*/\s*\d+)\b(?:\s+of\s+(?:total\s+)?(credits?|courses?|degree|certificate))?",
        re.I,
    )
    for m in frac_pat.finditer(scrubbed):
        raw = m.group(1).lower().strip()
        if "/" in raw:
            num, den = [float(x.strip()) for x in raw.split("/", 1)]
            val = num / den if den else 0.0
        else:
            val = WORD_TO_NUM.get(raw.replace("-", " "), WORD_TO_NUM.get(raw, 0.0))
        ctx_before = scrubbed[max(0, m.start() - 45) : m.end() + 25]
        unit = "fraction_credits" if (m.group(2) and "credit" in m.group(2).lower()) else "fraction"
        facts.append({"value": round(val, 4), "unit": unit, "qualifier": _detect_bound_qualifier(ctx_before), "raw": m.group(0)})

    # 2. Numeric value (digit or English word) + explicit unit (courses, credits, terms, years, %, GPA)
    num_words = "|".join(sorted((k for k in WORD_TO_NUM if "-" not in k and " " not in k), key=len, reverse=True))
    unit_words = r"credit\s+hours?|semester\s+hours?|courses?|classes?|credits?|terms?|semesters?|years?|percent(?:age)?|%|gpa"
    pat = re.compile(
        rf"(?<!/)\b(\d+(?:\.\d+)?(?!\s*/\s*\d)|{num_words})\s+(?:[a-z-]+\s+){{0,2}}({unit_words})\b",
        re.I,
    )
    for m in pat.finditer(scrubbed):
        raw_num = m.group(1).lower()
        raw_unit = re.sub(r"\s+", " ", m.group(2).lower().strip())
        val = float(raw_num) if re.match(r"^\d", raw_num) else WORD_TO_NUM.get(raw_num, -1.0)
        if val < 0:
            continue
        unit = UNIT_CANONICAL.get(raw_unit, raw_unit)
        ctx = scrubbed[max(0, m.start() - 45) : m.end() + 25]
        facts.append({"value": round(val, 4), "unit": unit, "qualifier": _detect_bound_qualifier(ctx), "raw": m.group(0)})

    # 3. GPA preceded by label: "GPA of 3.0" / "minimum GPA 2.75"
    for m in re.finditer(r"\bgpa\s+(?:of\s+)?(\d\.\d{1,2})\b", scrubbed, re.I):
        ctx = scrubbed[max(0, m.start() - 35) : m.end() + 20]
        facts.append({"value": round(float(m.group(1)), 4), "unit": "gpa", "qualifier": _detect_bound_qualifier(ctx), "raw": m.group(0)})

    return facts


def _content_tokens(text: str) -> set:
    toks = re.findall(r"[a-z]{3,}", (text or "").lower())
    return {t for t in toks if t not in STOPWORDS}


def _detect_modality(text: str) -> str:
    t = (text or "").lower()
    if re.search(r"\b(?:optional|not\s+required|no\s+approval\s+(?:is\s+)?(?:needed|required)|need\s+not)\b", t):
        return "optional"
    if re.search(r"\b(?:must|required|mandatory|shall\s+obtain|have\s+to)\b", t):
        return "mandatory"
    if re.search(r"\b(?:may|can|allowed|permitted|eligible)\b", t):
        return "permissive"
    return "neutral"


def _detect_unlimited(text: str) -> bool:
    return bool(re.search(r"\b(?:unlimited|no\s+limit|without\s+limit|as\s+many\s+as\s+they\s+want)\b", text or "", re.I))


def _detect_automatic_guarantee(text: str) -> bool:
    return bool(
        re.search(
            r"\b(?:automatically\s+count|automatically\s+apply|definitely\s+count|guaranteed\s+to\s+count|all\s+coursework\s+will\s+(?:automatically\s+)?count|guaranteed\s+admission|guaranteed\s+scholarship)\b",
            text or "",
            re.I,
        )
    )


def _detect_named_unit(text: str) -> Optional[str]:
    low = (text or "").lower()
    for phrase, canonical in ACADEMIC_UNIT_MENTIONS:
        if phrase in low:
            return canonical
    return None


def verify_claim_against_passage(claim_text: str, passage: Dict[str, Any]) -> Tuple[ClaimVerificationStatus, str]:
    """Verify a single factual claim against a single retrieved passage."""
    p_text = passage.get("text", "")
    if not p_text.strip():
        return "insufficient_evidence", "Passage text is empty."

    # 0. Cross-program contamination guard
    claimed_unit = _detect_named_unit(claim_text)
    p_unit = passage.get("academic_unit", "University-Wide")
    if claimed_unit and p_unit.lower() != "university-wide" and claimed_unit.lower() not in p_unit.lower():
        return "unsupported", f"Claim references '{claimed_unit}', but passage belongs to '{p_unit}'."

    named = set(policy_scope.programs(policy_scope.normalize(claim_text)))
    if named:
        context = " ".join(passage.get(k) or "" for k in ("academic_unit", "applicable_program", "title", "text"))
        if not named.issubset(policy_scope.programs(policy_scope.normalize(context))):
            return "unsupported", "The cited passage does not cover the named program."
    # A scoped negative statement (e.g. "not guaranteed admission") is
    # different from a guarantee. Reject polarity inversions before overlap.
    for phrase in ("eligible for", "guaranteed admission", "required to", "allowed to"):
        if phrase in claim_text.lower() and phrase in p_text.lower():
            negated = r"\bnot\s+" + phrase
            if bool(re.search(negated, claim_text, re.I)) != bool(re.search(negated, p_text, re.I)):
                return "contradicted", "Eligibility or obligation is reversed."
    # 1. Unlimited vs capped contradiction
    p_facts = extract_numeric_unit_facts(p_text)
    if _detect_unlimited(claim_text):
        if any(f["qualifier"] == "maximum" for f in p_facts) or re.search(r"\b(?:maximum|no\s+more\s+than|up\s+to|limit)\b", p_text, re.I):
            return "contradicted", "Claim states 'unlimited', contradicting an explicit limit in the passage."
        return "unsupported", "Passage does not state unlimited eligibility."

    # 2. Eligibility ('may apply') vs Automatic approval ('automatically count')
    if _detect_automatic_guarantee(re.sub(r"\bnot guaranteed admission\b", "", claim_text, flags=re.I)):
        if re.search(r"\b(?:may\s+apply|subject\s+to|approval|petition|discretion|not\s+guaranteed)\b", p_text, re.I):
            return "contradicted", "Claim asserts automatic/guaranteed credit or admission, contradicting conditional 'may apply'/approval language."
        return "unsupported", "Passage does not guarantee automatic applicability or approval."

    # 3. Numeric + Unit + Bound verification
    c_facts = extract_numeric_unit_facts(claim_text)
    if c_facts:
        for cf in c_facts:
            same_unit = [pf for pf in p_facts if pf["unit"] == cf["unit"]]
            if not same_unit:
                # Check if passage has a numeric limit in a DIFFERENT unit (e.g. courses vs credits)
                if p_facts:
                    other_units = sorted({pf["unit"] for pf in p_facts})
                    return (
                        "unsupported",
                        f"Claim specifies {cf['value']} {cf['unit']}, but passage only specifies unit(s) {other_units} without an explicit conversion.",
                    )
                return "unsupported", f"Numeric claim '{cf['raw']}' has no matching numeric+unit evidence in this passage."

            exact_match = [pf for pf in same_unit if abs(pf["value"] - cf["value"]) < 0.015]
            if not exact_match:
                p_vals = [pf["value"] for pf in same_unit]
                return (
                    "contradicted",
                    f"Claim states {cf['value']} {cf['unit']}, contradicting passage value(s) {p_vals} {cf['unit']}.",
                )

            # Check maximum vs minimum bound polarity
            if cf["qualifier"] in ("maximum", "minimum"):
                p_quals = {pf["qualifier"] for pf in exact_match if pf["qualifier"] != "unspecified"}
                if p_quals and cf["qualifier"] not in p_quals:
                    return (
                        "contradicted",
                        f"Claim states '{cf['qualifier']}' for {cf['value']} {cf['unit']}, contradicting passage bound {sorted(p_quals)}.",
                    )

    # 4. Modality & Obligation polarity (may vs must, mandatory vs optional)
    c_mod = _detect_modality(claim_text)
    p_mod = _detect_modality(p_text)
    if c_mod == "mandatory" and p_mod == "permissive":
        return "contradicted", "Claim uses mandatory language ('must'/'required'), contradicting permissive ('may') wording in passage."
    if c_mod == "optional" and p_mod == "mandatory":
        return "contradicted", "Claim states requirement is 'optional', contradicting mandatory ('must'/'required') wording in passage."

    # 5. Content-word alignment (prevents unrelated claims from piggybacking on a retrieved citation)
    c_toks = _content_tokens(claim_text)
    p_toks = _content_tokens(p_text)
    if not c_toks:
        return "insufficient_evidence", "Claim has insufficient factual content tokens."
    overlap = c_toks & p_toks
    ratio = len(overlap) / max(1, len(c_toks))
    if c_facts and ratio >= 0.25:
        return "supported", f"Numeric+unit facts and {len(overlap)}/{len(c_toks)} content terms verified against passage."
    if not c_facts and ratio >= 0.40 and len(overlap) >= 2:
        return "supported", f"Claim aligned with {len(overlap)}/{len(c_toks)} content terms in passage."
    return "unsupported", f"Insufficient lexical/semantic alignment with passage ({len(overlap)}/{len(c_toks)} terms matched)."


def classify_claim_type(claim_text: str) -> ClaimType:
    if extract_numeric_unit_facts(claim_text) or _detect_unlimited(claim_text):
        return "numeric_limit"
    if _detect_automatic_guarantee(claim_text) or re.search(r"\b(?:apply\s+toward|transfer|eligible|non-degree)\b", claim_text, re.I):
        return "eligibility_applicability"
    if _detect_modality(claim_text) in ("mandatory", "optional"):
        return "modality_requirement"
    return "general_policy"


def verify_claims_against_corpus(
    draft_answer: str,
    retrieved: List[Dict[str, Any]],
    valid_docs: Dict[str, Dict[str, Any]],
) -> List[EvidenceClaim]:
    """Decompose draft_answer into claims and verify each against valid, manifest-registered passages."""
    claim_texts = decompose_claims(draft_answer)
    # Filter to manifest-registered, adequately extracted passages only
    valid_passages = [
        p for p in retrieved
        if p.get("document_id") in valid_docs
        and valid_docs[p["document_id"]].get("extraction_status") == "ok"
        and valid_docs[p["document_id"]].get("quality_usable", True)
    ]

    results: List[EvidenceClaim] = []
    for idx, ctext in enumerate(claim_texts, start=1):
        ctype = classify_claim_type(ctext)
        supported_chunks: List[str] = []
        supported_docs: List[str] = []
        contradictions: List[str] = []
        explanations: List[str] = []
        unit_found = "University-Wide"
        prog_found = "Graduate Programs"

        for p in valid_passages:
            st, exp = verify_claim_against_passage(ctext, p)
            if st == "supported":
                supported_chunks.append(p["chunk_id"])
                if p["document_id"] not in supported_docs:
                    supported_docs.append(p["document_id"])
                unit_found = p.get("academic_unit", unit_found)
                prog_found = p.get("applicable_program", prog_found)
                explanations.append(exp)
            elif st == "contradicted":
                contradictions.append(f"[{p['document_id']}] {exp}")
            else:
                explanations.append(exp)

        if contradictions and not supported_chunks:
            final_st: ClaimVerificationStatus = "contradicted"
            final_exp = "; ".join(contradictions[:2])
        elif contradictions and supported_chunks:
            final_st = "conflicting_evidence"
            final_exp = f"Supported by {supported_docs} but contradicted: {contradictions[0]}"
        elif supported_chunks:
            final_st = "supported"
            final_exp = explanations[0]
        else:
            final_st = "unsupported"
            final_exp = explanations[0] if explanations else "No verified passage supports this claim."

        results.append(
            EvidenceClaim(
                claim_id=f"C{idx:02d}",
                claim_text=ctext,
                claim_type=ctype,
                academic_unit=unit_found,
                applicable_program=prog_found,
                supporting_chunk_ids=supported_chunks,
                supporting_document_ids=supported_docs,
                verification_status=final_st,
                verification_method="deterministic_numeric_modality_alignment",
                explanation=final_exp,
                requires_human_review=(final_st in ("contradicted", "conflicting_evidence")),
            )
        )
    return results
