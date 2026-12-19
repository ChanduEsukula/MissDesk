"""3x Repeated Live-Model Reliability Runner for MissDesk (SEIS 633 Phase 2 Audit).

Executes the full 32-case evaluation suite 3 consecutive times under identical documented
conditions against the real local Llama 3.2 3B model, recording per-run and aggregate
consistency without cherry-picking or retrying failed cases.
"""
import hashlib
import json
import platform
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import config
import eval_runner

OUT_PATH = Path(__file__).resolve().parent / "data" / "reliability_results.json"
MANIFEST_PATH = Path(__file__).resolve().parent / "source_manifest.json"
DATASET_PATH = Path(__file__).resolve().parent / "data" / "policy_eval_dataset.json"


def _file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.exists() else "missing"


def run_repeated_reliability(runs: int = 3) -> Dict[str, Any]:
    run_records: List[Dict[str, Any]] = []
    case_pass_counts: Dict[str, int] = {}
    case_names: Dict[str, str] = {}

    for i in range(1, runs + 1):
        print(f"=== RELIABILITY RUN {i}/{runs} ===", flush=True)
        res = eval_runner.run_all_suites(persist=(i == runs))
        s = res["summary"]
        run_records.append(
            {
                "run_index": i,
                "passed": s["passed"],
                "total": s["total"],
                "pass_rate_pct": round((s["passed"] / s["total"]) * 100, 1),
                "outcome_accuracy_pct": s["outcome_accuracy_pct"],
                "trajectory_accuracy_pct": s["trajectory_accuracy_pct"],
                "provider_blocked": s["provider_blocked"],
                "p50_latency_ms": s["p50_latency_ms"],
                "p95_latency_ms": s["p95_latency_ms"],
                "failed_case_ids": [c["id"] for c in res["cases"] if c["status"] != "passed"],
            }
        )
        for c in res["cases"]:
            cid = c["id"]
            case_names[cid] = c["name"]
            case_pass_counts[cid] = case_pass_counts.get(cid, 0) + (1 if c["status"] == "passed" else 0)
        print(
            f"  Run {i}: {s['passed']}/{s['total']} ({round((s['passed']/s['total'])*100,1)}%), "
            f"failed={run_records[-1]['failed_case_ids']}",
            flush=True,
        )

    rates = [r["pass_rate_pct"] for r in run_records]
    intermittent = [cid for cid, cnt in case_pass_counts.items() if 0 < cnt < runs]
    always_failed = [cid for cid, cnt in case_pass_counts.items() if cnt == 0]
    always_passed = [cid for cid, cnt in case_pass_counts.items() if cnt == runs]

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runs_executed": runs,
        "environment": {
            "model": config.LLM_MODEL,
            "temperature": 0,
            "context_window": 4096,
            "tool_orchestration": "contextual_scoped_v2",
            "corpus_manifest_sha16": _file_sha(MANIFEST_PATH),
            "dataset_sha16": _file_sha(DATASET_PATH),
            "hardware": f"{platform.system()} {platform.machine()} (16 GB RAM)",
        },
        "aggregate": {
            "mean_pass_rate_pct": round(statistics.mean(rates), 1),
            "min_pass_rate_pct": min(rates),
            "max_pass_rate_pct": max(rates),
            "always_passed_count": len(always_passed),
            "intermittent_case_ids": sorted(intermittent),
            "always_failed_case_ids": sorted(always_failed),
        },
        "runs": run_records,
        "per_case_consistency": {
            cid: {"name": case_names[cid], "passed_runs": cnt, "total_runs": runs}
            for cid, cnt in sorted(case_pass_counts.items())
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_repeated_reliability(3)
    print("\nAGGREGATE RELIABILITY:", json.dumps(rep["aggregate"], indent=2))
