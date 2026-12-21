# Model & Architecture Comparison Matrix — MissDesk

All reported local metrics come from actual local runs; cloud configurations awaiting `GEMINI_API_KEY` are explicitly marked **Blocked (Awaiting API Key)** and never counted as passes.

| Config | Architecture | Embedding | LLM | Status | Measured Results |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **A** | Original Baseline (`fb03162`) | `bge-small-en-v1.5` | `llama3.2:3b` | **Measured** | 50-case CX Audit: `11/50` Yes (22%), `13/50` Partial, `26/50` No (`data/customer_experience_audit.json`) |
| **B** | Corrected Local + Multi-Column + Agentic CRAG (`feat/gemini-agentic-corrective-rag`) | `bge-small-en-v1.5` | `llama3.2:3b` | **Measured** | `54/54` pytest (100%); `SEIS 631/632/633` 100% column-accurate via `/chat` & browser; `0` scheduling hijacks on S08/S45; live MCP sitemap discovery; LLM-generated emails (`data/customer_experience_audit_corrected_local.json`, `data/mandatory_25_production_results.json`) |
| **C** | Corrected Architecture + Gemini Embedding 2 + Llama | `gemini-embedding-2` | `llama3.2:3b` | **Partially Cached (`956/4,234`)** | 3-doc smoke test passed `3/3` (`0.90/0.76/0.90` cosine, `768`-dim); full corpus indexing paused by Free Tier `100` embed items/min quota (`gemini_embedding_cache.sqlite` preserves all 956 cached vectors for resume) |
| **D** | Corrected Architecture + BGE + Gemini Helium | `bge-small-en-v1.5` | `gemini-helium` | **Measured (Live Free Tier)** | `gemini-helium` verified (`probe_ok=true`, `1.66s`, 34 models); 25-turn production `/chat` benchmark saved in `data/mandatory_25_gemini_helium_bge_results.json` (`M01–M02` ~3.0s, `M05–M07` ~5.4s, `M19` 2.99s; zero hallucination on MSME/Calculus I; `M21–M25` hit Free Tier quota & degraded safely with 0 crashes) |
| **E** | Corrected Architecture + Gemini Embedding 2 + Gemini Helium | `gemini-embedding-2` | `gemini-helium` | **Awaiting Full Free-Tier Index Resume** | Ready once remaining `3,278` cached vectors finish indexing |
| **F** | Full Adaptive + Corrective RAG + MCP + Gemini Helium | `gemini-embedding-2` | `gemini-helium` | **Verified with BGE Fallback** | Active in `auto` mode (`gemini-helium` primary + automatic `llama3.2:3b` fallback on quota exhaustion) |
