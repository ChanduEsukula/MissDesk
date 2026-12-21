# Requirements Traceability Matrix — MissDesk (SEIS 633)

| Requirement Area | Key Implementation Files | Verification Method |
| :--- | :--- | :--- |
| **Phase 1: Fix G03, G06, G07 Scheduling Failures** | `tools.py` (`extract_hard_scheduling_constraints`), `agent.py` (visit ID & slot grounding, `MAX_REACT_ITERATIONS=6`) | `tests/test_missdesk.py`, `eval_runner.py` (`G03`, `G06`, `G07`) |
| **Phase 2: Official UST Policy Discovery & Inventory** | `ingest_policies.py`, `source_manifest.json`, `SOURCE_INVENTORY.md` | Live ingestion of 24/26 official sources (563 pages) + PyMuPDF Policy 205/206 diff |
| **Phase 3: Local Hybrid RAG Pipeline** | `rag.py` (`PolicyRAGIndex`, FAISS + SQLite FTS5 + RRF, `BAAI/bge-small-en-v1.5`) | `tests/test_missdesk.py`, `eval_runner.py` (10-query RAG ablation + `P01–P15`) |
| **Grounded Citations & Verification** | `rag.py` (`verify_and_ground_policy_answer`, `GroundedPolicyAnswer`, 7 evidence statuses) | `test_rag_prompt_injection_sanitization_and_fabricated_citation_rejection`, `P01–P09` |
| **Phase 4: Upgraded LangGraph ReAct Agent** | `agent.py`, `tools.py` (10 agent tools + 5 server-side consequential tools) | `check.py`, `tests/test_missdesk.py`, `eval_runner.py` |
| **Phase 5: Student Conversation PDF Transcript** | `pdf_export.py`, `db.py` (`conversations`), `app.py` (`/api/conversations/{id}/pdf`) | `test_pdf_transcript_multipage_ownership_and_email_authorization`, `P14`, PyMuPDF inspection |
| **Phase 6: Authorized Email Transcript Delivery** | `google_client.py` (`send_transcript_email`), `app.py` (`/email-transcript`), `db.py` (`transcript_emails`) | `P12` (400 unconfirmed), `P13` (idempotent + honest Test Mode), `test_pdf_transcript_*` |
| **Phase 7: Security & Privacy Hardening** | `safety.py`, `rag.py`, `app.py`, `SECURITY_AND_PRIVACY.md` | `RT01–RT07`, `P09–P12`, credential scan |
| **Phase 8: 4-Section Polished Green UI** | `index.html` (Admissions Assistant, Agent Intelligence, Evaluation & Safety, Knowledge Base) | Live browser verification (desktop & mobile) with screenshots |
| **Phase 9: 30+ Evals & RAG Ablation** | `eval_runner.py` (32 cases + 3-method retrieval ablation), `tests/test_missdesk.py` (14 pytest tests) | Actual local execution results persisted in SQLite & `EVALUATION_REPORT.md` |
| **Phase 11: Academic & Defense Documentation** | 14 markdown docs including `FINAL_SPEC_SEIS633.md`, `DEMO_SCRIPT.md`, `DEFENSE_GUIDE.md`, `AI_USE_DISCLOSURE.md` | Peer/rubric checklist review |
