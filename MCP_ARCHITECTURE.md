# University Website MCP Architecture — MissDesk

MissDesk implements a genuine, read-only **Model Context Protocol (MCP)** server (`ust_mcp_server.py`) using the official Python `mcp` SDK (`MCPServer`), connected to the FastAPI/LangGraph backend via a real stdio JSON-RPC client (`mcp_client.py`).

## 1. Protocol & Architecture

```mermaid
flowchart LR
    Agent["LangGraph Agent & Knowledge Router (agent.py / customer_service.py)"] --> Client["MCP Client (mcp_client.py · stdio JSON-RPC)"]
    Client <--> Server["Read-Only UST MCP Server (ust_mcp_server.py)"]
    Server --> Guard["Domain Allowlist + Redirect Guard + SSRF IP Check + robots.txt"]
    Guard --> Cache[("SQLite TTL Web Cache (data/mcp_web_cache.sqlite)")]
    Guard --> UST["Official Public *.stthomas.edu & *.saintpaulseminary.org Pages"]
```

## 2. Exposed Read-Only MCP Tools (9)

1. `search_university_website(query, max_results)`
2. `fetch_official_page(url)`
3. `search_course_catalog(query, college)`
4. `get_academic_calendar(term)`
5. `search_campus_events(query, timeframe)`
6. `find_department_contact(topic_or_department)`
7. `verify_official_contact(department, email, url)`
8. `check_policy_updates(policy_topic)`
9. `compare_policy_versions(topic, unit)`

## 3. Security & Governance Controls

- **Strict Domain Allowlist:** Only `*.stthomas.edu` and `*.saintpaulseminary.org`.
- **Authenticated Portal Blocking:** Rejects `my.stthomas.edu`, `login.*`, `sso.*`, `murphyonline`, `canvas.*`, `blackboard.*`.
- **Redirect Re-Validation:** Every HTTP 301/302/307/308 hop is re-checked against the allowlist and SSRF guard.
- **SSRF Protection:** Resolves DNS via `socket.getaddrinfo` and blocks private, loopback, link-local, multicast, and reserved IP ranges.
- **Rate Limiting & Limits:** `0.45s` minimum per-domain interval, `8.0s` timeout, `512 KB` response cap, `robots.txt` check.
- **Indirect Prompt-Injection Neutralization:** All fetched HTML is stripped of scripts/nav/forms and passed through `rag.sanitize_retrieved_passage()`.
- **Honest Failure Reporting:** Never simulates or invents live results; if an official page returns HTTP 404 or fails to connect (e.g., `calendar.stthomas.edu` connection error), MissDesk reports unavailability honestly and provides the verified department link/phone.
