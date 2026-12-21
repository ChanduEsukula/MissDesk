# Cost Analysis — MissDesk (`llm_provider.py`)

**Pricing Timestamp:** `2026-12-20` (configurable in `llm_provider.ESTIMATED_PRICING_PER_1M`).  
**Note:** Figures below are **Standard API list-price estimates** in USD. Actual billed cost on Google AI Studio Free Tier may be `$0.00`. Unknown model pricing is reported explicitly as `None` / `"unknown"`.

## 1. Verified Standard Rates (per 1M Tokens)

| Model | Input ($ / 1M) | Output ($ / 1M) | Batch ($ / 1M) |
| :--- | :---: | :---: | :---: |
| **`gemini-helium`** | `$1.50` | `$7.50` | — |
| **`gemini-4-hydrogen`** | `$0.30` | `$1.80` | — |
| **`gemini-3.8-flash` / `3.6-flash`** | `$0.30` | `$2.50` | — |
| **`gemini-embedding-2`** | `$0.20` | `$0.00` | `$0.10` |
| **`llama3.2:3b` (Local)** | `$0.00` | `$0.00` | `$0.00` |

## 2. Estimated One-Time Indexing & Benchmark Costs (`4,234` Chunks)

- **One-Time `gemini-embedding-2` Corpus Indexing** (`4,234` chunks × `~240` tokens ≈ `1.016M` tokens):
  - Standard API: **`$0.203 USD`** (cached by content hash in `gemini_embedding_cache.sqlite` so unchanged chunks are never re-embedded).
  - Batch API: **`$0.102 USD`**.
- **50-Scenario Evaluation (`gemini-helium`, ~1.6 LLM calls/turn):**
  - Input (`~176K` tokens @ `$1.50/1M`): `$0.264`
  - Output (`~20.8K` tokens @ `$7.50/1M`): `$0.156`
  - Query embeddings (`~2.25K` tokens @ `$0.20/1M`): `$0.0005`
  - **50-Turn Eval Total:** **`~$0.421 USD`** (`~$0.0084` per student conversation).
- **Full 100-Scenario Evaluation (`50` dev + `50` held-out):** **`~$0.841 USD`** (`+$0.203` one-time indexing = **`~$1.044 USD`** total list price).
- **Local Offline Mode (`llama3.2:3b` + `bge-small-en-v1.5`):** **`$0.00 USD`**.
