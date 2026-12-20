# Retrieval Comparison Report — MissDesk (Baseline vs. University-Wide Hierarchical RAG)

All metrics below come from **actual local executions** on Apple Silicon macOS using `benchmark_rag.py` and `eval_university_100.py` (`data/university_eval_100_results.json`).

## 1. Corpus & Architecture Evolution

| Dimension | Previous Baseline (`feat/missdesk-premium-experience`) | Upgraded University-Wide RAG (`feat/university-intelligence-rag-mcp`) |
| :--- | :---: | :---: |
| Indexed Documents | 24 documents (563 pages) | **31 documents (1,053 pages)** (+7 new catalogs, 2 exact duplicates skipped) |
| Chunking Strategy | Fixed-size ~380-word flat chunks | **Hierarchical Parent-Child + Atomic Course + Markdown Table chunks** |
| Indexed Chunks | 1,404 flat chunks | **4,379 child chunks** (`2,379` prose, `1,519` courses, `481` tables) + **4,010 parent chunks** |
| Reranking | None (RRF only) | **Cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`)** + query rewriting + exact course-code boost |
| Evaluation Suite | 50 policy queries (43 retrieval-evaluable) | **104 university-wide scenarios** (65 retrieval-evaluable + 26 routing + 6 safety + 7 abstention) |

## 2. Head-to-Head Retrieval Ablation (65 Evaluable Cases Across 4,379 Chunks)

| Method | Recall@1 | Recall@3 | Recall@5 | Held-Out R@5 | MRR | Warm P50 | Warm P95 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Keyword Only (SQLite FTS5 BM25) | 64.6% | 75.4% | 78.5% | 78.1% | 0.702 | 4.6 ms | 7.9 ms |
| Semantic Only (FAISS `bge-small-en-v1.5`) | 72.3% | 81.5% | 83.1% | 81.3% | 0.765 | 10.1 ms | 14.7 ms |
| **Hybrid (FAISS + FTS5 + RRF k=60)** | 70.8% | **84.6%** | **86.2%** | **84.4%** | **0.772** | **12.4 ms** | **15.3 ms** |
| **Hybrid RRF + Cross-Encoder Rerank** | **72.3%** | 83.1% | 83.1% | 81.3% | **0.772** | 54.3 ms | 118.4 ms |

## 3. Key Findings

- **Top-1 Precision Gain:** Cross-encoder reranking improved **Recall@1 from 70.8% to 72.3%** over Hybrid RRF across a 3.1× larger corpus (4,379 vs. 1,404 chunks).
- **Recall@5 & Latency Trade-off:** Pure Hybrid RRF retained the highest Recall@5 (`86.2%`, `84.4%` held-out) at `12.4 ms` P50, while Cross-Encoder Reranking added `+42 ms` P50 for stronger top-1 ranking.
- **Course-Code Precision:** Atomic course-level chunking + exact course-code SQLite boosting eliminated split course descriptions across page boundaries for 1,435 detected UST courses.
