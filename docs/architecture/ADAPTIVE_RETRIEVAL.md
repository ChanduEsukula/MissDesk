# Adaptive Retrieval Strategy — MissDesk

Implemented in `agentic_rag.py` (`build_turn_plan` + `run_agentic_rag_turn`).

## Available Knowledge Sources
1. **Structured SQLite `courses` DB (`rag.py`):** 1,031 individually verified course records extracted via block-coordinate multi-column PDF parsing (`lookup_course`, `search_courses`, `get_course_prerequisites`, `get_course_credit_value`).
2. **Local Hierarchical Hybrid RAG (`rag.py`):** 31 official UST documents (1,053 pages, 4,234 child chunks, 3,855 parent chunks) searched via FAISS (`gemini-embedding-2` or local `BAAI/bge-small-en-v1.5`) + SQLite FTS5 BM25 + RRF + Cross-Encoder reranking.
3. **Live University Website MCP (`ust_mcp_server.py`):** Sitemap discovery (`sitemap.xml`), bounded official link-following, and HTML table parsing across `*.stthomas.edu` and `*.saintpaulseminary.org`.
4. **Verified Department Directory (`contact_directory.py`):** 26 official UST offices with verified emails/phones/webpages (zero guessed emails).
5. **Scoped Conversation Memory (`conversation_memory` table):** Tracks background, intended program, prior coursework, and course prefixes per `(student, conversation_id)`.
6. **Authorized Scheduling Tools (`tools.py`):** Read-only availability + HITL proposal tokens.

## Adaptive Routing Principles
- **Exact course prerequisites / credits / comparisons** (`SEIS 633`, `SEIS633`, `seis-633`, `Agentic AI`, `SEIS 631 vs SEIS 633`) → Structured SQLite `courses` DB first (concurrently with catalog RAG when comparing).
- **Time-sensitive campus queries** (tuition, library hours, events, registration dates) → Live UST MCP + verified department directory.
- **Multi-intent requests** (e.g. Engineering GPA + Tuesday advising booking) → Concurrent academic RAG + scheduling availability proposal in the same turn.
- **Greetings / background statements** → Direct warm acknowledgment without unnecessary retrieval.
