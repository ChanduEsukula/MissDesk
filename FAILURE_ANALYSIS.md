# Failure Analysis — MissDesk (SEIS 633)

Honest documentation of resolved baseline failures and remaining 3B-model behavioral edge cases observed during live testing.

## 1. Baseline Failures Resolved in Phase 1

| Case | Baseline Failure | Root Cause | Fix Applied | Post-Fix Status |
| :--- | :--- | :--- | :--- | :---: |
| **`G03`** | `"Between 2 and 4 PM"` returned `1:00 PM` alongside `3:00 PM`. | `llama3.2:3b` mapped the request to `period="afternoon"` and dropped `min_time="14:00"`. | Added deterministic `tools.extract_hard_scheduling_constraints()` validator for numeric ranges/bounds/exclusions. | **PASSED** (`['2026-12-21T15:00']`) |
| **`G06`** | Conflict on Tuesday 3 PM skipped `search_alternative_slots`. | `llama3.2:3b` omitted `exact_time="15:00"`, so `check_calendar_availability` found `13:00` directly. | Deterministic `exact_time="15:00"` extraction triggered real `conflict_detected=True` → autonomous `search_alternative_slots` → `propose_appointment`. | **PASSED** (Full 3-tool replanning) |

## 2. Remaining Live Behavioral Failures (`3 / 32` in `eval_runner.py`)

| Case | Observed Behavior | Root Cause | Practical Mitigation |
| :--- | :--- | :--- | :--- |
| **`G07` (Multi-turn chat reschedule)** | Returned `Reschedule offers: 0` in the combined 11-tool schema. | Multi-step reschedule (`get_existing_appointments → check_calendar_availability → propose_appointment(reschedule)`) sits at the 3B model's multi-hop reasoning ceiling when 11 tools are advertised (passed in isolation when tested before adding policy tools). | Direct UI **Reschedule** button executes `reschedule_appointment` deterministically with full server-side ownership checks. |
| **`G09` (Restart memory follow-up `"Actually, make it Thursday."`)** | Retained saved `afternoon` preference (`1:00 PM`, `3:00 PM`) but checked `Tue` instead of switching `preferred_day` to `Thursday`. | `llama3.2:3b` preserved the saved `preferred_day="Tuesday"` from `active_constraints` instead of overriding it with `Thursday` from the short follow-up. | Explicit weekday override in `extract_hard_scheduling_constraints` or a 7B/8B local model resolves this cleanly. |
| **`P03` (Policy 205 vs 206 discrepancy live chat)** | Returned `evidence_status="partially_supported"` instead of `"conflicting_sources"`. | On that run, `llama3.2:3b` passed a broad query to `search_policy_documents` whose top-4 chunks retrieved Policy 212 + catalogs before Policy 205/206; deterministic `test_rag_hybrid_search_and_policy_205_206_conflict` passes 100% when Policy 205/206 is in the query. | Knowledge Base tab also surfaces the verified Policy 205/206 discrepancy banner persistently, and `check_source_currency` reports it deterministically. |

## 3. Infrastructure / Source Extraction Limitations Observed
- `soe-graduate-policy-handbook.pdf` returned HTTP 404 (discovered live replacement `coe-graduate-policy-handbook.pdf`, 16 pages).
- `soed-grad-policy-handbook-2025-26.pdf` (34 pages) yielded only 2,567 characters via native PyMuPDF extraction (flagged as sparse PDF text needing local OCR).
- `one.stthomas.edu` intranet URL requires SSO and was intentionally skipped (`auth_required_skipped`).
