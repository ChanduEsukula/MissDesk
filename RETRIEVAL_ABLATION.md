# Retrieval Ablation Study — MissDesk (SEIS 633)

**Benchmark Script:** `python3 benchmark_rag.py`  
**Dataset:** `data/policy_eval_dataset.json` — **50 independently source-reviewed University of St. Thomas questions** (`dev = 24`, `held_out = 26`; **43 queries** with ground-truth `acceptable_document_ids`, excluding 5 out-of-corpus insufficient-evidence and 2 pure security/privacy queries).  
**Corpus:** 24 official UST documents, 563 pages (including Tesseract-OCR'd 34-page School of Education handbook), **1,404 indexed chunks**.  
**Hardware:** macOS Apple Silicon (16 GB RAM), `BAAI/bge-small-en-v1.5` (384-dim), `FAISS IndexFlatIP`, SQLite `FTS5` (stopword-filtered BM25).  
**Cold-Start Semantic Latency:** `2,664.4 ms` (one-time model weight load) | **Peak RSS:** `661.2 MB`.

---

## 1. Empirical Comparison (43 Evaluable Queries, Randomized Order, Seed 42)

| Retrieval Method | Recall@1 | Recall@3 | Recall@5 | Precision@5 | MRR | nDCG@5 | Held-Out R@5 | Held-Out MRR | Warm P50 | Warm P95 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Keyword Only (SQLite FTS5 BM25)** | 65.1% | 74.4% | 81.4% | 44.6% | 0.701 | 0.727 | 76.2% | 0.635 | **1.8 ms** | **3.1 ms** |
| **Semantic Only (FAISS `bge-small-en-v1.5`)** | 74.4% | 86.0% | 88.4% | **47.9%** | 0.793 | 0.808 | **90.5%** | 0.785 | 8.5 ms | 10.6 ms |
| **Hybrid (FAISS + FTS5 + RRF `k=60`)** | **74.4%** | **88.4%** | **88.4%** | 47.4% | **0.798** | **0.812** | **90.5%** | **0.788** | 9.4 ms | 11.7 ms |

---

## 2. Honest Scientific Findings

1. **Why the 43-Query Benchmark Matters:** On the initial 10-query sample, Hybrid appeared to hit `100% Recall@5 / 1.000 MRR`. Scaling to 43 diverse queries across all 10 academic units gives a far more realistic, academically honest measurement: **88.4% overall Recall@5 (90.5% held-out)** and **0.798 MRR**.
2. **Stopword Hygiene Was Critical:** Before filtering English stopwords in SQLite FTS5, Keyword FTS5 scored `79.1% R@5` and dragged Hybrid RRF down to `86.0% R@5` (below Semantic-Only's `88.4%`). Removing stopwords lifted Keyword FTS5 (`+2.3 pp`) and made **Hybrid RRF the top performer on Recall@3 (`88.4%`), MRR (`0.798`), and nDCG@5 (`0.812`)**.
3. **Why No Reranker Was Added:** Adding a cross-encoder reranker on a 16 GB local Mac would add ~300–500 MB RAM and ~150–400 ms per query without addressing the primary bottleneck (3B LLM synthesis latency at ~5–12 s). Hybrid RRF at `9.4 ms` warm P50 already provides the best accuracy-to-complexity trade-off.
4. **Why Local LLM Without Retrieval Is Insufficient:** Without retrieval, `llama3.2:3b` has zero access to June 2026 University of St. Thomas General Counsel Policy 205/206 revisions, the Policy 205/206 identical-body discrepancy, or unit-specific handbooks — it either hallucinates generic credit limits or cannot provide verifiable official `stthomas.edu` citations.
