# Google Gemini Integration — MissDesk (`llm_provider.py`)

## 1. Configured Models & Official Verification
- **Primary Cloud LLM:** `gemini-helium` (verified via authenticated `client.models.list()` + minimal probe in `verify_gemini_availability()`).
- **Alternative Cloud Models:** `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.6-flash` (strictly disabled during controlled benchmarks via `strict_model=...`).
- **Primary Cloud Embedding:** `gemini-embedding-2` (stable April 2026, 8,192 input token limit, flexible 128–3072 output dimensions; default `768`).
- **Local Offline Fallback:** `llama3.2:3b` (`llama-server`) + `BAAI/bge-small-en-v1.5` (`faiss.index`).

## 2. Corrected `gemini-embedding-2` Implementation
- **Asymmetric Retrieval Instructions** (no legacy `task_type` parameter):
  - Queries: `task: search result | query: {query}`
  - Documents: `title: {title} | text: {content}`
- **Independent Vector Guarantees:** Wraps each document in its own `google.genai.types.Content(parts=[types.Part.from_text(...)])` object; validates `returned_count == requested_count`, expected dimension, finiteness (`np.isfinite`), nonzero norms, and unit L2 normalization.
- **Resumable Incremental Indexing:** Content-hash SQLite cache (`data/rag_index/gemini_embedding_cache.sqlite`), exponential backoff with jitter, atomic FAISS index replacement (`faiss_gemini_embedding_2.index.tmp` → `faiss_gemini_embedding_2.index`), and 3-document semantic smoke test (`run_gemini_embedding_smoke_test()`).

## 3. Safe API Key Setup
1. Obtain a key from https://aistudio.google.com/apikey.
2. Copy `.env.example` to `.env` (gitignored) or export in your shell:
   ```bash
   export GEMINI_API_KEY="your-key-here"
   ```
3. Verify model discovery & build the independent Gemini Embedding 2 FAISS index:
   ```bash
   source .venv/bin/activate
   python3 -c "import llm_provider, json; print(json.dumps(llm_provider.verify_gemini_availability(run_probe=True), indent=2))"
   python3 -c "import llm_provider, json; print(json.dumps(llm_provider.run_gemini_embedding_smoke_test(), indent=2))"
   python3 -c "import rag, json; print(json.dumps(rag.rag_index.build_gemini_embedding_index(), indent=2))"
   ```
