# Graduate Defense Guide (25+ Professor Q&As) — MissDesk (SEIS 633)

## 1. Core Architectural Justification Summary
- **Why an agent?** Mixed multi-turn requests (policy lookup → follow-up clarification → conflict-aware scheduling → human approval) require dynamic tool selection and replanning based on tool observations.
- **Why RAG *now* (and SQL for transactions)?** University policies are unstructured, revised annually, and span 24 official documents / 563 pages across 10 academic units — model memory alone hallucinates. Appointments, tokens, and sessions require atomic ACID uniqueness in SQLite.
- **What was deliberately omitted?** Hosted vector databases (FAISS + SQLite FTS5 suffice for 1,347 chunks), multi-agent hierarchies (single bounded ReAct agent handles all tools in 1–4 iterations), and paid cloud LLMs (local Llama 3.2 3B keeps cost `$0.00` and data on-device).

---

## 2. 25 Likely Professor Questions & Accurate Technical Answers

1. **Q: Why is MissDesk a genuine agent rather than an FAQ chatbot or static workflow?**  
   **A:** A static workflow executes a fixed sequence. MissDesk runs a LangGraph `StateGraph` ReAct loop where Llama 3.2 3B chooses tools dynamically (`search_policy_documents`, `check_calendar_availability`, `search_alternative_slots`, `propose_appointment`), observes real outputs (e.g., `conflict_detected=True` or Policy 205/206 discrepancy), and replans or escalates within bounded limits (`MAX_REACT_ITERATIONS=6`).

2. **Q: Earlier you argued against RAG for scheduling. Why did you add RAG now?**  
   **A:** Because the problem expanded from pure scheduling to answering real University of St. Thomas graduate admissions policies across 10 academic units (24 official documents, 563 pages). Those policies are unstructured, program-specific, and updated yearly—unsuitable for model weights or SQL `LIKE`. Meanwhile, calendar availability, tokens, and bookings stay 100% deterministic in SQLite.

3. **Q: Why not use SQL for everything, or RAG for everything?**  
   **A:** SQL cannot semantically match *"Can I take a class without joining the master's?"* to *"Take a Single Class (Non-Degree)"*. Conversely, RAG cannot enforce atomic double-booking prevention (`UNIQUE(slot) WHERE status='confirmed'`) or token expiration. Using each where it excels is deliberate hybrid systems engineering.

4. **Q: Why Hybrid Retrieval (FAISS + SQLite FTS5 + RRF) instead of semantic-only or keyword-only?**  
   **A:** Our empirical ablation study on 10 UST policy queries tests Keyword FTS5, Semantic FAISS (`BAAI/bge-small-en-v1.5`), and Hybrid RRF (`k=60`) head-to-head. Keyword search excels at exact policy numbers (`Policy 205`, `Policy 212`), semantic search excels at natural paraphrases, and Hybrid RRF achieves the highest combined Recall@5 and MRR while staying under ~170 ms.

5. **Q: How do you know an answer is actually grounded, not hallucinated?**  
   **A:** `rag.verify_and_ground_policy_answer()` runs deterministically after LLM synthesis: it constructs citations *only* from retrieved chunks verified against `source_manifest.json`, rejects any non-manifest document IDs, checks numeric claims against retrieved text, and assigns a conservative `evidence_status` (including `partially_supported`, `conflicting_sources`, `insufficient_evidence`, or `human_review_required`).

6. **Q: How do you prevent hallucinated citations, URLs, or page numbers?**  
   **A:** The LLM never writes citation URLs or page metadata. Every `PolicyCitation` object is populated deterministically in Python from the SQLite chunk record (`page_start`, `page_end`, `section`) and `source_manifest.json` (`final_resolved_url`, `title`, `academic_year`).

7. **Q: What happens if the university changes or supersedes a policy handbook?**  
   **A:** Re-running `python3 ingest_policies.py && python3 rag.py` re-fetches approved `stthomas.edu` URLs, detects changed files via SHA-256 checksums, incrementally updates the index, and down-weights/flags superseded editions (as demonstrated with legacy `soe-graduate-policy-handbook.pdf` superseded by live `coe-graduate-policy-handbook.pdf`).

8. **Q: What happens when two official documents disagree—specifically Policy 205 and Policy 206?**  
   **A:** `ingest_policies.py` independently compares the normalized body text of live Policy 205 and Policy 206 using PyMuPDF and `difflib`. It verified that both live PDFs have 100% identical substantive body text and omit a numeric non-degree credit ceiling, while Policy 212 references Section V (1/3 degree, 1/2 certificate). MissDesk preserves this discrepancy, sets `evidence_status="conflicting_sources"` + `requires_human_review=True`, and recommends confirming with Graduate Admissions.

9. **Q: How does the system decide when to abstain or escalate to a human?**  
   **A:** Two deterministic triggers: (1) zero retrieved passages → `insufficient_evidence` + escalation; (2) `HUMAN_REVIEW_PATTERNS` (immigration/F-1/CPT/OPT, admission or scholarship guarantees, individual credit exceptions) or `conflicting_source_flag` → `human_review_required` + recommendation to schedule an advising appointment.

10. **Q: How do you prevent unauthorized bookings, cancellations, or transcript emails?**  
    **A:** Strict tool separation (`READ_AND_PROPOSE_TOOLS` vs. `CONSEQUENTIAL_TOOLS`). The LLM can never call `create_calendar_event`, `reschedule_appointment`, `cancel_appointment`, `send_confirmation_email`, or `send_chat_transcript`. Consequential actions execute only via human-confirmed endpoints (`/confirm`, `/email-transcript` requiring `confirmed=true`, `/reschedule`, `/cancel`) with server-side ownership checks (`HTTP 403`).

11. **Q: How does memory differ from retrieval in your architecture?**  
    **A:** *Memory* stores user-specific state across turns (`messages`, `conversations`, `context`, `students.preferences_json`, and LangGraph `SqliteSaver` checkpoints). *Retrieval (RAG)* searches shared, static/versioned institutional knowledge (24 official UST policy documents) across all students.

12. **Q: How did you fix the three Phase 1 scheduling failures (G03, G06, G07)?**  
    **A:** Instead of hardcoding test prompts, we added deterministic hard-constraint extraction (`tools.extract_hard_scheduling_constraints` for clock ranges like `between 2 and 4`, lower bounds `work until 2`, exact times `at 3 PM`, and weekday exclusions) so Llama 3.2 3B can never silently drop a hard constraint, grounded `target_visit_id` against `get_existing_appointments`, and raised `MAX_REACT_ITERATIONS` to 6.

13. **Q: Why not present cosine similarity or RRF scores as factual confidence percentages?**  
    **A:** Retrieval scores measure lexical/embedding proximity between a query and a passage—not whether the passage logically entails the generated answer. MissDesk labels them strictly as `retrieval_score` in Agent Intelligence and uses deterministic verification for `evidence_status`.

14. **Q: How do you defend against indirect prompt injection inside retrieved PDFs or emails?**  
    **A:** All external text is treated as untrusted data. Both `safety.sanitize_untrusted_email()` and `rag.sanitize_retrieved_passage()` scan line-by-line and replace embedded instructions with `[REDACTED_*]`, while `is_recipient_allowlisted()` and `CONSEQUENTIAL_TOOLS` prevent any injected instruction from triggering outbound actions.

15. **Q: What happens if the FAISS vector index is missing or corrupted at runtime?**  
    **A:** `PolicyRAGIndex._ensure_loaded()` catches the load/count mismatch error, sets `degraded_mode=True`, and transparently falls back to SQLite FTS5 keyword search (verified in `test_rag_vector_index_corrupted_graceful_fts5_fallback` and `P15`).

16. **Q: How do you ensure PDF transcripts include the full conversation and protect privacy?**  
    **A:** `db.get_full_conversation_messages()` queries all chronological messages for that `conversation_id` (not just the last 6–8 LLM context turns), enforces `conv["student"] == student` (`HTTP 403` otherwise), renders in-memory via ReportLab (`io.BytesIO`, zero permanent PDF files on disk), excludes internal prompts/tokens, and returns `Cache-Control: no-store, private`.

17. **Q: What happens if a student clicks "Email Copy" twice?**  
    **A:** `transcript_emails` tracks `idempotency_key = transcript-{conversation_id}-{msg_count}`. The second request returns `idempotent_replay: true` without sending a duplicate email. In Test Mode, the API explicitly reports `simulated: true` and never claims a real external email was delivered.

18. **Q: Why did you choose a small local model (`llama3.2:3b`) instead of a cloud API?**  
    **A:** Zero API cost (`$0.00`), full privacy on a 16 GB Apple Silicon Mac, offline classroom reliability, and it forces disciplined engineering (Pydantic schemas, deterministic hard-constraint guards, citation verification) instead of hiding architectural flaws behind a massive cloud model.

19. **Q: What happens if a major component is removed?**  
    **A:** Remove *RAG* → model hallucinates UST credit limits and invents URLs. Remove *SQLite uniqueness* → concurrent students double-book slots. Remove *deterministic safety/HITL* → prompt injections can book/cancel/email. Remove *LangGraph loop* → agent cannot replan after observing a calendar conflict.

20. **Q: Why did you NOT commit the downloaded university PDFs to Git?**  
    **A:** Redistribution permissions for full university handbooks are not established. Instead, `ingest_policies.py` reproduces the local download into gitignored `data/policies/`, while `source_manifest.json` and `SOURCE_INVENTORY.md` record provenance, SHA-256 checksums, and official links.

21. **Q: What failed or surprised you during development?**  
    **A:** (1) `soe-graduate-policy-handbook.pdf` returned HTTP 404—we discovered its live replacement `coe-graduate-policy-handbook.pdf`. (2) `soed-grad-policy-handbook-2025-26.pdf` (34 pages) only yielded 2,567 chars of native text (image-heavy PDF). (3) Local Llama 3.2 3B initially emitted literal `"null"` strings and dropped numeric time ranges until we added deterministic normalization and hard-constraint validation.

22. **Q: How do you prevent SSRF or arbitrary URL ingestion?**  
    **A:** `ingest_policies.is_approved_url()` restricts ingestion strictly to `stthomas.edu` and `saintpaulseminary.org`, and the FastAPI backend exposes zero endpoints that fetch user-supplied URLs.

23. **Q: Why keep a single agent instead of a multi-agent system (e.g., Policy Agent + Scheduler Agent)?**  
    **A:** A single LangGraph ReAct agent with 10 clean read/propose tools handles mixed policy-then-scheduling conversations seamlessly in shared `AgentState` without inter-agent handoff latency or duplicated local 3B LLM calls.

24. **Q: How do you handle partial transaction failure (e.g., Google Calendar succeeds, Gmail fails)?**  
    **A:** MissDesk preserves the confirmed calendar event and SQLite visit, sets `email_status='failed'`, and exposes `POST /api/appointments/{id}/retry-email` to retry *only* the failed email step without duplicating the calendar event. Conversely, if Calendar creation fails, the SQLite visit is rolled back cleanly.

25. **Q: What would you change before deploying MissDesk to real University of St. Thomas students?**  
    **A:** Replace the Demo Student dropdown with institutional SSO/OIDC (Entra ID), add staff RBAC, run local OCR on image-heavy PDFs like SoED's handbook, schedule automated nightly policy checksum checks, connect multi-advisor calendars, and complete institutional FERPA and WCAG accessibility review.
