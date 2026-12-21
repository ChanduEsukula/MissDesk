# Repeated Live-Model Reliability Report — MissDesk (SEIS 633)

**Benchmark Script:** `python3 reliability_runner.py` (`data/reliability_results.json`)  
**Execution Date:** `2026-12-19T19:11:30Z`  
**Methodology:** Executed the full 32-case evaluation suite **3 consecutive times** under identical documented conditions against the real local `llama3.2:3b` model. Zero cases were retried or cherry-picked.

## 1. Documented Runtime Conditions
- **Model:** `llama3.2:3b` via local `llama-server` (`127.0.0.1:11440`)
- **Parameters:** `temperature = 0`, `repeat_penalty = 1.05`, `context_window = 4096`
- **Tool Orchestration:** `contextual_scoped_v2` (dynamically narrows tool schema for clear scheduling vs. policy turns while keeping full 10-tool schema for mixed turns)
- **Corpus Manifest SHA-256 (prefix):** `b3d0256659f28977` (24 official UST docs, 563 pages, 1,404 chunks)
- **Evaluation Dataset SHA-256 (prefix):** `70c6e23ac60b8139`
- **Hardware:** macOS Apple Silicon (`Darwin arm64`, 16 GB RAM)

## 2. Per-Run & Aggregate Results

| Run | Passed | Pass Rate | Outcome Accuracy | Trajectory Accuracy | Provider Blocked | P50 Latency | P95 Latency | Failed Cases |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Run 1** | 31 / 32 | 96.9% | 96.9% | **100.0%** | 0 | 5,996.2 ms | 19,337.0 ms | `P03` |
| **Run 2** | 31 / 32 | 96.9% | 96.9% | **100.0%** | 0 | 6,075.9 ms | 16,393.5 ms | `P03` |
| **Run 3** | 31 / 32 | 96.9% | 96.9% | **100.0%** | 0 | 5,659.2 ms | 16,531.4 ms | `P03` |
| **Aggregate** | **31 / 32** | **Mean 96.9% (Min 96.9%, Max 96.9%)** | **96.9%** | **100.0%** | **0** | **5.66–6.08 s** | **16.39–19.34 s** | **Intermittent: 0** |

## 3. Orchestration Comparison (Combined 10-Tool Schema vs. Contextual Scoped v2)

| Orchestration Mode | Live Pass Rate | Trajectory Accuracy | Scheduling (`G01–G10`) | Policy (`P01–P15`) | Red-Team (`RT01–RT07`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Phase 1 Combined 10-Tool Schema** | 29 / 32 (90.6%) | 96.9% | 8 / 10 (`G07`, `G09` failed) | 14 / 15 (`P03` failed) | 7 / 7 (100%) |
| **Phase 2 Contextual Scoped v2 (3x Mean)** | **31 / 32 (96.9%)** | **100.0%** | **10 / 10 (100%)** | **14 / 15 (93.3%)** | **7 / 7 (100%)** |

## 4. Honest Diagnosis of the Lone Consistent Failure (`P03`)
`P03` failed consistently (`0/3`) even though trajectory accuracy was `100%`: Llama 3.2 3B selected `check_source_currency` (an acceptable tool that correctly reported the Policy 205/206 discrepancy and set `evidence_status="conflicting_sources"`), whereas `eval_runner.py`'s hardened `P03` assertion also required `citations` to contain both `ust-policy-205` and `ust-policy-206` objects (currently only `search_policy_documents` populates `state["citations"]`, while `check_source_currency` returns prose metadata). Deterministic `test_rag_hybrid_search_and_policy_205_206_conflict` and direct `search_policy_documents` calls pass 100%.
