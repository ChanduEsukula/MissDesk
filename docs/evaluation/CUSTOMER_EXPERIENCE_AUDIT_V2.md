# Customer Experience Audit V2 — Adaptive & Corrective Agentic RAG

**Branch:** `feat/gemini-agentic-corrective-rag`  
**Fixtures:**
- Original Baseline: `data/customer_experience_audit.json` (50 scenarios)
- Corrected Local Architecture: `data/customer_experience_audit_corrected_local.json` (50 scenarios)
- 25 Mandatory Production `/chat` Regression Turns: `data/mandatory_25_production_results.json`
- 50 New Held-Out Scenarios: `data/held_out_50_scenarios.json`

## Key Verified Improvements (Real `/chat` & Chrome Browser Transcripts)
1. **Production Structured Course Lookup (`M01`, `M02`, `M03`):**
   - `M01` (`What are the prerequisites for SEIS 633?`): *"According to the verified course record, SEIS 633 - AGENTIC AI has no prerequisites."* (`lookup_course`, `courses=1`, `2.46s`, verified in Chrome with `0` console errors).
   - `M02` (`How many credits is Agentic AI?`): *"Agentic AI is a 3-credit course. It has no prerequisites."* (`1.41s`).
   - `M03` (`Difference between SEIS 631 and SEIS 633`): Accurately distinguishes `SEIS 631` (Data Preparation and Analysis, prerequisite `SEIS 603`) from `SEIS 633` (Agentic AI, no prerequisites).
2. **Corrective Retrieval & Academic MCP Fallback (`M07`, `M08`):**
   - `M07` (`Can I apply while taking Calculus I?`): Automatically triggered `corrective_mcp_fallback` (`search_university_website` + `sitemap.xml` + `engineering.stthomas.edu`).
   - `M08` (`How much will graduate tuition cost next fall?`): Triggered `corrective_query_rewrite` + live MCP sitemap discovery, locating the live `26-27-tuition-fees/index.html` page (HTTP 200 OK).
3. **Multi-Intent Handling (`M21`):**
   - *"What is the minimum GPA for Engineering, and can I book an advising appointment next Tuesday?"* → Answered Engineering minimum GPA (`2.7`) **and** attached `3` real human-approval advising offers in the same turn.
4. **Campus Clinic Routing (`M19`) & LLM Email Concierge (`M23`, `M24`):**
   - Immunization appointment routed directly to **Center for Well-Being** (`(651) 962-6750`, `https://www.stthomas.edu/centerforwellbeing/`).
   - Drafted and refined contextual emails without sending (`0` emails sent) and without leaking raw chat commands.

## Honest Remaining Local Llama 3.2 3B Limitations Observed in `M01–M25`
- **`M08` (Tuition generalization by 3B model):** Even after MCP retrieved the live Business Office tuition page, local `llama3.2:3b` still applied CAS's `$700/credit` rate to Mechanical Engineering.
- **`M25` (Frustration + "repeating"):** Local `llama3.2:3b` apologized warmly, then latched onto `"repeating"` from the retrieved passage and discussed `"Repeated Courses"` academic policy.
- Both limitations directly motivate running Configurations D/E/F with **Gemini Helium** once `GEMINI_API_KEY` is configured.


## Live `gemini-helium` (Configuration D) Verified Results (`data/mandatory_25_gemini_helium_bge_results.json`)
- **Authenticated Discovery:** `gemini-helium` confirmed available (`helium_available: true`, `probe_ok: true`, `1.66s`, 34 models discovered).
- **3-Document `gemini-embedding-2` Smoke Test:** **Passed 3/3** (`vectors_distinct: true`, `dim: 768`, `unit_normalized: true`, top-1 cosine scores `0.8996`, `0.7595`, `0.8991`).
- **Standout Quality Gains over Local Llama 3.2 3B:**
  - `M01` (`3.01s`) & `M02` (`2.96s`): Crisp, complete `SEIS 633` (`3` credits, **no prerequisites**) answers with SEIS department contact.
  - `M05` (`5.72s`): Accurately explained **both** MSME degree plans (ME bachelor's: 3 core + 7 electives vs. other STEM: 4 foundational courses) + non-degree option.
  - `M06` (`5.42s`) & `M07` (`5.25s`, `corrective_mcp_fallback`): Eliminated Llama's `"no prerequisites for Calculus I"` hallucination; gave an honest, nuanced answer referencing conditional admission and directing to `gradengineering@stthomas.edu`.
  - `M19` (`2.99s`): Crisp Center for Well-Being referral (`(651) 962-6750`, explicitly noting no public general email).
- **Real Free-Tier Operational Findings:**
  1. `gemini-embedding-2` Free Tier enforces `100` embed items/minute (`956 / 4,234` chunks are already cached in `data/rag_index/gemini_embedding_cache.sqlite` for resumable completion).
  2. `gemini-helium` thinking tokens truncated a few complex responses (`M03`, `M08`, `M09`, `M13`) before `thinking_budget=256` was added in `llm_provider.py`, and Free Tier quota exhausted after ~20 consecutive forced-Gemini turns (`M21–M25`), triggering safe fallback with `0` crashes (`auto` mode falls back seamlessly to local `llama3.2:3b`).
