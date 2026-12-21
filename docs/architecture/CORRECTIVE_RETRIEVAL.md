# Corrective Retrieval (CRAG) — MissDesk

Implemented in `agentic_rag.py` (`EvidenceEvaluation`, `evaluate_evidence_sufficiency`, bounded corrective loop in `run_agentic_rag_turn`).

## Core Principle
Retrieving a topically related passage is **not** proof that the student's question was answered. For example, retrieving *"SEIS 633 is a required course in the MS AI program"* does **not** answer *"What are the prerequisites for SEIS 633?"*.

## Structured Evidence Evaluation (`EvidenceEvaluation`)
Evaluates every turn against:
- `requested_facts` vs `verified_facts` vs `missing_facts` vs `contradictory_facts`
- `relevant_source_ids`, `source_authority`, `academic_year_match`, `department_match`, `program_match`
- `evidence_sufficient`, `answer_complete`, and `recommended_next_action`

## Bounded Corrective Loop (Max 2 Corrective Rounds, Deduplicated Actions)
When `evidence_sufficient` is `False`:
1. **`corrective_course_lookup`:** Queries structured SQLite `courses` DB if prerequisite or credit facts are missing.
2. **`corrective_query_rewrite`:** Expands the search query with remembered `academic_program` + `missing_facts` and runs hybrid search.
3. **`corrective_mcp_fallback`:** Automatically invokes the live University Website MCP server (`search_university_website`, `get_academic_calendar`, or `search_campus_events`) for academic questions with incomplete local evidence.
4. **`clarify_or_escalate`:** Terminates gracefully with verified partial information and department contact options when the retrieval budget is exhausted.

## Verified Production Examples (`data/mandatory_25_production_results.json`)
- **Turn M07 (`Can I apply while taking Calculus I?`):** Local catalog lacked explicit in-progress Calculus I admission guidance → automatically triggered `corrective_mcp_fallback` (`search_university_website` + `sitemap.xml` + `engineering.stthomas.edu`).
- **Turn M08 (`How much will graduate tuition cost next fall?`):** Triggered `corrective_query_rewrite` + live MCP sitemap discovery, which located the real live `https://www.stthomas.edu/about/departments/business-office/tuition-fees-charges-related-payment-options/26-27-tuition-fees/index.html` page (HTTP 200 OK).
