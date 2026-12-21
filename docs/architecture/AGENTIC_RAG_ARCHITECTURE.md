# Agentic RAG Architecture — MissDesk (`feat/gemini-agentic-corrective-rag`)

MissDesk uses a **single-orchestrator Agentic RAG architecture** built on LangGraph (`StateGraph` + `SqliteSaver`), combining deterministic safety/authorization guardrails with adaptive multi-source retrieval, bounded corrective retrieval, structured SQLite course lookup, and live read-only University Website MCP retrieval.

## 1. End-to-End Orchestration Flow

```mermaid
flowchart TD
    S["START (/chat)"] --> G["Observe & Guard (safety.py: Injection + Cross-Student Auth)"]
    G -->|Blocked| FIN["Persist Audit & Finalize"]
    G -->|Allowed| MEM["Load Scoped ConversationMemory (student, conversation_id)"]
    MEM --> PLAN["Structured TurnPlan (Intent + Multi-Intent + Requested Facts)"]
    PLAN --> ADAPT["Adaptive Concurrent Retrieval (ThreadPoolExecutor)"]
    ADAPT --> DB["SQLite courses DB (1,031 courses)"]
    ADAPT --> RAG["Hybrid RAG (Gemini Emb 2 / BGE FAISS + FTS5 + Rerank + Parent)"]
    ADAPT --> MCP["Read-Only UST MCP Server (Sitemap + Link-Following + Tables)"]
    ADAPT --> DIR["Verified Contact Directory (26 UST Offices)"]
    DB & RAG & MCP & DIR --> EVAL["EvidenceEvaluation (requested vs verified vs missing facts)"]
    EVAL -->|Insufficient & Rounds < 3| CORR["Bounded Corrective Retrieval (Course DB / Query Rewrite / Live MCP Fallback)"]
    CORR --> EVAL
    EVAL -->|Sufficient or Budget Reached| GEN["Grounded Synthesis (Gemini Helium / Local Llama 3.2 3B)"]
    GEN --> SCHED["Optional Multi-Intent Scheduling Proposal (HITL Offers)"]
    SCHED --> FIN --> E["END"]
```

## 2. Academic Distinction of Components
- **Adaptive Retrieval (`ADAPTIVE_RETRIEVAL.md`):** Selects the right combination of knowledge sources per turn (structured SQLite `courses`, hybrid FAISS+FTS5, live MCP, verified department directory, scheduling tools).
- **Corrective Retrieval (`CORRECTIVE_RETRIEVAL.md`):** Evaluates whether retrieved evidence actually answers every requested fact; triggers bounded query rewriting, structured lookup, or live MCP fallback when facts are missing.
- **Agentic Orchestration (`agent.py` + `agentic_rag.py`):** Coordinates multi-intent decomposition, concurrent read-only retrieval, scoped conversational memory, and human-in-the-loop proposals without unnecessary multi-agent overhead.
- **MCP Tool Integration (`ust_mcp_server.py` + `mcp_client.py`):** Exposes 9 read-only official university tools over genuine stdio JSON-RPC with strict domain/SSRF/robots.txt governance.

## 3. Implementation Status
- **Implemented & Verified Offline/Local:** Layout-aware multi-column PDF extraction (`v3.1_multicolumn_courses`), 1,031 structured `courses` records connected to `/chat`, Adaptive + Corrective RAG loop, `ConversationMemory`, sitemap/link-following MCP server, `gemini-helium` + `gemini-embedding-2` SDK layer, 54 `pytest` tests, 25 mandatory `/chat` regression turns, and Playwright Chrome verification.
- **Awaiting `GEMINI_API_KEY` Only:** Live `gemini-helium` inference and building `faiss_gemini_embedding_2.index` for configurations C/D/E/F in `MODEL_COMPARISON.md`.
