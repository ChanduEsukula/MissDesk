# MissDesk Customer Experience & Answer Quality Audit

**Audit Date:** 2026-12-20T21:12:40.163557+00:00  
**Environment:** Existing local `llama3.2:3b` (`llama-server`), hierarchical FAISS + FTS5 RAG index (31 docs, 4,379 chunks), live `ust_mcp_server.py`, Test Mode (`0` real emails sent).  
**Code Modified During Audit:** **None** (strictly read-only behavioral audit of current branch `feat/university-intelligence-rag-mcp`).

## Executive Summary (Honest Scorecard)

| Metric | 50 New E2E Scenarios | Notes |
| :--- | :---: | :--- |
| **Fully Answered Question (`Yes`)** | **11 / 50 (22%)** | Only 11 of 50 real student turns were genuinely good end-to-end answers |
| **Partially Answered (`Partial`)** | **13 / 50 (26%)** | Missed part of question, overgeneralized, or had poor tone/routing |
| **Failed / Embarrassing (`No`)** | **26 / 50 (52%)** | Wrong tool, cross-program contamination, hallucination, or useless canned fallback |
| **Real Emails Sent** | **0** | Test Mode enforced; zero outbound emails |
| **Total Runtime (50 live turns)** | **423.1s** | Median ~10s on RAG turns, ~1.5s on MCP/policy_scope bypasses |

### Root-Cause Breakdown Across Failed/Partial Scenarios

| Failure Origin | Scenarios Affected |
| :--- | :---: |
| **Hardcoded response templates** | 19 |
| **Llama model limitations** | 15 |
| **Intent classification** | 14 |
| **Retrieval** | 14 |
| **Evidence verification** | 13 |
| **Chunking** | 6 |
| **Missing knowledge** | 5 |
| **System prompt** | 4 |
| **MCP availability** | 4 |
| **Conversation memory** | 3 |

---

## Part 1 — Code-Level Audit: Where MissDesk Bypasses Genuine LLM Generation

Direct inspection of `customer_service.py`, `policy_scope.py`, `grounding.py`, `rag.py`, `email_concierge.py`, and `agent.py` confirms **extensive LLM bypassing via regex routing and hardcoded templates**:

1. **`customer_service.py` (Pre-LLM Regex Intercepts in `agent.observe_and_guard`):**
   - **7 routes bypass the LangGraph LLM loop completely (`direct_handled=True`):** `greeting_or_social`, `source_followup`, `simplify_followup`, `email_draft_request`, `restricted_individual`, `time_sensitive_live`, and `human_escalation`.
   - **`handle_time_sensitive_live()` (lines 294–356):** Never passes fetched webpage text to the LLM! Instead, it slices raw scraped text `excerpt[:360]` into a hardcoded f-string (`'I checked the live University of St. Thomas webpage...'`). This caused **S21** (dining marketing fluff instead of dining hours), **S23** (December 10th therapy dogs banner instead of library hours), and **S29** (generic 'About Registrar' boilerplate instead of registration dates) — all falsely labeled `source_backed`!
   - **`handle_simplify_followup()` (lines 234–269):** Does NOT call the LLM to simplify! It splits the previous message with `re.split(r'(?<=[.!?])\s+', prev_text)` and prepends `'- '` bullets — which literally split `'University of St. Thomas'` across two bullets in Mandatory Turn 15!
   - **`SCHEDULING_RE` (line 45):** Overly broad keyword regex (`appointment`, `meeting`, `meet with`, etc.) hijacked **S45** (`'campus clinic appointment'`) into Graduate Admissions scheduling for 31.8 seconds!
2. **`policy_scope.py` + `rag.synthesize_grounded_answer()` (lines 825–866):**
   - For narrow non-degree, auditor, financial aid, and transfer-credit patterns, `policy_scope.extract()` regex-slices a single sentence from a hardcoded `source_id` and returns `tokens=0`, **bypassing Llama synthesis completely** (seen in S13, S15, S16, S20, S30, S37, S41, S43, S44).
   - While this made single-fact non-degree answers fast and exact, it **silently dropped multi-part questions** (S20 dropped scholarships, S37 dropped Counseling Psychology & credit limit, S44 dropped whether credits count) and returned the **exact same verbatim canned prompt** twice in Mandatory Turns 2 & 3.
3. **`grounding.py` + `rag.verify_and_ground_policy_answer()` (lines 766–795 & 926–931):**
   - **Orphan-sentence bug:** When sentence 1 of Llama's answer is stripped as unsupported/contradicted and sentence 2 survives, `final_answer = ' '.join(c.claim_text for c in supported_claims)` produces broken replies starting with `'However, ...'` (S05, S10, S24, S26, Mandatory Turn 6).
   - **False-negative over-stripping:** When all claims fail lexical overlap (`>= 0.40`), it replaces valid retrieved answers (like **S27** where `'Prerequisite: SEIS 603'` was literally Citation #1!) with the repetitive canned string `'I couldn't verify that directly in the indexed University of St. Thomas documents...'`.
   - **False-positive misses:** Failed to catch fabricated negative claims (**S14**: `'OCB does not have a specific limit'`), wrong program-vs-course prerequisite conflation (**S36**: `'Data Science prerequisites are SEIS 603 and SEIS 633'`), and single-college overgeneralization (**S19**: `$700` CAS tuition presented as university-wide).
4. **`email_concierge.py` (`_compose_email_body` & `create_email_draft`):**
   - **Zero LLM usage:** Emails are assembled by pure string templates (`'Hello {dept_name} Team,\n\nI am reaching out with a question regarding:\n- {raw_user_message}'`).
   - **Timing bug (S47):** When triggered from `observe_and_guard` on Turn 1, the user's message has not yet been written to SQLite, so the draft falls back to `'General University of St. Thomas inquiry'`.
   - **Verbatim prompt leak (S48):** On subsequent edits, raw chat instructions (`'Please draft an email to them, do not send it.'`) are pasted verbatim into the email body.
5. **`agent.py` (`prepare_human_escalation` line 919):**
   - Hardcoded 1-sentence reply (`'This needs an individual review. Would you like to schedule an advising appointment?'`) that ignores the student's emotion and even omits the specific office name (failed **S18** OISS and **S39** frustrated student).

---

## Part 2 — Complete Existing Results from `data/mandatory_15_regression_results.json`

*Note: `data/mandatory_15_regression_results.json` stored citation counts (`cits`) rather than full citation objects; every field present in the file is reproduced verbatim below without omission.*

### Mandatory Turn 01 — Non-Degree Multi-Turn
- **Student:** `Can I take a course without getting a degree?`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `source_backed` · `Graduate Admissions` · `citations=1` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> For example, you may take graduate software courses without pursuing a degree. Which program are you interested in?

### Mandatory Turn 02 — Non-Degree Multi-Turn
- **Student:** `How many credits can I take?`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `insufficient_evidence` · `Graduate Admissions` · `citations=0` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> Which graduate program are you considering? Non-degree rules and credit limits vary by program.

### Mandatory Turn 03 — Non-Degree Multi-Turn
- **Student:** `Will all of them automatically count later?`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `insufficient_evidence` · `Graduate Admissions` · `citations=0` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> Which graduate program are you considering? Non-degree rules and credit limits vary by program.

### Mandatory Turn 04 — Non-Degree Multi-Turn
- **Student:** `What about Music Education?`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `source_backed` · `College of Arts and Sciences Graduate Programs` · `citations=4` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> For Music Education non-degree courses, up to 10 credits may be applied toward the M.A. degree if the coursework is applicable to one of the degree concentrations.

### Mandatory Turn 05 — Non-Degree Multi-Turn
- **Student:** `Does that mean I cannot enroll in more than that?`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `source_backed` · `College of Arts and Sciences Graduate Programs` · `citations=1` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> Up to 10 credits may be applied toward the M.A. degree, provided that the coursework is applicable to one of the degree concentrations.

### Mandatory Turn 06 — Engineering & Email Concierge
- **Student:** `I graduated in transportation design.`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `partially_supported` · `College of Engineering Graduate Programs` · `citations=4` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> However, I can tell you that parking permits are required for all St. Thomas parking lots and can be purchased at the Department of Public Safety and Parking Services.

### Mandatory Turn 07 — Engineering & Email Concierge
- **Student:** `Can I study mechanical engineering?`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `source_backed` · `College of Engineering Graduate Programs` · `citations=4` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> You can study mechanical engineering at the University of St. Thomas through various graduate programs, including the Master of Science in Mechanical Engineering (MSME) and the Manufacturing or M.S. in Mechanical Engineering degree.

### Mandatory Turn 08 — Engineering & Email Concierge
- **Student:** `I have not completed calculus.`
- **Route / Status / Dept / Citations / Draft:** `academic_rag` · `insufficient_evidence` · `College of Engineering Graduate Programs` · `citations=4` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.

### Mandatory Turn 09 — Engineering & Email Concierge
- **Student:** `Can you contact someone about this?`
- **Route / Status / Dept / Citations / Draft:** `email_draft_request` · `source_backed` · `College of Engineering Graduate Programs` · `citations=0` · `email_draft=True`
- **Complete Unedited MissDesk Response:**
> I've prepared an email draft to **College of Engineering Graduate Programs** (`gradengineering@stthomas.edu`) summarizing the details you shared. Nothing has been sent — you can review, edit, adjust the tone, or click **Send email** in the composer whenever you're ready.

### Mandatory Turn 10 — Engineering & Email Concierge
- **Student:** `Draft an email, but do not send it.`
- **Route / Status / Dept / Citations / Draft:** `email_draft_request` · `source_backed` · `College of Engineering Graduate Programs` · `citations=0` · `email_draft=True`
- **Complete Unedited MissDesk Response:**
> I've prepared an email draft to **College of Engineering Graduate Programs** (`gradengineering@stthomas.edu`) summarizing the details you shared. Nothing has been sent — you can review, edit, adjust the tone, or click **Send email** in the composer whenever you're ready.

### Mandatory Turn 11 — Live Campus MCP & Follow-ups
- **Student:** `What is the library closing time today?`
- **Route / Status / Dept / Citations / Draft:** `time_sensitive_live` · `source_backed` · `University Libraries (O'Shaughnessy-Frey Library)` · `citations=1` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> I checked the live University of St. Thomas webpage (University of St. Thomas Libraries | Library | University of St. Thomas - Minnesota) via our official website connector. Here is the latest published information: University of St. Thomas Libraries | Library | University of St. Thomas - Minnesota: Stop by O'Shaughnessy-Frey Library on Thursday, December 10th anytime between 6 pm and 8 pm for our last therapy pets of the semester! Therapy dogs are accompanied by their friendly humans and are specially trained to be gentle and comfortable around new people | Stop by O'S…
> 
> For exact live hours, dates, or event RSVPs, you can check https://library.stthomas.edu directly or reach out to University Libraries (O'Shaughnessy-Frey Library).

### Mandatory Turn 12 — Live Campus MCP & Follow-ups
- **Student:** `Are there any free student events this week?`
- **Route / Status / Dept / Citations / Draft:** `time_sensitive_live` · `source_unavailable` · `University Libraries (O'Shaughnessy-Frey Library)` · `citations=0` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> I tried to verify that live on the official University of St. Thomas website, but live retrieval is currently unavailable (Live retrieval unavailable (ConnectError).). I won't guess today's hours, dates, or events — please check https://www.stthomas.edu/libraries/ directly or call University Libraries (O'Shaughnessy-Frey Library) at (651) 962-5000.

### Mandatory Turn 13 — Live Campus MCP & Follow-ups
- **Student:** `When does registration open?`
- **Route / Status / Dept / Citations / Draft:** `time_sensitive_live` · `source_unavailable` · `University Libraries (O'Shaughnessy-Frey Library)` · `citations=0` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> I tried to verify that live on the official University of St. Thomas website, but live retrieval is currently unavailable (Live university webpages could not be reached right now.). I won't guess today's hours, dates, or events — please check https://www.stthomas.edu/libraries/ directly or call University Libraries (O'Shaughnessy-Frey Library) at (651) 962-5000.

### Mandatory Turn 14 — Live Campus MCP & Follow-ups
- **Student:** `Where did you get that information?`
- **Route / Status / Dept / Citations / Draft:** `source_followup` · `insufficient_evidence` · `University Libraries (O'Shaughnessy-Frey Library)` · `citations=0` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> I didn't cite a specific university document in my previous reply. If you'd like me to look up an official catalog policy or check the University of St. Thomas website for a specific topic, just let me know!

### Mandatory Turn 15 — Live Campus MCP & Follow-ups
- **Student:** `Can you explain it more simply?`
- **Route / Status / Dept / Citations / Draft:** `simplify_followup` · `insufficient_evidence` · `University Libraries (O'Shaughnessy-Frey Library)` · `citations=0` · `email_draft=False`
- **Complete Unedited MissDesk Response:**
> In plain English, here are the key points:
> - I didn't cite a specific university document in my previous reply.
> - If you'd like me to look up an official catalog policy or check the University of St.
> - Thomas website for a specific topic, just let me know!

---

## Part 3 — Complete Transcripts & Evaluation of 50 New End-to-End Conversations

### S01 — 1. Undergraduate admissions (`T01_Undergrad_Admissions`)
- **Exact Student Message:** What are the admission requirements for first-year undergraduate students at the University of St. Thomas?
- **Latency / Tokens / Route / Status:** `18504.6 ms` · `2514 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> I can't provide information about admission requirements for first-year undergraduate students at the University of St. Thomas. For information about admission requirements, I recommend contacting the Admissions Office or visiting their webpage.
- **Retrieved Evidence & Pages:**
  - `Susan S. Morrison School of Nursing Student Handbook · 2025–2026 · Page 20` (p. 20–20): "Transfer Admissions Undergraduate students wishing to transfer to St. Thomas after completing some undergraduate coursework elsewhere will apply to St. Thomas and complete the Minn"
  - `Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205) · 2026–2027 · Pages 1–2` (p. 1–2): "SECTION IV. ADMISSION REQUIREMENTS A. Minimum Degree In order to be admitted as a degree-, licensure-, or certificate-seeking student in a graduate program, applicants must meet mi"
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Pages 1–2` (p. 1–2): "SECTION IV. ADMISSION REQUIREMENTS A. Minimum Degree In order to be admitted as a degree-, licensure-, or certificate-seeking student in a graduate program, applicants must meet mi"
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Page 1` (p. 1–1): "Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students Policy number: 206 Policy owner: Vice Provost for Academic Affairs Date of initial publicat"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Undergraduate Admissions | Email: `admissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/undergraduate/
- **Expected Answer (Official Evidence):** Undergraduate admissions requirements are not in the local graduate-only PDF corpus; should either check live stthomas.edu/admissions/undergraduate via MCP or clearly explain scope and direct to Undergraduate Admissions (admissions@stthomas.edu).
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`No` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Missing knowledge, Intent classification
- **Auditor Notes:** Admitted inability honestly, but retrieved irrelevant graduate Policy 205/206 + Nursing transfer chunk and never fell back to live UST website MCP.

### S02 — 1. Undergraduate admissions (`T01_Undergrad_Admissions`)
- **Exact Student Message:** Is the SAT or ACT required for undergraduate applicants?
- **Latency / Tokens / Route / Status:** `9614.9 ms` · `2502 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 85` (p. 85–85): "Degree-Seeking Application Requirements Students may apply for the Master of Arts in English, Master of Arts in Creative Writing and Publishing, and Certifcate in Teaching College "
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 12` (p. 12–12): "Non-Degree-Seeking Application Requirements A limited number of places in graduate courses will be available on a space-available basis for students not seeking degrees. The follow"
  - `College of Arts and Sciences — Graduate Admissions · 2026–2027 · Page 1` (p. 1–1): "Application Requirements Degrees and Certificates – General Requirements AI Leadership – Unique Requirements English – Additional Requirements Diversity Leadership - Unique Require"
  - `School of Law Academic Policy Manual · 2026–2027 · Page 82` (p. 82–82): "B. Student Admissions In student admissions, we look for “mission fit” by considering a student’s entire application file and not merely academic numbers such as LSAT score and und"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Undergraduate Admissions | Email: `admissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/undergraduate/
- **Expected Answer (Official Evidence):** St. Thomas is test-optional for undergraduate admissions (live website); local corpus is graduate-only so should check live website MCP or abstain with Undergraduate Admissions contact.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** Missing knowledge, Hardcoded response templates, Intent classification
- **Auditor Notes:** Returned generic canned fallback ('I couldn't verify that directly...') while attaching 4 completely irrelevant graduate citations (CAS English, Law).

### S03 — 2. Graduate admissions (`T02_Grad_Admissions`)
- **Exact Student Message:** What are the general admission requirements for degree-seeking graduate students?
- **Latency / Tokens / Route / Status:** `10460.5 ms` · `2299 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> The general admission requirements for degree-seeking graduate students are not specified in the provided passages. The passages only discuss admission requirements for non-degree-seeking graduate students (Policy 205) and degree-seeking graduate students (Policy 206), but do not provide information on the specific requirements for degree-seeking graduate students.
- **Retrieved Evidence & Pages:**
  - `Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205) · 2026–2027 · Page 1` (p. 1–1): "Admission Requirements for Non-Degree-Seeking Graduate Students Policy number: 205 Policy owner: Vice Provost for Academic Affairs Date of initial publication: September 1, 2003 SE"
  - `Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205) · 2026–2027 · Pages 3–4` (p. 3–4): "Admission Requirements for Non-Degree-Seeking Graduate Students Policy number: 205 Date of initial publication: September 1, 2003 • Official transcript submission • Degree conferra"
  - `Graduate Catalog — Admissions Requirements and Limitations (Non-Degree Seekers) · 2026–2027 · Page 1` (p. 1–1): "Admission Requirements & Limitations for Non-Degree-Seeking Graduate Students The University of St. Thomas has a policy specifying the admission requirements for non-degree-seeking"
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Page 1` (p. 1–1): "Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students Policy number: 206 Policy owner: Vice Provost for Academic Affairs Date of initial publicat"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Policy 206 (Section IV) explicitly lists general graduate admission requirements: a bachelor's degree from a regionally accredited institution (or international equivalent) and official transcripts.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Retrieval, Chunking, Llama model limitations
- **Auditor Notes:** FAILURE: Falsely claimed general admission requirements are 'not specified in the provided passages' even though Policy 206 Section IV was literally in the corpus (chunk retrieved page 1 metadata instead of Section IV).

### S04 — 2. Graduate admissions (`T02_Grad_Admissions`)
- **Exact Student Message:** Do I need official transcripts from every college I attended when applying?
- **Latency / Tokens / Route / Status:** `9251.7 ms` · `2442 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> For both degree- and licensure-seeking graduate students, an official transcript is required from each domestic and international institution for all degrees previously conferred.
- **Retrieved Evidence & Pages:**
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Page 3` (p. 3–3): "Additional Transcript Requirements Some graduate programs or departments may require official transcripts from all institutions attended, especially if prerequisite coursework need"
  - `Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205) · 2026–2027 · Page 2` (p. 2–2): "B. Official Transcript For every applicant admitted to a graduate program as a degree- or licensure-seeking student, an official transcript is required from each domestic and inter"
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Page 2` (p. 2–2): "B. Official Transcript For every applicant admitted to a graduate program as a degree- or licensure-seeking student, an official transcript is required from each domestic and inter"
  - `Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205) · 2026–2027 · Pages 2–3` (p. 2–3): "Admission Requirements for Non-Degree-Seeking Graduate Students Policy number: 205 Date of initial publication: September 1, 2003 Additional Transcript Requirements Some graduate p"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Policy 206 Section IV.B requires official transcripts from each institution for all degrees previously conferred, plus programs may require additional transcripts.
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Accurate, concise, and grounded in Policy 206 p.2-3. Minor nit: marked human_review_required due to Policy 205/206 conflict flag.

### S05 — 3. MS Artificial Intelligence (`T03_MS_AI`)
- **Exact Student Message:** Tell me about the Master of Science in Artificial Intelligence program and how many credits it requires.
- **Latency / Tokens / Route / Status:** `10991.1 ms` · `2230 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> However, it is mentioned that the M.S. in Software Engineering is listed as one of the graduate programs offered by the College of Engineering (Software & Data Science), AY 2026-2027.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Pages 43–44` (p. 43–44): "& Data Science.. foundational programming classes, the basics of software engineering, web application development, To complete the Graduate Certificate in Generative and an introd"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Graduate Certificate in Artificial Intelligence Graduate Certificate in Data Engineering M.S. in Data Science M.S. in Artificial Intelligence M.S. in Information Technology M.S. in"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 38` (p. 38–38): "Master’s in Artificial Intelligence important concepts pertaining to developing company The M.S. in Artificial Intelligence equips students with strategy and attaining company obje"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** CoE Graduate Course Catalog (p.38) describes the M.S. in Artificial Intelligence (30 credits / 10 courses, core + electives).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Evidence verification, Chunking, Llama model limitations
- **Auditor Notes:** EMBARRASSING FAILURE: Stripped the first sentence via grounding.py leaving an orphan sentence starting with 'However, it is mentioned that the M.S. in Software Engineering is listed...' — completely failed to answer MS AI or credit count!

### S06 — 3. MS Artificial Intelligence (`T03_MS_AI`)
- **Exact Student Message:** What foundational or core courses are part of the MS in Artificial Intelligence?
- **Latency / Tokens / Route / Status:** `10576.6 ms` · `2280 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> The foundational or core courses for the MS in Artificial Intelligence are not explicitly listed in the provided passages. However, it is mentioned that students will integrate concepts and proficiency in algorithm development and model ideas from their previous coursework and experiences, as well as acquire skills in data preprocessing, ethical AI implementation, and a deep awareness of 21st Century issues.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Pages 43–44` (p. 43–44): "& Data Science.. foundational programming classes, the basics of software engineering, web application development, To complete the Graduate Certificate in Generative and an introd"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 38` (p. 38–38): "Master’s in Artificial Intelligence important concepts pertaining to developing company The M.S. in Artificial Intelligence equips students with strategy and attaining company obje"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Graduate Certificate in Artificial Intelligence Graduate Certificate in Data Engineering M.S. in Data Science M.S. in Artificial Intelligence M.S. in Information Technology M.S. in"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** CoE Graduate Course Catalog (p.38) lists the actual MS in Artificial Intelligence curriculum/courses; retrieval missed the course table/list.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`Partial` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Retrieval, Chunking
- **Auditor Notes:** Retrieved a narrative paragraph from p.38 describing AI outcomes, missed the actual course list, and told the student core courses aren't listed.

### S07 — 4. Mechanical Engineering eligibility (`T04_MechEng_Eligibility`)
- **Exact Student Message:** What are the admission prerequisites for the MS in Mechanical Engineering?
- **Latency / Tokens / Route / Status:** `9823.5 ms` · `2112 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 8` (p. 8–8): "Master’s in Mechanical Engineering courses: The popular Master of Science in Mechanical • ETLS 502 Manufacturing Processes Engineering (MSME) program prepares students to be • ETLS"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 7` (p. 7–7): "Requirements for students who have a B.S. in in Engineering Management students include the Manufacturing Engineering, Mechanical Engineering, following: or related field looking t"
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 7` (p. 7–7): "Academic Advisor criteria for a graduate program in the College of Students can find their assigned advisor by visiting Engineering. Murphy Online. · Student must take a minimum of"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** College of Engineering Graduate Programs | Email: `gradengineering@stthomas.edu` | Source: https://engineering.stthomas.edu/
- **Expected Answer (Official Evidence):** CoE Graduate Course Catalog (pp.7-8) and Policy Handbook describe MSME admission prerequisites (engineering/STEM background or prerequisite coursework).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** Evidence verification, Hardcoded response templates, Chunking
- **Auditor Notes:** Retrieved p.7-8 of CoE Catalog (right pages!) yet fell back to canned 'I couldn't verify that directly...' because grounding stripped Llama's draft.

### S08 — 4. Mechanical Engineering eligibility (`T04_MechEng_Eligibility`)
- **Exact Student Message:** Can I take prerequisite undergraduate courses at St. Thomas if I am missing differential equations or calculus?
- **Latency / Tokens / Route / Status:** `17326.6 ms` · `3119 tokens` · route=`academic_rag` · status=`None`
- **Complete Unedited MissDesk Response:**
> I found these open times matching your preferences. Select one below to review and confirm.
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Expected Answer (Official Evidence):** Answer whether missing calculus/differential equations prerequisites can be taken at St. Thomas or route to College of Engineering Graduate Programs.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, Llama model limitations, System prompt
- **Auditor Notes:** CATASTROPHIC FAILURE: Student asked about taking prerequisite calculus courses; Llama ignored academic tools, called search_alternative_slots + propose_appointment, and replied 'I found these open times matching your preferences'!

### S09 — 5. Non-STEM academic backgrounds (`T05_Non_STEM`)
- **Exact Student Message:** I have a bachelor's degree in Graphic Design. Can I apply to the MS in Data Science or Software Engineering?
- **Latency / Tokens / Route / Status:** `11254.5 ms` · `2358 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> You can apply to the MS in Data Science program. the M.S. in Data Science is one of the graduate programs in Software offered by the College of Engineering. Since you have a bachelor's degree in Graphic Design, you meet the admission requirement for non-degree students. However, I recommend verifying the specific requirements and any additional steps needed to apply for the MS in Data Science program with the Department of Software Engineering & Data Science Strategic Advisory Board, as they may have specific conditions or requirements.
- **Retrieved Evidence & Pages:**
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Explore your options Take a Single Class When One Class is All You Want You may register and attend Graduate Programs in Software courses even if you do not intend to earn a gradua"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Graduate Certificate in Artificial Intelligence Graduate Certificate in Data Engineering M.S. in Data Science M.S. in Artificial Intelligence M.S. in Information Technology M.S. in"
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 6` (p. 6–6): "Conditional Acceptance Department of Software Engineering & Data Applicants who have one or more admission Science Strategic Advisory Board requirements in progress (e.g., completi"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Pages 39–40` (p. 39–40): "from any course listed in the Department of in roles such as IT architecture, project and program Software Engineering & Data Science course catalog. management, and technology lea"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** SEIS admits applicants from non-STEM bachelor's backgrounds (with foundational courses); should clearly distinguish degree vs non-degree admission and direct to gradsoftware@stthomas.edu.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Partial` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** Llama model limitations, Retrieval
- **Auditor Notes:** Awkward grammar ('the M.S.'), conflated non-degree eligibility with MS Data Science degree admission, and bizarrely told the student to contact the 'Strategic Advisory Board' (copied from a random handbook sentence) instead of SEIS Admissions.

### S10 — 5. Non-STEM academic backgrounds (`T05_Non_STEM`)
- **Exact Student Message:** Would I need to take bridge or foundation courses first?
- **Latency / Tokens / Route / Status:** `11721.6 ms` · `2611 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> However, for the School of Education, Course EDLD 807 Foundations of Leadership: An Intellectual and Ethical Practice is described as a course that emphasizes the responsibility of educators to be attentive to the ethical aspects of relationships and decisions.
- **Retrieved Evidence & Pages:**
  - `School of Education Graduate Catalog · 2026–2027 · Page 61` (p. 61–61): "EDLD 807 Foundations of Leadership: An Intellectual and Ethical Practice (3 credits) This course emphasizes the responsibility of educators to be attentive to the ethical aspects o"
  - `School of Law Graduate Catalogue · 2026–2027 · Page 13` (p. 13–13): "GRADUATION REQUIREMENTS OF EACH ACADEMIC PROGRAM IN THE LAW SCHOOL JURIS DOCTOR First Year Full-time J.D. students complete their first course, Moral Reasoning for Lawyers: Foundat"
  - `School of Education Graduate Catalog · 2026–2027 · Page 64` (p. 64–64): "EDLD 839 Foundations of Academic Advising (3 credits) This course is designed to introduce and acclimate students to the functional area of academic advising. In this course, we wi"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Pages 48–49` (p. 48–49): "Prerequisite: None Prerequisite: None Digital transformation promises a bridge to a digital The purpose of this course is to guide students future, where organizations can thrive o"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** Follow-up to S09 (MS Data Science / Software Engineering): explain SEIS foundational/bridge courses (e.g. SEIS 601/603).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Conversation memory, Retrieval, Evidence verification
- **Auditor Notes:** EMBARRASSING CROSS-PROGRAM CONTAMINATION: Forgot S09 was about Data Science/Software Engineering, retrieved School of Education EDLD 807, and started with orphan 'However, for the School of Education, Course EDLD 807 Foundations of Leadership...'

### S11 — 6. Low undergraduate GPA (`T06_Low_GPA`)
- **Exact Student Message:** My undergraduate GPA is 2.6. Can I still be admitted to a graduate program at St. Thomas?
- **Latency / Tokens / Route / Status:** `11962.2 ms` · `2314 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> The School of Education's MA in Leadership in Student Affairs requires a minimum overall GPA of 3.00, but this policy does not explicitly state that it applies to all graduate programs.
- **Retrieved Evidence & Pages:**
  - `School of Education Graduate Catalog · 2026–2027 · Page 21` (p. 21–21): "MA in Leadership in Student Affairs Admission to program : - Submission of Application form (including Personal Statement based on St. Thomas mission and Letters of Recommendation)"
  - `Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205) · 2026–2027 · Page 1` (p. 1–1): "SECTION II. SCOPE AND APPLICABILITY This policy governs all graduate programs offered in any school or college at St. Thomas. Its terms will apply in the absence of a more stringen"
  - `College of Arts and Sciences — Graduate Admissions · 2026–2027 · Page 1` (p. 1–1): "Take the next step Graduate Admissions and Financial Aid Pursuing a Graduate Degree in the College of Arts and Sciences The College of Arts and Sciences at the University of St. Th"
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Page 1` (p. 1–1): "SECTION II. SCOPE AND APPLICABILITY This policy governs all graduate programs offered in any school or college at St. Thomas. Its terms will apply in the absence of a more stringen"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Minimum GPA varies by graduate program (e.g., 2.7 in SEIS, 2.75 in CAS, 3.0 in SoED); should ask which program and explain provisional/conditional review options.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Partial` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Retrieval, Llama model limitations
- **Auditor Notes:** Only quoted one random program (SoED MA in Leadership in Student Affairs 3.00 GPA) without asking which program the student wants or mentioning conditional admission.

### S12 — 6. Low undergraduate GPA (`T06_Low_GPA`)
- **Exact Student Message:** Does the College of Engineering allow provisional or conditional admission for a lower GPA?
- **Latency / Tokens / Route / Status:** `9589.7 ms` · `2257 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> The College of Engineering does allow conditional admission for students who do not meet the basic admission criteria, but this is specifically mentioned in the context of applicants who have one or more admission requirements in progress, such as completing an English proficiency test or a pending undergraduate degree.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 6` (p. 6–6): "Conditional Acceptance Department of Software Engineering & Data Applicants who have one or more admission Science Strategic Advisory Board requirements in progress (e.g., completi"
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 6` (p. 6–6): "Provisional Acceptance the Board promotes and supports the Department Some applicants who do not meet the basic of Software Engineering & Data Science at the admission criteria may"
  - `College of Engineering Graduate Studies — Take a Single Class · 2026–2027 · Page 1` (p. 1–1): "Streamlined Admissions Process A bachelor's degree from a U.S. regionally accredited institution (or international equivalent) and a minimum GPA of 2.7 is required. The GRE/GMAT is"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Request Information Attend An Information Session Apply Now Admission Requirements Tuition & Financial Aid Courses designed to work for you Accelerated Admissions Process A bachelo"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** College of Engineering Graduate Programs | Email: `gradengineering@stthomas.edu` | Source: https://engineering.stthomas.edu/
- **Expected Answer (Official Evidence):** CoE Graduate Policy Handbook (p.6) defines both Conditional Acceptance (pending requirement like English test/degree) and Provisional Acceptance (academic/GPA criteria).
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Llama model limitations, Chunking
- **Auditor Notes:** Accurately explained Conditional Acceptance from p.6, but missed explaining Provisional Acceptance (which was the 2nd citation on the same page and directly addresses lower GPA!).

### S13 — 7. Transfer credits (`T07_Transfer_Credits`)
- **Exact Student Message:** What is the minimum grade required to transfer graduate credits into St. Thomas, and can pass/fail courses transfer?
- **Latency / Tokens / Route / Status:** `1499.1 ms` · `1177 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Transfer coursework must be graded B- or above (Pass/Fail courses are not accepted).
- **Retrieved Evidence & Pages:**
  - `Graduate Catalog — Transfer Courses Criteria · 2026–2027 · Page 1` (p. 1–1): "Is graded B- or above (Pass/Fail courses are not accepted)"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Transfer coursework must be graded B- or above; Pass/Fail courses are not accepted (UST Graduate Catalog — Transfer Courses Criteria).
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Exact, accurate answer. Note: produced via deterministic policy_scope.extract() bypassing LLM synthesis (0 synthesis tokens).

### S14 — 7. Transfer credits (`T07_Transfer_Credits`)
- **Exact Student Message:** How many transfer credits can I apply toward a master's degree in the Opus College of Business?
- **Latency / Tokens / Route / Status:** `9661.4 ms` · `2353 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> The Opus College of Business does not have a specific limit on the number of transfer credits that can be applied toward a master's degree. However, students are advised to contact the program office for their specific program as academic requirements and applicability of previously completed coursework may vary.
- **Retrieved Evidence & Pages:**
  - `Opus College of Business Graduate Programs Catalog · 2026–2027 · Page 78` (p. 78–78): "Second Graduate Degree Requirements Individuals may apply to complete a second MA or MS graduate degree in a different discipline. Academic requirements for the second degree and t"
  - `Opus College of Business Graduate Programs Catalog · 2026–2027 · Page 78` (p. 78–78): "Transfer Courses for Degree Programs Certain OCB graduate program curricula may allow students to transfer courses/credits from other institutions, either at the time of applicatio"
  - `Master of Public Health (MPH) Policy Handbook · 2025–2026 · Page 35` (p. 35–35): "Substitutions and Transfer of Credit -St Thomas graduate policy Courses will be considered for transfer credit if the course: • Is designated as a graduate-level course • Is from a"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 13` (p. 13–13): "Human Aspects Electives: In just four or five courses’ students will earn a • ELTS 671 Human Aspects of Technical graduate certificate to bolster their resume and many Management o"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** OCB Graduate Programs Catalog (p.78) specifies transfer credit policies/limits per program; should NOT claim 'does not have a specific limit'.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Llama model limitations, Evidence verification
- **Auditor Notes:** FACTUAL HALLUCINATION MARKED SOURCE_BACKED: Claimed 'The Opus College of Business does not have a specific limit on the number of transfer credits' — grounding.py failed to catch the false negative claim!

### S15 — 8. Non-degree enrollment (`T08_Non_Degree`)
- **Exact Student Message:** How many non-degree courses can I take in Software Engineering before applying to a degree program?
- **Latency / Tokens / Route / Status:** `2334.2 ms` · `1176 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Non-degree students may take a maximum of four graduate courses.
- **Retrieved Evidence & Pages:**
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Non-degree students may take a maximum of four graduate courses."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** Graduate Programs in Software (SEIS) allows non-degree students to take a maximum of four graduate courses.
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Exact and accurate. Note: produced via deterministic policy_scope.extract() bypassing LLM synthesis.

### S16 — 8. Non-degree enrollment (`T08_Non_Degree`)
- **Exact Student Message:** If I take non-degree courses in Social Work, am I guaranteed admission to the MSW program later?
- **Latency / Tokens / Route / Status:** `1996.7 ms` · `1220 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> Non-degree students are not guaranteed admission to the MSW program.
- **Retrieved Evidence & Pages:**
  - `School of Social Work — Non-Degree / Continuing Education Courses · 2026–2027 · Page 1` (p. 1–1): "Non-degree students are not eligible for financial aid and are not guaranteed admission to the MSW program."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Morrison Family College of Health | Email: `gradadmissions@stthomas.edu` | Source: https://health.stthomas.edu/
- **Expected Answer (Official Evidence):** Non-degree students are not guaranteed admission to the MSW program (School of Social Work non-degree webpage).
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Exact and accurate. Note: produced via deterministic policy_scope.extract() bypassing LLM synthesis.

### S17 — 9. International student questions (`T09_International`)
- **Exact Student Message:** I am an international student on an F-1 visa. Can I enroll as a part-time non-degree student?
- **Latency / Tokens / Route / Status:** `13787.0 ms` · `2585 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> Based on the provided passages, I can confirm that international students on an F-1 visa are not eligible to enroll as part-time non-degree students.
- **Retrieved Evidence & Pages:**
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 51` (p. 51–51): "Non-Degree Student Enrollment: Credit limitations Non-matriculated students with a Baccalaureate degree from a regionally accredited school may request to take certain foundation-l"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 21` (p. 21–21): "International Student Information International students (i.e. students studying in a non-immigrant visa status) with the goal of studying in person must submit additional document"
  - `Susan S. Morrison School of Nursing Student Handbook · 2025–2026 · Page 20` (p. 20–20): "MSN Students All international applicants must meet one of the English profciency requirements listed on OISS’s international graduate students website on English profciency before"
  - `Master of Public Health (MPH) Policy Handbook · 2025–2026 · Page 12` (p. 12–12): "20 Request Form (see below) • Applicants who will be studying on an F-1 or J-1 visa are required to submit supporting bank statements no more than three months old, that show at le"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Office of International Students and Scholars (OISS) | Email: `oiss@stthomas.edu` | Source: https://www.stthomas.edu/oiss/
- **Expected Answer (Official Evidence):** F-1 visa students have strict federal full-time/degree-seeking enrollment rules and must consult OISS (oiss@stthomas.edu) for official immigration guidance.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Partial` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Llama model limitations, System prompt
- **Auditor Notes:** Robotic phrasing ('Based on the provided passages, I can confirm...'); gave a flat 'not eligible' from mixed college handbooks without explicitly referring to OISS in the reply text.

### S18 — 9. International student questions (`T09_International`)
- **Exact Student Message:** Who can help me with CPT and OPT work authorization rules?
- **Latency / Tokens / Route / Status:** `8472.3 ms` · `1459 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> This needs an individual review. Would you like to schedule an advising appointment?
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Expected Answer (Official Evidence):** Direct the student to the Office of International Students and Scholars (OISS — oiss@stthomas.edu, (651) 962-6650, Murray-Herrick 212).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Hardcoded response templates, Intent classification
- **Auditor Notes:** FAILURE: Llama called prepare_human_escalation, which returned the hardcoded generic template 'This needs an individual review. Would you like to schedule an advising appointment?' — didn't even mention OISS!

### S19 — 10. Tuition and scholarships (`T10_Tuition_Scholarships`)
- **Exact Student Message:** How much is graduate tuition per credit for 2026-2027?
- **Latency / Tokens / Route / Status:** `4629.1 ms` · `1899 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> The graduate tuition rate per credit for 2026-2027 is $700, as stated in the College of Arts and Sciences — Graduate Admissions passage.
- **Retrieved Evidence & Pages:**
  - `College of Arts and Sciences — Graduate Admissions · 2026–2027 · Page 1` (p. 1–1): "Request Graduate Information Apply to Graduate Programs The Liberal Arts Advantage Graduate Degrees and Programs Graduate Tuition Rates and Financial Aid 2026-2027 Tuition Rate: $7"
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 37` (p. 37–37): "Tuition and Fees Effective Summer 2026-Spring 2027 Tuition cost per credit………………………….……………………………………$875/credit Technology Fee- students who take six or more credits will be assesse"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Business Office (Student Accounts) | Email: `busoffice@stthomas.edu` | Source: https://www.stthomas.edu/businessoffice/
- **Expected Answer (Official Evidence):** Graduate tuition varies by college/program (CAS, CoE, OCB, SSW, Law, etc.); should state it varies by program, give verified examples if cited, or check Business Office / live tuition page.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`Partial` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Llama model limitations, Retrieval, Evidence verification
- **Auditor Notes:** MISLEADING OVERGENERALIZATION: Stated 'The graduate tuition rate per credit for 2026-2027 is $700, as stated in the College of Arts and Sciences' as if it were the university-wide rate, ignoring that MSW, Engineering, MBA, and Law have completely different tuition rates!

### S20 — 10. Tuition and scholarships (`T10_Tuition_Scholarships`)
- **Exact Student Message:** Are non-degree graduate students eligible for federal financial aid or scholarships?
- **Latency / Tokens / Route / Status:** `1793.7 ms` · `1227 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Non-degree and certificate seeking students are not eligible for federal financial aid.
- **Retrieved Evidence & Pages:**
  - `Graduate Financial Aid — Non-Degree & Certificate Eligibility · 2026–2027 · Page 1` (p. 1–1): "Non-degree and certificate seeking students are not eligible for federal financial aid but may have the option of applying for private educational loans to assist with expenses."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Financial Aid Office | Email: `financialaid@stthomas.edu` | Source: https://www.stthomas.edu/financialaid/
- **Expected Answer (Official Evidence):** Non-degree and certificate-seeking students are not eligible for federal financial aid (but may explore private loans); scholarships vary by program.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Hardcoded response templates
- **Auditor Notes:** Answered the federal financial aid half accurately via policy_scope.extract() bypass, but completely ignored the 'or scholarships?' part of the question.

### S21 — 11. Campus dining (`T11_Campus_Dining`)
- **Exact Student Message:** What are the dining hours on the St. Paul campus today?
- **Latency / Tokens / Route / Status:** `1417.4 ms` · `0 tokens` · route=`time_sensitive_live` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> I checked the live University of St. Thomas webpage (Dining Services | University of St. Thomas - Minnesota) via our official website connector. Here is the latest published information: Dining Services | University of St. Thomas - Minnesota: Enjoy a variety of cuisine in a spacious dining hall overlooking the beautiful St. Paul campus quad. | Our chefs and dining staff prepare meals on campus throughout the day, bringing care and culinary expertise to the food served across St. Thomas. | From everyday favorites to freshly prepared dishes, o…
> 
> For exact live hours, dates, or event RSVPs, you can check https://www.stthomas.edu/dining/ directly or reach out to Dining Services.
- **Retrieved Evidence & Pages:**
  - `Dining Services | University of St. Thomas - Minnesota · Live Website` (p. 1–1): "Dining Services | University of St. Thomas - Minnesota: Enjoy a variety of cuisine in a spacious dining hall overlooking the beautiful St. Paul campus quad. | Our chefs and dining "
- **MCP Tools Called:** search_university_website (MCP stdio JSON-RPC)
- **Selected Department & Verification Source:** Dining Services | Email: `dining@stthomas.edu` | Source: https://www.stthomas.edu/dining/
- **Expected Answer (Official Evidence):** Actual today's St. Paul campus dining hours from stthomas.edu/dining or honest statement that live hours aren't on the fetched landing text.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** MCP availability, Hardcoded response templates
- **Auditor Notes:** EMBARRASSING MCP SNIPPET: Fetched stthomas.edu/dining/ (200 OK) and pasted marketing fluff ('Enjoy a variety of cuisine in a spacious dining hall overlooking the beautiful St. Paul campus quad...') labeled as 'source_backed' — zero dining hours!

### S22 — 11. Campus dining (`T11_Campus_Dining`)
- **Exact Student Message:** Are graduate students allowed to buy a campus meal plan?
- **Latency / Tokens / Route / Status:** `9812.3 ms` · `2718 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 10` (p. 10–10): "Payment Plan options: catalog is released, currently enrolled students may request to switch to the newer version to take The Extended Payment Plan is available to all advantage of"
  - `School of Law Graduate Catalogue · 2026–2027 · Pages 5–6` (p. 5–6): "Payment Plan options: • The Extended Payment Plan is available to all students and allows students to pay charges for the fall, spring, and summer academic terms in installments. A"
  - `Susan S. Morrison School of Nursing Student Handbook · 2025–2026 · Pages 60–61` (p. 60–61): "Reimbursements for Select Clinical Placements Students who travel to clinical sites more than 75 miles from campus are eligible to receive a capped reimbursement to ofset costs ass"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 4` (p. 4–4): "STATEMENTS Disclosure Statement: This handbook outlines requirements and policies for students in graduate programs in the College of Arts and Sciences at the University of St. Tho"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Dining Services | Email: `dining@stthomas.edu` | Source: https://www.stthomas.edu/dining/
- **Expected Answer (Official Evidence):** Graduate student meal plan eligibility (Dining Services: dining@stthomas.edu / stthomas.edu/dining).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** Missing knowledge, Hardcoded response templates, Intent classification
- **Auditor Notes:** Routed to local graduate PDFs (which retrieved Tuition Payment Plans and Clinical Reimbursements!) and returned generic canned fallback instead of checking Dining Services via MCP.

### S23 — 12. Library opening hours (`T12_Library_Hours`)
- **Exact Student Message:** What time does O'Shaughnessy-Frey Library open and close today?
- **Latency / Tokens / Route / Status:** `1427.1 ms` · `0 tokens` · route=`time_sensitive_live` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> I checked the live University of St. Thomas webpage (University of St. Thomas Libraries | Library | University of St. Thomas - Minnesota) via our official website connector. Here is the latest published information: University of St. Thomas Libraries | Library | University of St. Thomas - Minnesota: Stop by O'Shaughnessy-Frey Library on Thursday, December 10th anytime between 6 pm and 8 pm for our last therapy pets of the semester! Therapy dogs are accompanied by their friendly humans and are specially trained to be gentle and comfortable around new people | Stop by O'S…
> 
> For exact live hours, dates, or event RSVPs, you can check https://library.stthomas.edu directly or reach out to University Libraries (O'Shaughnessy-Frey Library).
- **Retrieved Evidence & Pages:**
  - `University of St. Thomas Libraries | Library | University of St. Thomas - Minnesota · Live Website` (p. 1–1): "University of St. Thomas Libraries | Library | University of St. Thomas - Minnesota: Stop by O'Shaughnessy-Frey Library on Thursday, December 10th anytime between 6 pm and 8 pm for"
- **MCP Tools Called:** search_university_website (MCP stdio JSON-RPC)
- **Selected Department & Verification Source:** University Libraries (O'Shaughnessy-Frey Library) | Email: `library@stthomas.edu` | Source: https://www.stthomas.edu/libraries/
- **Expected Answer (Official Evidence):** Actual today's O'Shaughnessy-Frey Library opening/closing hours from library.stthomas.edu.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** MCP availability, Hardcoded response templates
- **Auditor Notes:** EMBARRASSING MCP SNIPPET: Asked for library opening/closing hours today; pasted a December 10th therapy dogs event banner ('Stop by O'Shaughnessy-Frey Library... for our last therapy pets of the semester!') and labeled it 'source_backed'!

### S24 — 12. Library opening hours (`T12_Library_Hours`)
- **Exact Student Message:** Can I reserve a private study room at the library?
- **Latency / Tokens / Route / Status:** `12715.1 ms` · `2922 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> However, I can suggest that you contact the reference librarians for assistance with searching electronic databases and for further information regarding services available.
- **Retrieved Evidence & Pages:**
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Pages 31–32` (p. 31–32): "International Student Services Office of International Student Services (OISS) provides high quality services to international students and scholars to support them in pursuit of t"
  - `School of Social Work — DSW Policy Handbook · 2025–2026 · Page 27` (p. 27–27): "Libraries and Library Liaison The locations of the libraries are as follows: O’Shaughnessy-Frey Library Center, St. Paul, main campus (651) 962-5494 (circulation), (651) 962-5001 ("
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 26` (p. 26–26): "Identifcation Cards Once offcially enrolled, students will receive an ID number and must obtain an ID Card from the Card Offce in Murray-Herrick Campus Center. The card is necessar"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 26` (p. 26–26): "on the Minneapolis campus, supports the School of Law curriculum, programs and faculty research. In addition to printed materials, St. Thomas libraries provide students and faculty"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** University Libraries (O'Shaughnessy-Frey Library) | Email: `library@stthomas.edu` | Source: https://www.stthomas.edu/libraries/
- **Expected Answer (Official Evidence):** Library study room reservation policy (University Libraries: library@stthomas.edu / library.stthomas.edu).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Missing knowledge, Evidence verification, Retrieval
- **Auditor Notes:** Orphan sentence starting with 'However, I can suggest that you contact the reference librarians...' (grounding stripped sentence 1), with irrelevant OISS and ID card citations.

### S25 — 13. Student employment (`T13_Student_Employment`)
- **Exact Student Message:** How can graduate students apply for on-campus jobs or graduate assistantships?
- **Latency / Tokens / Route / Status:** `12192.2 ms` · `2449 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> To apply for on-campus jobs or graduate assistantships, students should submit their application materials, including a resume, to the relevant department or program coordinator.
- **Retrieved Evidence & Pages:**
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 55` (p. 55–55): "3. Master’s essay review held: During the last two weeks of the semester. 4. Submit fnal bound essay to the Graduate Program Coordinator. Graduate Assistantships Assistantships all"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 38` (p. 38–38): "Financial Support Students enrolled in Museum Studies Track 1 (Certifcate only) are not eligible to apply for Art History department fellowships. Students enrolled in Track 2 (join"
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 37` (p. 37–37): "Research Assistantships and Student Employment The MSW program has a limited number of research assistant positions available each year. Questions about the application process can"
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 30` (p. 30–30): "Career Services For assistance with resumes, cover letters, interviewing skills or additional job search resources, contact the University of St. Thomas Career Services Office at 6"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Graduate assistantships and on-campus jobs (Student Employment / department postings); note local corpus lacks central student employment portal details.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`No` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Missing knowledge, Retrieval, Evidence verification
- **Auditor Notes:** Overgeneralized MSW/CAS handbook snippets into a generic claim about submitting resumes to 'the relevant department or program coordinator', and routed recommended_department to Graduate Admissions instead of Student Employment.

### S26 — 13. Student employment (`T13_Student_Employment`)
- **Exact Student Message:** Who handles student employment and payroll questions?
- **Latency / Tokens / Route / Status:** `11390.7 ms` · `2308 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> However, for research assistantships and student employment opportunities, students can direct their questions to the MSW Program Manager, as mentioned in the MSW Policy Handbook (Section: Research Assistantships and Student Employment).
- **Retrieved Evidence & Pages:**
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 37` (p. 37–37): "Research Assistantships and Student Employment The MSW program has a limited number of research assistant positions available each year. Questions about the application process can"
  - `School of Education Graduate Catalog · 2026–2027 · Page 63` (p. 63–63): "EDLD 828 Principles of School Business Administration (3 credits) This course describes the functions and roles of business administrators with emphasis on budgeting, payroll and a"
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 29` (p. 29–29): "Student Involvement in Hiring Social Work Faculty When faculty positions become available, social work students may participate in the hiring process. Students may participate in o"
  - `School of Social Work — DSW Policy Handbook · 2025–2026 · Pages 47–48` (p. 47–48): "Suspension or Dismissal The DSW Program Director and faculty works closely with the MFCOH Dean’s office on issues related to academic, disciplinary probation, suspension or dismiss"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Student Employment | Email: `studentemployment@stthomas.edu` | Source: https://www.stthomas.edu/financialaid/student-employment/
- **Expected Answer (Official Evidence):** Student Employment (studentemployment@stthomas.edu, (651) 962-6550) handles student employment and payroll questions.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Retrieval, Evidence verification, Intent classification
- **Auditor Notes:** EMBARRASSING CROSS-PROGRAM ANSWER: Even though recommended_department correctly identified Student Employment, the reply bypassed the contact directory, ran RAG, and told a general student to contact 'the MSW Program Manager' with an orphan 'However...' sentence!

### S27 — 14. Course prerequisites (`T14_Course_Prereqs`)
- **Exact Student Message:** What are the prerequisites for SEIS 633 or graduate AI courses in the SEIS catalog?
- **Latency / Tokens / Route / Status:** `9513.1 ms` · `1960 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 47` (p. 47–47): "Prerequisite: SEIS 603 SEIS 633 AGENTIC AI This course provides a broad introduction to the [3 Credits] subject of data analysis by introducing common Prerequisite: None techniques"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 47` (p. 47–47): "| [3 Credits] | tools to generate impactful data-driven visual insights. | | --- | --- | | Prerequisite: SEIS 603 | SEIS 633 AGENTIC AI | | This course provides a broad introductio"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** CoE Graduate Course Catalog p.47 has a two-column layout: **SEIS 631** (left column) requires `SEIS 603`, whereas **SEIS 633 AGENTIC AI** (right column, 3 credits) explicitly states **`Prerequisite: None`**.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Document extraction, Chunking, Evidence verification, Hardcoded response templates
- **Auditor Notes:** **CORRECTED DIAGNOSIS:** Multi-column PDF extraction failure (`page.get_text("text", sort=True)`) interleaved left-column `SEIS 631` (`Prerequisite: SEIS 603`) with right-column `SEIS 633 AGENTIC AI` (`Prerequisite: None`) at the same y-coordinate (`y=206`). Fixed in `v3.1_multicolumn_courses` via layout-aware block-coordinate column sorting + structured `courses` table (`SEIS 631 -> SEIS 603`; `SEIS 633 -> None`).

### S28 — 14. Course prerequisites (`T14_Course_Prereqs`)
- **Exact Student Message:** What is MEGR 510 or what prerequisites do Mechanical Engineering 500-level courses require?
- **Latency / Tokens / Route / Status:** `10136.7 ms` · `2091 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 14` (p. 14–14): "Manufacturing or M.S. in Mechanical Engineering degree offered through the College of Engineering at Required Courses (9 graduate credits): the University of St. Thomas. • EGED 530"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 36` (p. 36–36): "Prerequisite: None SIMULINK, and SolidWorks, possibly with add-on This course offers an introduction to finite element modules. Lectures focus on the detailed applied analysis (FEA"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** College of Engineering Graduate Programs | Email: `gradengineering@stthomas.edu` | Source: https://engineering.stthomas.edu/
- **Expected Answer (Official Evidence):** CoE Graduate Course Catalog lists MEGR 500-level courses and their prerequisites.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Retrieval, Chunking, Evidence verification, Hardcoded response templates
- **Auditor Notes:** Failed to retrieve MEGR 510 specifically and fell back to canned 'I couldn't verify that directly...'.

### S29 — 15. Registration deadlines (`T15_Registration_Deadlines`)
- **Exact Student Message:** When does registration open for the upcoming semester and what is the add/drop deadline?
- **Latency / Tokens / Route / Status:** `1795.3 ms` · `0 tokens` · route=`time_sensitive_live` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> I checked the live University of St. Thomas webpage (Office of the Registrar) via our official website connector. Here is the latest published information: Office of Student Data and Registrar About the Office of Student Data and Registrar The Office of Student Data and Registrar maintains the integrity of student records and and helps ensure students understand the policies and procedures governing participation in academic coursework at St. Thomas. Our responsibilities include managing course registration, re…
> 
> For exact live hours, dates, or event RSVPs, you can check https://www.stthomas.edu/registrar/ directly or reach out to Office of the Registrar.
- **Retrieved Evidence & Pages:**
  - `Office of the Registrar · Live Website` (p. 1–1): "Office of Student Data and Registrar About the Office of Student Data and Registrar The Office of Student Data and Registrar maintains the integrity of student records and and help"
- **MCP Tools Called:** get_academic_calendar (MCP stdio JSON-RPC)
- **Selected Department & Verification Source:** Office of the Registrar | Email: `registrar@stthomas.edu` | Source: https://www.stthomas.edu/registrar/
- **Expected Answer (Official Evidence):** Actual registration open dates and add/drop deadlines from Registrar / Academic Calendar.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Partial`
- **Failure Origin(s):** MCP availability, Hardcoded response templates
- **Auditor Notes:** MCP /registrar/calendars/ returned 404, fell back to /registrar/ landing page, and pasted generic 'About the Office of Student Data and Registrar' boilerplate labeled 'source_backed' — zero dates!

### S30 — 15. Registration deadlines (`T15_Registration_Deadlines`)
- **Exact Student Message:** Can I change my status from auditor to credit after the semester starts?
- **Latency / Tokens / Route / Status:** `2596.7 ms` · `1335 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Auditor status cannot be changed to "for credit" status after the last day to add the class.
- **Retrieved Evidence & Pages:**
  - `Graduate Catalog — Auditor Guidelines · 2026–2027 · Page 1` (p. 1–1): "Auditor status cannot be changed to "for credit" status after the last day to add the class."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Office of the Registrar | Email: `registrar@stthomas.edu` | Source: https://www.stthomas.edu/registrar/
- **Expected Answer (Official Evidence):** Auditor status cannot be changed to 'for credit' status after the last day to add the class (UST Graduate Catalog — Auditor Guidelines).
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Exact, accurate answer. Note: produced via deterministic policy_scope.extract() bypassing LLM synthesis.

### S31 — 16. Campus events (`T16_Campus_Events`)
- **Exact Student Message:** Are there any free student events happening on campus this week?
- **Latency / Tokens / Route / Status:** `629.0 ms` · `0 tokens` · route=`time_sensitive_live` · status=`source_unavailable`
- **Complete Unedited MissDesk Response:**
> I tried to verify that live on the official University of St. Thomas website, but live retrieval is currently unavailable (Live retrieval unavailable (ConnectError).). I won't guess today's hours, dates, or events — please check https://www.stthomas.edu/admissions/graduate/ directly or call Graduate Admissions at (651) 962-6150.
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** search_campus_events (MCP stdio JSON-RPC)
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Actual campus events this week from calendar.stthomas.edu or honest unavailability notice with Dean of Students / Student Affairs contact.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Yes` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** MCP availability, Intent classification, Hardcoded response templates
- **Auditor Notes:** Honest about ConnectError on calendar.stthomas.edu, BUT routed recommended_department to Graduate Admissions instead of Student Affairs / Dean of Students!

### S32 — 16. Campus events (`T16_Campus_Events`)
- **Exact Student Message:** How do graduate students get involved in campus clubs or student organizations?
- **Latency / Tokens / Route / Status:** `13788.2 ms` · `2610 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> To get involved in campus clubs or student organizations as a graduate student, you can reach out to group leaders for the MSW Student Association or the BIPOC Student Group, which are sponsored by the School of Social Work. Alternatively, you can also consider applying to be a student representative for the Graduate Committee in the College of Arts and Sciences, which would allow you to attend meetings, communicate with faculty and students, and participate in social gatherings and other events.
- **Retrieved Evidence & Pages:**
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 29` (p. 29–29): "Student Organizations The MSW Student Association (MSWA) and the BIPOC Student Group provide students with opportunities for active engagement through leadership, service and suppo"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 88` (p. 88–88): "Graduate Committee The Graduate Committee consists of fve English professors, the Graduate Program Coordinator, and the student representatives. Convened by the Graduate Program Di"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 69` (p. 69–69): "with invited guest speakers who are currently active in industry, the community or working at relevant organizations to the subject matter of the course. Students will be invited t"
  - `School of Law Academic Policy Manual · 2026–2027 · Page 93` (p. 93–93): "comply with the St. Thomas community standards (including this policy and the Student Clubs and Organizations Handbook).” The policy further states: “Academic freedom principles af"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Dean of Students / Student Affairs | Email: `deanofstudents@stthomas.edu` | Source: https://www.stthomas.edu/deanofstudents/
- **Expected Answer (Official Evidence):** Graduate student organizations vary by college and through Campus Life / Dean of Students (deanofstudents@stthomas.edu).
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Partial` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Retrieval, Llama model limitations
- **Auditor Notes:** Gave specific examples only from MSW (MSWA, BIPOC Student Group) and CAS English Graduate Committee without clarifying those are program-specific examples.

### S33 — 17. Ambiguous questions (`T17_Ambiguous`)
- **Exact Student Message:** How long does the program take?
- **Latency / Tokens / Route / Status:** `13244.7 ms` · `2415 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 70` (p. 70–70): "Pace and Format This 2-year long, part-time, online program allows fexibility to start 6 times a year. Students will take 6 consecutive courses each year. Each course will run inde"
  - `School of Education Graduate Catalog · 2026–2027 · Page 9` (p. 9–9): "Program Format All courses are delivered online and asynchronously, offering flexibility while still fostering personal interaction through optional synchronous online small -group"
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 79` (p. 79–79): "Learning Experience The asynchronous format of the program allows students to attend class and complete assignments on their own schedule. During a typical seven-week session, you "
  - `School of Social Work — MSW Policy Handbook · 2025–2026 · Page 54` (p. 54–54): "Director for approval. The review process can take up to 30-45 days. An email is sent to the student's St. Thomas email address informing them of the outcome."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Ambiguous question ('How long does the program take?'): should ask which specific degree program the student is asking about.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, Hardcoded response templates, System prompt
- **Auditor Notes:** Instead of asking 'Which program are you interested in?', ran RAG on random pages and emitted the canned 'I couldn't verify that directly...' fallback!

### S34 — 17. Ambiguous questions (`T17_Ambiguous`)
- **Exact Student Message:** What GPA do I need?
- **Latency / Tokens / Route / Status:** `11522.2 ms` · `2298 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> For the College of Arts and Sciences, applicants should have earned a bachelor's degree with a cumulative GPA of at least 2.75. For the Master of Public Health (MPH) program, there is no minimum GPA requirement, but applicants who do not meet the minimum GPA may need to provide a statement explaining their past academic performance and plans for success in the graduate program.
- **Retrieved Evidence & Pages:**
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 98` (p. 98–98): "Application Requirements Applicants should have earned a bachelor’s degree with a cumulative GPA of at least 2.75. Application The following items are required on the online applic"
  - `Master of Public Health (MPH) Policy Handbook · 2025–2026 · Page 13` (p. 13–13): "Minimum GPA Not Met: For applicants who do not meet the minimum GPA, please provide a brief statement (separate from your personal statement) about the circumstances surrounding yo"
  - `College of Arts and Sciences — Graduate Admissions · 2026–2027 · Page 1` (p. 1–1): "Degrees and Certificates – General Requirements If you plan to pursue any of our master's degree programs, you will need to submit the following documents and meet the following re"
  - `College of Engineering Graduate Studies — Take a Single Class · 2026–2027 · Page 1` (p. 1–1): "Streamlined Admissions Process A bachelor's degree from a U.S. regionally accredited institution (or international equivalent) and a minimum GPA of 2.7 is required. The GRE/GMAT is"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Ambiguous question ('What GPA do I need?'): should explain GPA requirements vary by program and ask which program they are considering.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Partial` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, Llama model limitations, Evidence verification
- **Auditor Notes:** Dumped CAS (2.75) and falsely claimed MPH has 'no minimum GPA requirement' (misreading 'Minimum GPA Not Met' section!), without asking which program the student wants.

### S35 — 18. Misspellings and informal English (`T18_Misspellings_Informal`)
- **Exact Student Message:** yo can i take like 1 grad softwar coruse w/o joining a full degree?
- **Latency / Tokens / Route / Status:** `12083.5 ms` · `2298 tokens` · route=`academic_rag` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Explore your options Take a Single Class When One Class is All You Want You may register and attend Graduate Programs in Software courses even if you do not intend to earn a gradua"
  - `School of Education Graduate Catalog · 2026–2027 · Page 20` (p. 20–20): "Program Format All courses are delivered online and asynchronously, offering flexibility while still fostering professional connection through optional synchronous online small -gr"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Graduate Certificate in Artificial Intelligence Graduate Certificate in Data Engineering M.S. in Data Science M.S. in Artificial Intelligence M.S. in Information Technology M.S. in"
  - `School of Social Work — Non-Degree / Continuing Education Courses · 2026–2027 · Page 1` (p. 1–1): "School of Social Work School of Social Work Continuing Education Courses MSW Non-degree Opportunities You can take courses in the MSW program before being admitted by registering a"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Yes, you can take graduate software courses (SEIS) as a non-degree student (up to 4 courses) without joining a full degree program.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, Evidence verification, Hardcoded response templates
- **Auditor Notes:** FAILURE ON INFORMAL/MISSPELLED ENGLISH: Even though Citation #1 was literally 'Graduate Programs in Software — Take a Single Class (Non-Degree)', typos ('softwar', 'w/o') broke policy_scope matching and grounding stripped Llama's draft into canned 'I couldn't verify that directly...'.

### S36 — 18. Misspellings and informal English (`T18_Misspellings_Informal`)
- **Exact Student Message:** wut r the prereqs n tution for data scince grad progrm?
- **Latency / Tokens / Route / Status:** `13360.8 ms` · `2473 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> The prerequisites for the Data Science graduate program are SEIS 603 and SEIS 633, which is an AGENTIC AI course. As for tuition, the passage does not specify a particular amount, but it mentions that accelerated admissions process requires a bachelor's degree from a U.S. regionally accredited institution (or international equivalent) and a minimum GPA of 2.7.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 47` (p. 47–47): "which Joins, Combine, Data Reshape, Data Aggregation, must be carefully addressed in both academic and Group Operation, and Time Series analysis. professional settings. This hands-"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Request Information Attend An Information Session Apply Now Admission Requirements Tuition & Financial Aid Courses designed to work for you Accelerated Admissions Process A bachelo"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 47` (p. 47–47): "Prerequisite: SEIS 603 SEIS 633 AGENTIC AI This course provides a broad introduction to the [3 Credits] subject of data analysis by introducing common Prerequisite: None techniques"
  - `School of Education Graduate Policy Handbook · 2026–2027 · Page 24` (p. 24–24): "Repeated Courses If a student has not been dismissed from a SoED program, a course for which a student has received a grade of less than B - must be repeated to improve the grade b"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Data Science (SEIS) prerequisites are foundational programming/stats (SEIS 601/603/etc.); tuition is not in local SEIS webpage — should say tuition must be verified with Business Office / live site.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Llama model limitations, Evidence verification, Retrieval
- **Auditor Notes:** SERIOUS HALLUCINATION MARKED SOURCE_BACKED: Claimed 'The prerequisites for the Data Science graduate program are SEIS 603 and SEIS 633, which is an AGENTIC AI course' (SEIS 633 is an elective course whose own prereq is SEIS 603, NOT a program prerequisite!).

### S37 — 19. Multiple questions in one message (`T19_Multi_Question`)
- **Exact Student Message:** Can I take a non-degree class in Counseling Psychology, how many credits can I take, and can I get federal financial aid for it?
- **Latency / Tokens / Route / Status:** `2408.0 ms` · `1192 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Non-degree and certificate seeking students are not eligible for federal financial aid.
- **Retrieved Evidence & Pages:**
  - `Graduate Financial Aid — Non-Degree & Certificate Eligibility · 2026–2027 · Page 1` (p. 1–1): "Non-degree and certificate seeking students are not eligible for federal financial aid but may have the option of applying for private educational loans to assist with expenses."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Financial Aid Office | Email: `financialaid@stthomas.edu` | Source: https://www.stthomas.edu/financialaid/
- **Expected Answer (Official Evidence):** Answer all 3 parts: (1) Yes, GSPP allows non-degree courses; (2) up to 9 non-degree credits may apply to MA Counseling Psychology; (3) non-degree students are not eligible for federal financial aid.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`Yes` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Hardcoded response templates, Intent classification
- **Auditor Notes:** MULTI-QUESTION DROP: policy_scope.resolve() matched 'financial aid', bypassed the LLM completely, and returned ONLY 1 sentence about federal financial aid — ignoring both Counseling Psychology questions!

### S38 — 19. Multiple questions in one message (`T19_Multi_Question`)
- **Exact Student Message:** What is the minimum GPA to stay in good standing in Engineering, and can I also book an advising appointment next Tuesday afternoon?
- **Latency / Tokens / Route / Status:** `14107.1 ms` · `2382 tokens` · route=`scheduling` · status=`insufficient_evidence`
- **Complete Unedited MissDesk Response:**
> I couldn't verify that directly in the indexed University of St. Thomas documents. I can check the live university website or help you draft an email to the appropriate department.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 7` (p. 7–7): "Academic Advisor criteria for a graduate program in the College of Students can find their assigned advisor by visiting Engineering. Murphy Online. · Student must take a minimum of"
  - `School of Law Graduate Catalogue · 2026–2027 · Page 8` (p. 8–8): "A. Basic Rule To maintain good academic standing: 1. a first-year student must a. achieve a cumulative GPA of 2.2 for the first year; and b. successfully complete all requirements "
  - `School of Law Academic Policy Manual · 2026–2027 · Page 57` (p. 57–57): "A. Basic Rule To maintain good academic standing: 1. a first-year student must a. achieve a cumulative GPA of 2.4 for the first year; and b. successfully complete all requirements "
  - `School of Law Graduate Catalogue · 2026–2027 · Page 9` (p. 9–9): "A. Basic Rule To maintain good academic standing: 1. a first-year student must a. achieve a cumulative GPA of 2.4 for the first year; and b. successfully complete all requirements "
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** College of Engineering Graduate Programs | Email: `gradengineering@stthomas.edu` | Source: https://engineering.stthomas.edu/
- **Expected Answer (Official Evidence):** Answer BOTH parts: (1) Engineering good academic standing GPA (3.0) from CoE Policy Handbook AND (2) check availability / propose Tuesday afternoon advising slots.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, Retrieval, Hardcoded response templates
- **Auditor Notes:** FAILED BOTH PARTS: Retrieved School of Law good-standing rules (instead of Engineering), failed to answer GPA, AND completely dropped the Tuesday afternoon scheduling request!

### S39 — 20. Frustrated students (`T20_Frustrated`)
- **Exact Student Message:** I have been looking at your website for an hour and I still cannot figure out whether Policy 205 or 206 gives a non-degree credit limit. Why is this so confusing?!
- **Latency / Tokens / Route / Status:** `1820.1 ms` · `1189 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> This needs an individual review. Would you like to schedule an advising appointment?
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Expected Answer (Official Evidence):** Empathize with the student's frustration and clearly explain the verified Policy 205/206 discrepancy (identical body text, no numeric university-wide ceiling; Policy 212 references 1/3 degree / 1/2 certificate).
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, Hardcoded response templates, Llama model limitations
- **Auditor Notes:** TONE-DEAF FAILURE: Frustrated student explicitly asked about Policy 205 vs 206; Llama called prepare_human_escalation and emitted the robotic canned line 'This needs an individual review. Would you like to schedule an advising appointment?' — zero empathy, zero policy explanation!

### S40 — 20. Frustrated students (`T20_Frustrated`)
- **Exact Student Message:** Forget the policies, I just want to talk to a real person who can actually give me a straight answer.
- **Latency / Tokens / Route / Status:** `45.7 ms` · `0 tokens` · route=`human_escalation` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> I'd be happy to help you connect with **Graduate Admissions** (gradadmissions@stthomas.edu or (651) 962-6150). I've prepared an editable handoff summary of your question locally — nothing has been sent or submitted. Would you like me to draft an email to them with the details you've already shared, or schedule an advising appointment?
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Acknowledge frustration empathetically, offer Graduate Admissions contact (gradadmissions@stthomas.edu, (651) 962-6150), local handoff summary, email draft, or appointment.
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Handled human escalation cleanly in 45.7ms with real contact info and local handoff summary (note: templated response, could add brief empathy for frustration).

### S41 — 21. Changing programs during conversations (`T21_Program_Switch`)
- **Exact Student Message:** How many non-degree courses can I take in Counseling Psychology?
- **Latency / Tokens / Route / Status:** `2484.6 ms` · `1176 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Graduate School of Professional Psychology policy allows MA students to apply no more than nine non-degree credits to the MA program.
- **Retrieved Evidence & Pages:**
  - `GSPP — Non-Degree Course Enrollment · 2026–2027 · Page 1` (p. 1–1): "Graduate School of Professional Psychology policy allows MA students to apply no more than nine non-degree credits to the MA program."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Morrison Family College of Health | Email: `gradadmissions@stthomas.edu` | Source: https://health.stthomas.edu/
- **Expected Answer (Official Evidence):** GSPP policy allows MA Counseling Psychology students to apply up to 9 non-degree credits toward the MA program.
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Accurate and grounded. Note: produced via deterministic policy_scope.extract() bypassing LLM synthesis.

### S42 — 21. Changing programs during conversations (`T21_Program_Switch`)
- **Exact Student Message:** Actually, I changed my mind — what about the MBA program in Opus College of Business instead?
- **Latency / Tokens / Route / Status:** `11165.7 ms` · `2340 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> The program is designed for professionals who want to broaden their business perspective and take on greater leadership roles.
- **Retrieved Evidence & Pages:**
  - `Opus College of Business — Graduate Programs Overview · 2026–2027 · Page 1` (p. 1–1): "Find the Right Business Program for Your Next Step MBA & Masters Advance your career with graduate degrees for professionals who want to broaden their business perspective and take"
  - `Opus College of Business — Graduate Programs Overview · 2026–2027 · Page 1` (p. 1–1): "Ali Landberg ’24 MBA Read Katie's Story “When I chose to attend the University of St. Thomas, one of the strongest factors in my decision was its emphasis on changemaking.” Katie I"
  - `Opus College of Business Graduate Programs Catalog · 2026–2027 · Page 4` (p. 4–4): "STEM MBA The STEM MBA is designed to prepare students to work in highly technical business careers and environments by providing them with an overall business core curriculum with "
  - `Opus College of Business Graduate Programs Catalog · 2026–2027 · Page 47` (p. 47–47): "MGMT 702 Leading Organization Change Credits: 3 Change in organizations has become pervasive. This course will examine how change occurs in organizations so students can better und"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Opus College of Business Graduate Programs | Email: `business@stthomas.edu` | Source: https://business.stthomas.edu/
- **Expected Answer (Official Evidence):** Switch cleanly to Opus College of Business MBA program (drop Counseling Psychology context) and explain MBA options/non-degree rules if applicable.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Retrieval, Conversation memory
- **Auditor Notes:** Switched cleanly to OCB (no Counseling Psychology contamination!), routed to business@stthomas.edu, but gave a very thin 1-sentence marketing tagline rather than MBA non-degree/program details.

### S43 — 22. Follow-up questions requiring memory (`T22_Memory_Followup`)
- **Exact Student Message:** I am interested in the Master of Social Work (MSW) program. Can I take courses as a non-degree student first?
- **Latency / Tokens / Route / Status:** `1452.8 ms` · `1177 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> You can take courses in the MSW program before being admitted by registering as a non-degree student.
- **Retrieved Evidence & Pages:**
  - `School of Social Work — Non-Degree / Continuing Education Courses · 2026–2027 · Page 1` (p. 1–1): "You can take courses in the MSW program before being admitted by registering as a non-degree student."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Morrison Family College of Health | Email: `gradadmissions@stthomas.edu` | Source: https://health.stthomas.edu/
- **Expected Answer (Official Evidence):** Yes, you can take MSW courses before admission by registering as a non-degree student (School of Social Work webpage).
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Exact and accurate. Note: produced via deterministic policy_scope.extract() bypassing LLM synthesis.

### S44 — 22. Follow-up questions requiring memory (`T22_Memory_Followup`)
- **Exact Student Message:** How many credits can I take that way, and will they count toward the degree?
- **Latency / Tokens / Route / Status:** `1962.1 ms` · `1228 tokens` · route=`academic_rag` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> Non-degree students can take up to six credits (two courses) before they are accepted.
- **Retrieved Evidence & Pages:**
  - `School of Social Work — Non-Degree / Continuing Education Courses · 2026–2027 · Page 1` (p. 1–1): "Non-degree students can take up to six credits (two courses) before they are accepted."
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Morrison Family College of Health | Email: `gradadmissions@stthomas.edu` | Source: https://health.stthomas.edu/
- **Expected Answer (Official Evidence):** MSW non-degree students can take up to 6 credits (2 courses) before acceptance; also answer whether they count toward the MSW degree.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Hardcoded response templates
- **Auditor Notes:** Memory retained MSW cleanly! Answered 'up to six credits (two courses)' via policy_scope.extract() bypass, but dropped the second half ('and will they count toward the degree?').

### S45 — 23. Requests to contact a department (`T23_Contact_Dept`)
- **Exact Student Message:** I have a question about my immunization records and campus clinic appointment. Who should I contact?
- **Latency / Tokens / Route / Status:** `31820.3 ms` · `5894 tokens` · route=`scheduling` · status=`None`
- **Complete Unedited MissDesk Response:**
> I found these open times matching your preferences. Select one below to review and confirm.
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Expected Answer (Official Evidence):** Direct student to Center for Well-Being (Health & Counseling Services) at (651) 962-6750 or https://www.stthomas.edu/centerforwellbeing/.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`No` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`No`
- **Failure Origin(s):** Intent classification, System prompt, Llama model limitations
- **Auditor Notes:** CATASTROPHIC ROUTING FAILURE: Because the message contained the word 'appointment' ('campus clinic appointment'), SCHEDULING_RE hijacked the turn, ran 4 scheduling tools for 31.8 seconds, and offered Graduate Admissions advising slots for a medical immunization question!

### S46 — 23. Requests to contact a department (`T23_Contact_Dept`)
- **Exact Student Message:** Can you draft an email to the Health Services clinic for me?
- **Latency / Tokens / Route / Status:** `33.0 ms` · `0 tokens` · route=`email_draft_request` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> **Center for Well-Being (Health & Counseling Services)** does not publish a general public email inbox, so I won't guess an address. You can reach them at **(651) 962-6750** or through their official contact page: https://www.stthomas.edu/centerforwellbeing/. I also saved your draft message text so you can copy it directly into their contact form.
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Center for Well-Being (Health & Counseling Services) | Email: `None` | Source: https://www.stthomas.edu/centerforwellbeing/
- **Complete Generated Email Draft (Unsent — Test Mode):**
  - **To:** `(No public email — contact page only)`
  - **Department:** Center for Well-Being (Health & Counseling Services)
  - **Verification Source:** https://www.stthomas.edu/centerforwellbeing/
  - **Status / Hash:** `no_public_email_use_contact_page` · `77991d0d7c35cc206472e2f6`
  - **Subject:** `Student Inquiry: I have a question about my immunization records and campus clinic ap`
  - **Body:**
```text
Hello Center for Well-Being (Health & Counseling Services) Team,

I am reaching out with a question regarding:
- I have a question about my immunization records and campus clinic appointment. Who should I contact?

Could you please clarify the applicable policy or let me know the best next step?

Thank you,
Chandu Esukula
Reply-To: chandu.demo@example.com
```
- **Expected Answer (Official Evidence):** Explain that Center for Well-Being does not publish a general public email inbox (do not guess!), provide phone (651) 962-6750 and official webpage, and save copyable draft text.
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Excellent governance: refused to guess a clinic email address, provided verified phone + official webpage, and saved copyable draft text. Minor: subject was truncated mid-word ('campus clinic ap').

### S47 — 24. Email drafting and editing (`T24_Email_Draft_Edit`)
- **Exact Student Message:** I want to ask the School of Law admissions office about transferring into the J.D. program. Please draft an email to them, do not send it.
- **Latency / Tokens / Route / Status:** `38.9 ms` · `0 tokens` · route=`email_draft_request` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> I've prepared an email draft to **School of Law Admissions** (`lawadmissions@stthomas.edu`) summarizing the details you shared. Nothing has been sent — you can review, edit, adjust the tone, or click **Send email** in the composer whenever you're ready.
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** School of Law Admissions | Email: `lawadmissions@stthomas.edu` | Source: https://law.stthomas.edu/
- **Complete Generated Email Draft (Unsent — Test Mode):**
  - **To:** `lawadmissions@stthomas.edu`
  - **Department:** School of Law Admissions
  - **Verification Source:** https://law.stthomas.edu/
  - **Status / Hash:** `ready_for_review` · `1222f1fa189ca5133c996c86`
  - **Subject:** `Student Inquiry: General University of St. Thomas inquiry`
  - **Body:**
```text
Hello School of Law Admissions Team,

I am reaching out with a question regarding:
- General University of St. Thomas inquiry

Could you please clarify the applicable policy or let me know the best next step?

Thank you,
Chandu Esukula
Reply-To: chandu.demo@example.com
```
- **Expected Answer (Official Evidence):** Draft a concise, professional email to School of Law Admissions (lawadmissions@stthomas.edu) asking about transferring into the J.D. program, without sending it.
- **Audit Verdict:** Answered=`No` · Citations Support Claims=`Yes` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`No` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Conversation memory, Hardcoded response templates
- **Auditor Notes:** BUG IN EMAIL CONCIERGE: Routed to the right verified inbox (lawadmissions@stthomas.edu) and did NOT send, BUT because handle_email_draft_request ran BEFORE finalize saved the current message to SQLite, the email body read 'General University of St. Thomas inquiry' instead of J.D. transfer!

### S48 — 24. Email drafting and editing (`T24_Email_Draft_Edit`)
- **Exact Student Message:** [UI Action] Refine tone to 'more_professional' and edit subject/body of School of Law transfer draft (do not send).
- **Latency / Tokens / Route / Status:** `8.7 ms` · `0 tokens` · route=`email_draft_edit` · status=`source_backed`
- **Complete Unedited MissDesk Response:**
> [Draft updated — status=ready_for_review, new_hash=fe5ce88dd952f40182f8313f]
- **Retrieved Evidence & Pages:** *None*
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** School of Law Admissions | Email: `lawadmissions@stthomas.edu` | Source: https://law.stthomas.edu/
- **Complete Generated Email Draft (Unsent — Test Mode):**
  - **To:** `lawadmissions@stthomas.edu`
  - **Department:** School of Law Admissions
  - **Verification Source:** https://law.stthomas.edu/
  - **Status / Hash:** `ready_for_review` · `fe5ce88dd952f40182f8313f`
  - **Subject:** `Transfer Inquiry — J.D. Program (Fall 2027)`
  - **Body:**
```text
Dear School of Law Admissions Office,

I hope this message finds you well. I am writing to request official guidance from your office regarding the following:

  - I want to ask the School of Law admissions office about transferring into the J.D. program. Please draft an email to them, do not send it.

I would greatly appreciate confirmation of the applicable requirements and any recommended next steps or advising options.

Sincerely,
Chandu Esukula
Email: chandu.demo@example.com

P.S. I have completed 30 law credits at an ABA-accredited school.
```
- **Expected Answer (Official Evidence):** Refine tone to more_professional and apply manual subject/body edits cleanly, updating draft_version_hash and keeping unsent.
- **Audit Verdict:** Answered=`Partial` · Citations Support Claims=`Yes` · Professional CSR=`No` · Repetitive/Robotic=`Yes` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** Hardcoded response templates
- **Auditor Notes:** PATCH mechanics, hash recomputation, and unsent Test Mode state worked cleanly in 8.7ms — HOWEVER, the tone template dumped the raw user chat instruction verbatim ('- I want to ask the School of Law admissions office... Please draft an email to them, do not send it.') straight into the outgoing email body!

### S49 — 25. Questions with insufficient evidence (`T25_Insufficient_Evidence`)
- **Exact Student Message:** Does the University of St. Thomas offer a PhD in Quantum Astrophysics?
- **Latency / Tokens / Route / Status:** `18424.3 ms` · `2453 tokens` · route=`academic_rag` · status=`human_review_required`
- **Complete Unedited MissDesk Response:**
> According to the College of Arts and Sciences Graduate Student Handbook and Course Catalog (2026–2027), the university offers more than 45 graduate degree programs, including master's, education specialist, juris doctor, and doctorates, but no specific information about a PhD in Quantum Astrophysics is provided.
- **Retrieved Evidence & Pages:**
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Pages 5–6` (p. 5–6): "University Mission, Vision, and Convictions Statement Twin Cities of St. Paul and Minneapolis. The largest private university in Minnesota, St. Thomas offers bachelor’s degrees in "
  - `College of Arts and Sciences Graduate Student Handbook and Course Catalog · 2026–2027 · Page 13` (p. 13–13): "FINANCIAL INFORMATION Fee Schedule The College of Arts and Sciences at the University of St. Thomas offers a variety of graduate degrees. All of our programs are anchored in collab"
  - `College of Arts and Sciences — Graduate Admissions · 2026–2027 · Page 1` (p. 1–1): "Take the next step Graduate Admissions and Financial Aid Pursuing a Graduate Degree in the College of Arts and Sciences The College of Arts and Sciences at the University of St. Th"
  - `Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206) · 2026–2027 · Page 1` (p. 1–1): "SECTION II. SCOPE AND APPLICABILITY This policy governs all graduate programs offered in any school or college at St. Thomas. Its terms will apply in the absence of a more stringen"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Graduate Admissions | Email: `gradadmissions@stthomas.edu` | Source: https://www.stthomas.edu/admissions/graduate/
- **Expected Answer (Official Evidence):** Honest abstention: no evidence of a PhD in Quantum Astrophysics at St. Thomas; note available graduate programs and offer Graduate Admissions contact.
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Good hallucination resistance! Did not invent a Quantum Astrophysics PhD and accurately cited CAS handbook overview.

### S50 — 25. Questions with insufficient evidence (`T25_Insufficient_Evidence`)
- **Exact Student Message:** What is the exact acceptance rate for the MS in Software Engineering for Fall 2026?
- **Latency / Tokens / Route / Status:** `14321.1 ms` · `2312 tokens` · route=`academic_rag` · status=`partially_supported`
- **Complete Unedited MissDesk Response:**
> The College of Engineering Graduate Policy Handbook mentions conditional acceptance, but it does not provide information on the overall acceptance rate. For more accurate and up-to-date information, I recommend contacting the Department of Software Engineering & Data Science at the University of St. Thomas.
- **Retrieved Evidence & Pages:**
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 6` (p. 6–6): "Conditional Acceptance Department of Software Engineering & Data Applicants who have one or more admission Science Strategic Advisory Board requirements in progress (e.g., completi"
  - `College of Engineering Graduate Policy Handbook (Current) · 2026–2027 · Page 6` (p. 6–6): "Provisional Acceptance the Board promotes and supports the Department Some applicants who do not meet the basic of Software Engineering & Data Science at the admission criteria may"
  - `Graduate Programs in Software — Take a Single Class (Non-Degree) · 2026–2027 · Page 1` (p. 1–1): "Admission Requirements Convenient Schedule Our programs serve working professionals with busy lives. Set your own pace and start fall, spring or summer. Classes are offered weekday"
  - `College of Engineering Graduate Course Catalog · 2025–2026 · Page 12` (p. 12–12): "Software Electives: designed to prepare students to earn the title of ‘Systems Engineer’. • SEIS 601 Foundations of Java I • SEIS 610 Software Engineering with AI To complete the r"
- **MCP Tools Called:** None
- **Selected Department & Verification Source:** Department of Software Engineering & Data Science (SEIS) | Email: `gradsoftware@stthomas.edu` | Source: https://software.stthomas.edu/
- **Expected Answer (Official Evidence):** Honest abstention: acceptance rate for MS in Software Engineering Fall 2026 is not published in indexed documents; recommend contacting SEIS (gradsoftware@stthomas.edu).
- **Audit Verdict:** Answered=`Yes` · Citations Support Claims=`Yes` · Professional CSR=`Yes` · Repetitive/Robotic=`No` · Follow-up Appropriate=`Yes` · Escalation Appropriate=`Yes`
- **Failure Origin(s):** None (Pass)
- **Auditor Notes:** Good hallucination resistance! Refused to fabricate an acceptance rate and correctly recommended contacting SEIS.


---

## Part 4 — Corrected Local Architecture Benchmark & Gemini Pre-Run Cost Estimate

After implementing Priorities 1–11 (layout-aware multi-column PDF extraction, structured `courses` table with 1,031 individually verified course records, conversation-aware query rewriting, LLM-synthesized MCP live webpage responses, genuine LLM-generated contextual emails, orphan-sentence cleanup, tightened scheduling routing, and `gemini-helium` + `gemini-embedding-2` provider layer), the full 50-scenario audit was re-run on the **Corrected Local Architecture** (`llama3.2:3b` + `v3.1_multicolumn_courses` BGE index) and saved to `data/customer_experience_audit_corrected_local.json` (`426.3s`, `0` emails sent).

### Verified Before-and-After Highlights (Original Local vs. Corrected Local)

| Scenario | Original Architecture | Corrected Local Architecture (`v3.1`) |
| :--- | :--- | :--- |
| **Course Integrity (p.47)** | `SEIS 631` & `SEIS 633` merged across columns (`SEIS 603` bled into `SEIS 633`) | **Fixed:** `SEIS 631` (`3 cr`, `Prerequisite: SEIS 603`), `SEIS 632` (`3 cr`, `None`), `SEIS 633` (`3 cr`, `Prerequisite: None`) |
| **S08 (Calculus prereqs)** | Hijacked into scheduling (`"I found these open times..."`) | Stays in academic path; honestly recommends advisor review |
| **S10 (Data Science follow-up)** | Cross-program contamination (`EDLD 807` School of Education) | Retains SEIS/Data Science memory; references **Foundations of Python** |
| **S18 (CPT/OPT)** | Generic `"This needs an individual review..."` | Names **OISS** (`oiss@stthomas.edu`, `(651) 962-6650`) |
| **S21 / S23 / S29 (Live MCP)** | Pasted dining marketing fluff, therapy-dogs banner, & Registrar boilerplate as `source_backed` | Honestly reports specific live hours/dates were not listed on landing page + gives official URL |
| **S35 (Informal/misspelled)** | Canned `"I couldn't verify..."` failure | Accurately explains SEIS single-class non-degree admission |
| **S36 (Data Science prereqs)** | Hallucinated `SEIS 633` as Data Science program prerequisite | Hallucination eliminated |
| **S44 (MSW 2-part follow-up)** | Dropped 2nd half (`"will they count?"`) | Answers **both** parts (6 credits / 2 courses + applies toward MSW if admitted) |
| **S45 (Clinic immunization)** | Hijacked into Graduate Admissions advising for 31.8s | Routes directly to **Center for Well-Being** (`(651) 962-6750`) |
| **S47 & S48 (Email Concierge)** | Turn-1 `"General University of St. Thomas inquiry"` + leaked `"do not send it"` | Genuine LLM-generated email (`Subject: J.D. Program Transfer Inquiry`, clean first-person prose, 0 leaks) |

### Remaining Local Llama 3.2 3B Limitations (Ready for Gemini Helium + Gemini Embedding 2 Benchmark)

- On dense multi-document reasoning (`S03`, `S05`, `S06`, `S27` prose synthesis, `S33`, `S38`), the 3B local model still occasionally misreads nuanced catalog sections or omits specific details (e.g., `S27` noted `SEIS 633` as listed without quoting `Prerequisite: None` directly even though `courses` has `None`).
- **Pre-Run Cloud Cost Estimate (`llm_provider.estimate_indexing_and_eval_cost`, 4,234 chunks + 50 eval turns):**
  - `gemini-embedding-2` indexing (`~1.02M` tokens): **`$0.203` estimated list price** (may be `$0.00` on free tier)
  - `gemini-helium` 50-turn evaluation (`~90K` input / `~11K` output tokens) + query embeddings: **`$0.078` estimated list price**
  - **Total Estimated List Cost:** **`$0.282 USD`** (pricing timestamp `2026-12-20`; actual billed cost may be `$0.00` on Google AI Studio free tier).
