# MissDesk — Agentic Graduate Admissions Scheduling Assistant

**Course:** SEIS 633 – Agentic AI  
**Repository:** [ChanduEsukula/MissDesk](https://github.com/ChanduEsukula/MissDesk)  
**Stack:** Python 3.11+ · FastAPI · LangGraph (`StateGraph` + `SqliteSaver`) · Pydantic · SQLite · Local Llama 3.2 3B (`llama-server`) · Official Google Calendar v3 & Gmail v1 APIs

MissDesk is a bounded, human-in-the-loop graduate admissions appointment scheduling agent. It upgrades the initial single-step JSON intent router into a genuine **ReAct agent** (`Observe → Decide → Select Tool → Execute Tool → Observe Result → Replan or Finish`, max 5 iterations) with persistent memory, deterministic safety guardrails, real Google Calendar & Gmail API integration (with safe default Test Mode), and a 3-section green web UI.

> **Attribution & AI Disclosure:** The original "business-operator" inspiration comes from [Minnu Benny's `ai-business-operator`](https://github.com/minnubenny/ai-business-operator) (commit `3139628`). No upstream code, checkpoints, or customer data are included. See [AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md) for full details.

---

## Quick Start (macOS / Apple Silicon)

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
bash run.sh
```

Open **http://127.0.0.1:8765** in your browser.

`run.sh` automatically starts the local `llama-server` with your cached Ollama `llama3.2:3b` GGUF model on port `11440` (with Metal GPU acceleration `-ngl 99` and `4096` context) and launches FastAPI on port `8765`.

---

## Three UI Sections

1. **Admissions Assistant** — Multi-turn natural chat, student profile & active memory card, proposal confirmation buttons, upcoming meetings (with `.ics` download, Google Meet link, Reschedule, Cancel, and Retry Email), connection status pills, and sanitized incoming appointment emails.
2. **Agent Intelligence** — Animated LangGraph ReAct execution graph, actual tool calls with inputs & sanitized outputs, observation & next-action summaries, tokens consumed, latency, `$0.00` local cost, memory retrieval, authorization decisions, and termination reason.
3. **Evaluation & Safety** — Real persisted results from the 10 golden cases and 7 red-team/recovery cases with outcome correctness, tool trajectory correctness, latency, and one-click re-run.

---

## Running Tests & Evaluations

```bash
source .venv/bin/activate

# 1. Fast automated unit & integration tests (mocked LLM, 8 tests)
pytest -v

# 2. Legacy classroom acceptance regression test (requires local Llama on :11440)
python3 check.py

# 3. Full live 17-case Golden + Red-Team evaluation suite (requires local Llama on :11440)
python3 eval_runner.py
```

---

## Google Calendar & Gmail Live Setup (Optional)

MissDesk runs in **Test Mode** (`MISSDESK_MODE=test`) by default so no external accounts are touched during development or offline classroom demos. To connect your personal demo Google account with least-privilege OAuth scopes and allowlisted demo recipients, follow [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md).

---

## Project Documentation

- [FINAL_SPEC_SEIS633.md](FINAL_SPEC_SEIS633.md) — Use case, rubric alignment, and technical specification
- [ARCHITECTURE.md](ARCHITECTURE.md) — LangGraph ReAct graph, LLM vs. deterministic boundaries, and deliberate omissions
- [EVALUATION_REPORT.md](EVALUATION_REPORT.md) — Actual test results (mocked vs. live), trajectory/outcome scores, and honest 3B-model edge cases
- [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md) — Beginner-friendly personal demo OAuth setup (no billing required)
- [AI_USE_DISCLOSURE.md](AI_USE_DISCLOSURE.md) — Original inspiration credit and honest AI-assisted development disclosure
- [SEVEN_MINUTE_DEMO.md](SEVEN_MINUTE_DEMO.md) — Minute-by-minute 7-minute classroom presentation script
- [BEGINNER_DEFENSE_GUIDE.md](BEGINNER_DEFENSE_GUIDE.md) — Plain-English guide to every file, core concepts, and 20 likely professor Q&As
