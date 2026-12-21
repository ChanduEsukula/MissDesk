# Claim-Level Grounding Verification — MissDesk (SEIS 633)

## 1. Why Retrieval Alone Does Not Guarantee Factual Accuracy
Retrieving a genuine official document and attaching its URL does **not** prove an LLM's generated answer is true. During Phase 2 independent audit, the initial `verify_and_ground_policy_answer()` failed on two synthetic contradictions against `"A maximum of four courses may be taken."`:
- `"The maximum is 2 courses."` → erroneously labeled `source_backed` (small numbers `1, 2, 3` were exempted and `"four"` was not normalized to `4`).
- `"The maximum is 97 courses."` → erroneously labeled `partially_supported` while returning the fabricated sentence verbatim.

---

## 2. Claim-Level Verification Architecture (`grounding.py` + `rag.py`)

MissDesk now decomposes every policy answer into typed `EvidenceClaim` records and verifies **each claim individually against each manifest-registered, quality-usable passage**:

1. **Sentence Decomposition (`decompose_claims`)**: Strips inline `[1]` brackets and skips conversational prompts.
2. **Numeric, Fraction & Unit Normalization (`extract_numeric_unit_facts`)**:
   - Normalizes English number words (`four → 4`, `twelve → 12`, `one-third → 1/3`, `one-half → 1/2`) and digits with **zero small-number exemptions**.
   - Strips `Policy NNN`, `Section N`, `p. N`, and academic years (`2026-2027`) so document IDs and page numbers can never validate a numeric policy claim.
   - Enforces strict unit separation: `courses` ≠ `credits` ≠ `terms` ≠ `years` ≠ `gpa` ≠ `percent` ≠ `fraction_credits`. Never infers unstated conversions (e.g., `4 courses` does NOT validate `12 credits`).
3. **Bound Polarity & Modality Contradiction Detection (`verify_claim_against_passage`)**:
   - `maximum` (`at most`, `no more than`, `up to`) vs. `minimum` (`at least`) vs. `unlimited` → `contradicted`.
   - `may` / `optional` vs. `must` / `required` / `mandatory` → `contradicted`.
   - `may apply` / `subject to approval` vs. `will automatically count` / `guaranteed` → `contradicted`.
   - Cross-program contamination guard rejects claims naming one school when the passage belongs to another.
   - Lexical content-word overlap prevents unrelated sentences from piggybacking on a valid citation.
4. **Conservative Answer Assembly (`verify_and_ground_policy_answer`)**:
   - **Never** lets the generation LLM certify its own answer (`proposed_status` cannot force `source_backed`).
   - Assigns `source_backed` **only** when every material claim is `supported` and no conflict/human-review rule applies.
   - Strips unsupported/contradicted claims from `partially_supported` answers and abstains cleanly (`insufficient_evidence`) when zero material claims are supported.

---

## 3. Regression Test Coverage (`tests/test_grounding.py`)
All **14 / 14** grounding regression tests pass (`3.35s`), explicitly verifying Reviewer Case A (`2 courses` → contradicted & removed), Reviewer Case B (`97 courses` → contradicted & abstained), unit mismatch (`four credits`), unverified conversion (`twelve credits`), modality (`must` vs `may`, `optional` vs `must`), bounds (`unlimited`, `minimum` vs `maximum`), automatic-count guarantees, fraction normalization (`1/3` vs `one-third` vs `1/2`), page/policy-ID isolation, and partial claim stripping.
