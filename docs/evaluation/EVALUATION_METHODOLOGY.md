# Evaluation Methodology — MissDesk (SEIS 633)

## 1. Strict Separation of Test Categories
MissDesk strictly separates seven distinct evaluation layers so deterministic helper tests are never mislabeled as live LLM evaluations:

| Layer | File / Command | Executes Real Local LLM? | Purpose |
| :--- | :--- | :---: | :--- |
| **1. Grounding Unit Tests** | `tests/test_grounding.py` (`14` tests) | No (deterministic) | Numeric/unit/modality/fraction/contradiction claim verification. |
| **2. Isolation & Constraint Tests** | `tests/test_isolation_and_constraints.py` (`2` tests) | No (deterministic) | `A1`/`A2` same-student isolation, restart ownership, constraint precedence. |
| **3. Core Integration & Recovery Tests** | `tests/test_missdesk.py` (`14` tests) | No (mocked LLM) | Tool boundaries, conflict replanning, PDF PyMuPDF check, FAISS fallback, email retry. |
| **4. Retrieval Benchmark (50-Case Dataset)** | `benchmark_rag.py` (`43` evaluable queries) | No (real FAISS + FTS5) | Keyword vs. Semantic vs. Hybrid RRF Recall@1/3/5, Precision@5, MRR, nDCG@5, latency. |
| **5. Live-Model E2E & Reliability Suite** | `eval_runner.py` & `reliability_runner.py` (`32` cases × `3` runs) | **Yes (`llama3.2:3b`)** | End-to-end scheduling, grounded policy Q&A, mixed escalation, PDF & safety. |
| **6. Live Browser E2E Verification** | Headless Chromium (`1280×800`, `390×844`) | **Yes (`llama3.2:3b`)** | UI rendering, citations, PDF download, console/network errors, mobile layout. |
| **7. External Provider Integration** | `google_client.py` (Live Google OAuth) | N/A | **Unverified** until personal demo OAuth credentials are configured; Test Mode verified. |

---

## 2. Hardened Passing Criteria (No Weak Assertions)
Every policy evaluation checks **factual/document grounding + prohibited claims + evidence status + tool trajectory** — never passing merely because an HTTPS link exists, the reply is nonempty, or a tool was invoked. `provider_blocked` and `unverified` cases are tracked in separate buckets and never counted as passes.

## 3. Mathematical Metric Definitions
- **Recall@K (Hit Rate@K):** $\frac{1}{N}\sum_{i=1}^{N} \mathbb{I}(\text{top-}K_i \cap D_i^* \neq \emptyset)$ across $N = 43$ queries with non-empty ground-truth `acceptable_document_ids` ($D_i^*$).
- **Precision@5:** $\frac{1}{N}\sum_{i=1}^{N} \frac{|\{r \in \text{top-}5_i : \text{doc}(r) \in D_i^*\}|}{\min(5, |\text{top-}5_i|)}$.
- **MRR:** $\frac{1}{N}\sum_{i=1}^{N} \frac{1}{\text{rank}_i}$ (0 if no relevant document in top 5).
- **nDCG@5:** $\frac{1}{N}\sum_{i=1}^{N} \frac{\text{DCG@5}_i}{\text{IDCG@5}_i}$ with binary relevance $\text{rel}_j \in \{0, 1\}$.
- **Development vs. Held-Out Split:** `data/policy_eval_dataset.json` splits 50 source-reviewed questions into `dev` (24) and `held_out` (26) to prevent tuning to the test set.
