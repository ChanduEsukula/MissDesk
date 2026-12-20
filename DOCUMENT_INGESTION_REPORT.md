# Document Ingestion Quality Report — MissDesk

**Generated from:** `ingest_catalogs.py` (`data/ingestion_quality_report.json`)  
**Source Directory:** `/Users/chanduesukula/Downloads/Catalogues` (read-only; original PDFs untouched)  
**Corpus Scope:** University of St. Thomas, Minnesota — Graduate Catalogs, Handbooks & Policies  

## 1. Ingestion Summary

| Metric | Measured Value |
| :--- | :---: |
| Catalogues PDFs Discovered | **9** |
| Exact SHA-256 Duplicates Skipped | **2** |
| New / Updated Editions Ingested | **7** (490 new pages) |
| Total Manifest Documents | **33** (31 usable, 2 previously unavailable) |
| Total Pages Processed | **1,053** |
| Total Course Codes Detected | **1,435** |
| Structured Tables Extracted (Markdown) | **481** table chunks (24 native PDF tables detected) |
| Selective OCR Pages Completed | **30** total (4 new image pages + 26 legacy SoED 2025–26) |
| Extraction Failures | **0** |

## 2. Exact Duplicates Detected & Skipped

1. `coe-graduate-course-catalog.pdf` (`sha256: 354ec821f680148a…`) — exact duplicate of existing `coe-grad-course-catalog`.
2. `coe-graduate-policy-handbook (1).pdf` (`sha256: b62f88f350056bb3…`) — exact duplicate of existing `coe-grad-policy-handbook-current`.

## 3. Superseded Edition Relationships

- `soed-grad-policy-handbook-2026-27` (**2026–2027**, 34 pages, native embedded text at `2,901 chars/page`) **supersedes** `soed-grad-policy-handbook-2025-26` (2025–2026, marked `superseded_status="superseded"` and down-weighted in retrieval while retained for historical catalog-year reference).

## 4. Newly Ingested Catalogs

| Document ID | Academic Unit | Year | Pages | Courses | Chars/Page |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `spssod-grad-catalog-2026-27` | Saint Paul Seminary School of Divinity | 2026–2027 | 36 | 134 | 2,649.9 |
| `cas-grad-handbook-catalog-2026-27` | College of Arts and Sciences | 2026–2027 | 142 | 290 | 2,745.0 |
| `mfcoh-grad-course-catalog-2026-27` | Morrison Family College of Health | 2026–2027 | 45 | 166 | 2,644.9 |
| `ocb-grad-programs-catalog-2026-27` | Opus College of Business | 2026–2027 | 91 | 280 | 3,082.1 |
| `soed-grad-catalog-2026-27` | School of Education | 2026–2027 | 96 | 423 | 3,006.6 |
| `soed-grad-policy-handbook-2026-27` | School of Education | 2026–2027 | 34 | 1 | 2,901.1 |
| `sol-grad-catalog-2026-27` | School of Law | 2026–2027 | 46 | 141 | 2,726.2 |

## 5. Hierarchical Chunking Breakdown (`rag.py`, `v2_hierarchical`)

- **Parent Section Chunks (`parent_chunks`):** **4,010**
- **Child Chunks (`chunks`):** **4,379** (`2,379` prose + `1,519` atomic course-level chunks + `481` Markdown table chunks)
- **Index Build Time:** `62.35s` locally on Apple Silicon (`BAAI/bge-small-en-v1.5` + FAISS `IndexFlatIP` + SQLite FTS5).
- **Missing Metadata Noted:** `publication_date` was not explicitly printed on the cover pages of 3 PDFs (`mfcoh-grad-course-catalog-2026-27`, `ocb-grad-programs-catalog-2026-27`, `soed-grad-catalog-2026-27`); academic year `2026-2027` was verified from document text.
