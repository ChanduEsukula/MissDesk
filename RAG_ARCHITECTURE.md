# RAG Architecture — MissDesk (University of St. Thomas Graduate Admissions)

## 1. Why RAG Is Justified Here (and Where SQL Is Used Instead)

In SEIS 633, adding RAG simply because "agents usually have RAG" is an anti-pattern. MissDesk draws a sharp architectural boundary:

| Data Domain | Storage & Retrieval | Architectural Justification |
| :--- | :--- | :--- |
| **Official University Policies & Handbooks** | **Local Hybrid RAG** (FAISS + SQLite FTS5 + RRF) | Unstructured prose spanning 24 official documents and 563 pages across 10 academic units; revised each academic year; unsuitable for model memory alone or brittle SQL `LIKE` queries. |
| **Calendar Availability, Bookings, Tokens, Sessions, Audit Logs** | **Relational SQLite** (`db.py`) | Requires exact ACID transactions, atomic double-booking prevention (`UNIQUE(slot) WHERE status='confirmed'`), token expiration, and strict per-student ownership checks. |

---

## 2. End-to-End Local RAG Pipeline (`ingest_policies.py` + `rag.py`)

```mermaid
flowchart LR
    Src["26 Approved UST Sources (stthomas.edu / saintpaulseminary.org)"] --> Ingest["ingest_policies.py (PyMuPDF + BS4 + SHA-256 + Policy 205/206 Diff)"]
    Ingest --> Manifest["source_manifest.json + SOURCE_INVENTORY.md"]
    Ingest --> Chunk["Page-Aware Section Chunking (~380 words, ~65-word overlap)"]
    Chunk --> FTS["SQLite FTS5 (BM25 Keyword Index)"]
    Chunk --> Emb["BAAI/bge-small-en-v1.5 (Local Embeddings)"]
    Emb --> FAISS["FAISS IndexFlatIP (Cosine Similarity)"]
    Q["Student Policy Question"] --> RRF["Hybrid Fusion (RRF k=60 + Policy-Number Boost + Unit Filter)"]
    FTS --> RRF
    FAISS --> RRF
    RRF --> San["Untrusted-Document Prompt-Injection Sanitizer"]
    San --> LLM["Local Llama 3.2 3B Grounded Synthesis (Top 4 Passages)"]
    LLM --> Ver["Deterministic Citation & Numeric-Claim Verifier"]
    Ver --> Out["GroundedPolicyAnswer (Evidence Status + Clickable Citations + Limitations)"]
```

---

## 3. Component Details

- **Document Extraction:** `pymupdf` extracts page-by-page text from official PDFs while stripping running headers/footers (`Page X of Y`). `BeautifulSoup4` extracts clean `<main>`/`<article>` text from official HTML pages. Sparse/low-text PDFs (such as `soed-grad-policy-handbook-2025-26`, 34 pages / 2,567 chars) and 404/auth-gated URLs (`soe-graduate-policy-handbook.pdf`, `one.stthomas.edu`) are flagged explicitly rather than silently dropped.
- **Chunking:** Semantic heading detection (`I.`, `Section`, numbered headings, title-case headers) keeps policy conditions and exceptions together in ~380-word (~500-token) chunks with ~65-word overlap, preserving exact `page_start` and `page_end`. Across 24 downloaded documents (563 pages), this yields **1,347 chunks**.
- **Local Embeddings & Persistent Indexing:** `BAAI/bge-small-en-v1.5` (384-dim, ~133 MB) runs fully locally on Apple Silicon with L2-normalized vectors in `faiss.IndexFlatIP`. Document SHA-256 checksums are stored in `chunks.sqlite` (`indexed_docs`) for incremental reindexing without unnecessary regeneration.
- **Graceful Degradation:** If `faiss.index` is missing or corrupted, `PolicyRAGIndex` automatically switches to `degraded_mode=True` and falls back to SQLite FTS5 keyword search (verified in `test_rag_vector_index_corrupted_graceful_fts5_fallback` and `P15`).
- **Deterministic Citation & Claim Verification:** `verify_and_ground_policy_answer()` constructs `PolicyCitation` objects strictly from retrieved chunks verified against `source_manifest.json`, rejecting any fabricated document ID, URL, or page number. It also checks numeric claims in the draft answer against retrieved text and flags unsupported numbers conservatively.
- **Policy 205 vs. Policy 206 Discrepancy Handling:** `ingest_policies.py` deterministically compares the normalized body text of live Policy 205 and Policy 206 PDFs using `difflib`. Because both live PDFs currently share identical substantive body text and omit a numeric university-wide non-degree credit ceiling (while Policy 212 references Section V of the Non-Degree policy: 1/3 degree limit, 1/2 certificate limit), MissDesk assigns `evidence_status="conflicting_sources"` and `requires_human_review=True` instead of guessing.
