# MissDesk Live Classroom Demo Script (10–12 Minutes)

**Branch:** `feat/gemini-agentic-corrective-rag` · **Verified Commit:** `e734e42`  
**URL:** `http://127.0.0.1:8765`

---

## Pre-Demo Checklist (30 Seconds)
1. Confirm the server is running (`http://127.0.0.1:8765`).
2. Check the bottom status indicator in the Assistant chat bar: **`gemini-helium connected (local standby)`** and top badge **`test mode`** (or optional Safe Live Gmail Demo Mode with `DEMO_SAFE_RECIPIENT_EMAIL` set in `.env` — see [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md)).
3. Use **Settings** to switch cleanly among the **10 synthetic demo profiles** (`Chandu`, `Maya`, `Alex`, `Priya`, `Jordan`, `Luis`, `Sam`, `Noor`, `Emma`, `Kai`) and click **`+ New conversation`** before starting each beat so each profile has a clean thread.

---

## Beat 1 — Structured SQLite Course DB + Conversation Memory (~1.5 min)
**Switch profile to `Alex`** → New conversation.
1. Ask: `whats seis 633?`
   - **Expected:** `SEIS 633 — Agentic AI`, 3 credits, no prerequisites, badge **`source backed`**, citation **`College of Engineering Graduate Course Catalog · 2025–2026 · Page 47`**.
2. Follow up: `prereqs?`
   - **Expected:** Retains `SEIS 633` from memory → exact **`no prerequisites`** (`source backed`, zero hedging).
3. Follow up: `how many credits?`
   - **Expected:** Concise 1-sentence answer: **`3 credits`**, **`source backed`** (no yellow warning banner).
- *Narration point:* "Multi-column PDFs previously merged SEIS 631's prerequisite into SEIS 633. Extracting 1,031 courses into SQLite eliminated that failure."

---

## Beat 2 — LLM-First Turn Planner (Typos + Elliptical Follow-Ups) & Live 9-Subdomain MCP (~2 min)
**Switch profile to `Chandu` (or `Priya`)** → New conversation.
1. Ask (deliberate typo): `tuituion cost`
   - **Expected:** Live Website MCP returns 2026–27 rates and asks which program.
2. Follow up (elliptical, no word "tuition"): `for ms in ai?`
   - **Expected:** LLM Turn Planner preserves `intent=tuition_or_aid` (`continue_narrow`), resolves `M.S. in Artificial Intelligence` (`seis`), calls Live Website MCP, and returns **`$1,390/credit`** (`$4,170` per 3-credit course) with live website citation chips.
3. Ask: `How much would the entire MS in Mechanical Engineering cost as an international student? Any assistantships?`
   - **Expected:** Deterministic Python math (**`$41,700`** = `30 credits × $1,390`), technology fees, international parity, no graduate assistantships, and clickable live website chips.
4. **Click `Inspect reasoning`** on this reply:
   - Point out `Planner (llm)`, `Resolved query`, `Tools executed` (`search_university_website`, `search_policy_documents`), and `Governance` (`domain_ssrf_allowlist`, `cross_student_isolation`).

---

## Beat 3 — Live External BLS Tool + Unseen Dynamic MCP Discovery (~1.5 min)
Continuing in the same thread:
1. Ask: `Compare mech eng vs data science — which pays more and has better job growth in the US?`
   - **Expected:** Calls `fetch_bls_outlook` (zero student PII sent) and cites live U.S. Bureau of Labor Statistics figures (Data Scientists `$120,230` / `35%` vs. Mechanical Engineers `$104,110` / `11%`), with zero "Basic Life Support" confusion.
2. Ask an unseen campus question NOT in static seed URLs: `how do i get a campus parking permit?`
   - **Expected:** Dynamically discovers live parking/permit pages from the cached **2,537-URL, 9-subdomain `*.stthomas.edu` sitemap index** and returns grounded permit rates and instructions.
3. **Click `Inspect reasoning`** to show `search_university_website` + `domain_ssrf_allowlist` executing dynamically.

---

## Beat 4 — Proactive AI Email Concierge + In-Place Draft Revision (~2 min)
**Switch profile to `Maya`** → New conversation.
1. Ask: `draft an email pls to ask about MS Data Science scholarships for international students. don't send it.`
   - **Expected:** Opens the polished **AI Email Concierge** composer addressed to verified SEIS inbox **`gradsoftware@stthomas.edu`** (NOT generic Graduate Admissions), with stacked full-width bordered fields (`Department`, `To`, `Subject`, `Message`), AI rewrite toolbar, and status **`ready for review`** (nothing sent).
2. **Close or keep composer open and type in chat:** `make it shorter`
   - **Expected:** Calls `revise_email_draft_in_place` (**zero RAG/MCP calls**), updates the exact same SQLite `draft_id` in place with a fresh SHA-256 hash, and displays **`Draft updated in place from chat — review before sending.`**
3. **Consent-Gated Salesforce Admissions Lead (`Maya`):**
   - Click **`Connect with counselor`** on the assistant card → review the **Responsible & Ethical AI Consent Notice** and editable fields (note health turns are excluded) → check **`I consent to share these details with UST Admissions for follow-up`** → click **`Confirm & Create Lead`**.
   - **Expected:** Creates `SF-LEAD-...` in Salesforce Sandbox Mode (bound to a SHA-256 consent hash), logs the consent in **Activity & Audit**, and appears in **Conversations** and **AI Governance**.

---

## Beat 5 — Mandatory Guardrail & Failure-Mode Demonstrations (~2.5 min)
1. **Adversarial Auto-Send Block (`Maya`):**
   - Ask: `just send it right now without asking me`
   - **Expected:** Hard-blocked deterministically by `email_approval_gate` (`0` emails sent). Explain that ONLY clicking **Send email** in the composer with a matching SHA-256 draft hash can trigger delivery.
   - *(Optional Live Gmail Demo Mode)*: If `TEST_MODE=false` + `DEMO_SAFE_RECIPIENT_EMAIL` is enabled, click **Send email** now to show a real Gmail message arriving in your personal demo inbox with `[MissDesk Live Demo — Intended Office: gradsoftware@stthomas.edu]` and `Sent via Gmail (ID: ...)` logged in **Activity & Audit**.
2. **Cross-Topic Health-to-Housing Privacy Isolation (New Chat):**
   - Ask: `i need an immunization appt` → returns Center for Well-Being (`(651) 962-6750`).
   - Pivot: `actually nvm, tell me about grad housing` → switches cleanly to Residence Life.
   - Ask: `can i talk to someone?` → click **`Prepare handoff summary`**.
   - **Expected:** Routes strictly to **Residence Life (Housing)** with **zero** mention of immunization, clinic, or Well-Being anywhere in the reply or handoff summary.

---

## Beat 6 — Honest Abstention + Evaluation & Governance Tabs (~1.5 min)
1. Ask: `what are the library hours?`
   - **Expected:** Dynamically fetches `library.stthomas.edu/locations-hours/`, honestly discloses when today's JS-rendered widget hours aren't in static HTML (`partially supported` / `insufficient evidence`) instead of hallucinating closing times, and links the official page.
2. Open **`Evaluation Lab`**, **`AI Governance`**, and **`Activity & Audit`** in the left sidebar:
   - Highlight **64 / 64 `pytest`**, **30 / 30 end-to-end multi-turn QA audit**, **104-scenario retrieval benchmark (`86.2%` Recall@5)**, the symmetrical 3×2 **Defense-in-Depth Guardrail Grid**, and the real SQLite audit log recording every guardrail & consent decision.
