# Model & Architecture Comparison Matrix — MissDesk

All reported local metrics come from actual local runs; cloud configurations awaiting `GEMINI_API_KEY` are explicitly marked **Blocked (Awaiting API Key)** and never counted as passes.

| Config | Architecture | Embedding | LLM | Status | Measured Results |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **A** | Original Baseline (`fb03162`) | `bge-small-en-v1.5` | `llama3.2:3b` | **Measured** | 50-case CX Audit: `11/50` Yes (22%), `13/50` Partial, `26/50` No (`data/customer_experience_audit.json`) |
| **B** | Corrected Local + Multi-Column + Agentic CRAG (`feat/gemini-agentic-corrective-rag`) | `bge-small-en-v1.5` | `llama3.2:3b` | **Measured** | `54/54` pytest (100%); `SEIS 631/632/633` 100% column-accurate via `/chat` & browser; `0` scheduling hijacks on S08/S45; live MCP sitemap discovery; LLM-generated emails (`data/customer_experience_audit_corrected_local.json`, `data/mandatory_25_production_results.json`) |
| **C** | Corrected Architecture + Gemini Embedding 2 + Llama | `gemini-embedding-2` | `llama3.2:3b` | **Awaiting `GEMINI_API_KEY`** | Ready via `MISSDESK_LLM_PROVIDER=local_llama MISSDESK_EMBEDDING_PROVIDER=gemini` |
| **D** | Corrected Architecture + BGE + Gemini Helium | `bge-small-en-v1.5` | `gemini-helium` | **Awaiting `GEMINI_API_KEY`** | Ready via `MISSDESK_LLM_PROVIDER=gemini MISSDESK_EMBEDDING_PROVIDER=local_bge` |
| **E** | Corrected Architecture + Gemini Embedding 2 + Gemini Helium | `gemini-embedding-2` | `gemini-helium` | **Awaiting `GEMINI_API_KEY`** | Ready via `MISSDESK_LLM_PROVIDER=gemini MISSDESK_EMBEDDING_PROVIDER=gemini` |
| **F** | Full Adaptive + Corrective RAG + MCP + Gemini Helium | `gemini-embedding-2` | `gemini-helium` | **Awaiting `GEMINI_API_KEY`** | Default `auto` mode once `GEMINI_API_KEY` is configured and Gemini index is built |
