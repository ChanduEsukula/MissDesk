# Embedding Benchmark — Local BGE vs. Gemini Embedding 2

## 1. Local Baseline (`BAAI/bge-small-en-v1.5`, 384-dim, Verified Locally)
Measured on `eval_university_100.py` across 65 retrieval-evaluable scenarios over 31 UST documents (4,234 child chunks, `v3.1_multicolumn_courses`):
- **Keyword Only (SQLite FTS5 BM25):** `R@1=64.6%`, `R@3=75.4%`, `R@5=78.5%`, `MRR=0.702`, `P50=4.6 ms`
- **Semantic Only (BGE-small FAISS):** `R@1=72.3%`, `R@3=81.5%`, `R@5=83.1%`, `MRR=0.765`, `P50=10.1 ms`
- **Hybrid (BGE FAISS + FTS5 + RRF):** `R@1=70.8%`, `R@3=84.6%`, `R@5=86.2%` (`84.4%` held-out), `MRR=0.772`, `P50=12.4 ms`
- **Hybrid + Cross-Encoder Rerank:** `R@1=72.3%`, `R@3=83.1%`, `R@5=83.1%`, `MRR=0.772`, `P50=54.3 ms`

## 2. Independent Versioned `gemini-embedding-2` Index (Ready for Live Key)
- **Index Path:** `data/rag_index/faiss_gemini_embedding_2.index` (completely separate from `data/rag_index/faiss.index`, never mixed).
- **Cache Path:** `data/rag_index/gemini_embedding_cache.sqlite` (content-hash resumable caching).
- **Current Status:** Implementation, asymmetric formatting, vector validation, and 3-document smoke test verified in `tests/test_agentic_rag.py`; live cloud indexing awaits `GEMINI_API_KEY`.
- **Multimodal PDF Embedding Note:** Multimodal PDF page embedding for complex tables/layouts is scoped as a separate experimental track; standard text chunks use `title: ... | text: ...` to avoid uploading full PDFs per query.
