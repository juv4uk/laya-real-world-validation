"""Paired, family-level comparison of two profiles on the same locked test.

Both prediction files must contain the same incidents. Every bootstrap resamples whole
`family_id` clusters and keeps the two profiles paired inside each cluster, so the CI is
for fine-minus-base on the same incidents, not for two independent samples.

Reports, per task:
* accuracy, macro-F1, calibrated ECE, and the paired delta with a 95% CI;
* the English subset delta (protocol gate: degradation <= 3pp);
* cost per incident and confident-error counts when abstention policies are supplied.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_compare.py \
        --base real_world/predictions/multilingual.locked_test.calibrated.jsonl \
        --fine real_world/predictions/laya-uk-tech-v1.locked_test.calibrated.jsonl \
        --base-policy real_world/calibration/multilingual.abstention.json \
        --fine-policy real_world/calibration/laya-uk-tech-v1.abstention.json \
        --costs validation/cost_matrix.yaml \
        --report real_world/reports/compare.locked_test.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import load_yaml, read_jsonl, safe_div, sha256_file, write_json  # noqa: E402
from rw_stats import (  # noqa: E402
    accuracy,
    ece,
    macro_f1,
    paired_family_bootstrap,
)
import rw_cost  # noqa: E402

TASKS = ("domain", "failure")


def _subset(rows: Sequence[Mapping[str, Any]], language: Optional[str]) -> List[Mapping[str, Any]]:
    if language is None:
        return list(rows)
    return [r for r in rows if str(r.get("language")) == language]


def _compare_metric(base: Sequence[Mapping[str, Any]], fine: Sequence[Mapping[str, Any]],
                    metric: Callable[[Sequence[Mapping[str, Any]]], float],
                    n_boot: int, seed: int) -> Dict[str, Any]:
    result = paired_family_bootstrap(base, fine, metric, n_boot=n_boot, seed=seed)
    result["base_point"] = metric(base)
    result["fine_point"] = metric(fine)
    return result


def compare_predictions(base: Sequence[Mapping[str, Any]], fine: Sequence[Mapping[str, Any]],
                        n_boot: int = 5000, seed: int = 20261211,
                        base_policy: Optional[Mapping[str, Any]] = None,
                        fine_policy: Optional[Mapping[str, Any]] = None,
                        cost_config: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    report: Dict[str, Any] = {"n": len(base), "n_boot": n_boot, "seed": seed, "tasks": {}}
    for task in TASKS:
        task_report = {
            "all": {
                "accuracy": _compare_metric(base, fine, lambda r, t=task: accuracy(r, t), n_boot, seed),
                "macro_f1": _compare_metric(base, fine, lambda r, t=task: macro_f1(r, t), n_boot, seed),
                "ece": _compare_metric(base, fine, lambda r, t=task: ece(r, t), n_boot, seed),
            },
            "english": {},
        }
        en_base = _subset(base, "en")
        en_fine = _subset(fine, "en")
        if en_base and len(en_base) == len(en_fine):
            task_report["english"] = {
                "n": len(en_base),
                "accuracy": _compare_metric(
                    en_base, en_fine, lambda r, t=task: accuracy(r, t), n_boot, seed),
                "macro_f1": _compare_metric(
                    en_base, en_fine, lambda r, t=task: macro_f1(r, t), n_boot, seed),
            }
        else:
            task_report["english"] = {
                "n": len(en_base),
                "status": "no_english_rows_or_unpaired",
            }
        report["tasks"][task] = task_report

    if base_policy and fine_policy and cost_config:
        base_cost = rw_cost.evaluate(base, base_policy, cost_config)
        fine_cost = rw_cost.evaluate(fine, fine_policy, cost_config)
        report["cost"] = {
            "base": {
                "total": base_cost["combined_total_cost"],
                "per_incident": base_cost["combined_cost_per_incident"],
                "tasks": {t: base_cost["tasks"][t] for t in TASKS},
            },
            "fine": {
                "total": fine_cost["combined_total_cost"],
                "per_incident": fine_cost["combined_cost_per_incident"],
                "tasks": {t: fine_cost["tasks"][t] for t in TASKS},
            },
            "delta_per_incident": (fine_cost["combined_cost_per_incident"]
                                   - base_cost["combined_cost_per_incident"]),
            "base_policy": str(base_policy.get("source_predictions", "")),
            "fine_policy": str(fine_policy.get("source_predictions", "")),
        }
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    ap.add_argument("--fine", required=True)
    ap.add_argument("--base-policy", default=None)
    ap.add_argument("--fine-policy", default=None)
    ap.add_argument("--costs", default="validation/cost_matrix.yaml")
    ap.add_argument("--report", default=None)
    ap.add_argument("--n-boot", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=20261211)
    args = ap.parse_args()

    base = read_jsonl(args.base)
    fine = read_jsonl(args.fine)
    base_policy = fine_policy = None
    if args.base_policy:
        with open(args.base_policy, encoding="utf-8") as f:
            base_policy = json.load(f)
    if args.fine_policy:
        with open(args.fine_policy, encoding="utf-8") as f:
            fine_policy = json.load(f)
    cost_config = load_yaml(args.costs) if (base_policy and fine_policy) else None
    report = compare_predictions(base, fine, args.n_boot, args.seed,
                                 base_policy, fine_policy, cost_config)
    report["inputs"] = {
        "base": str(args.base), "base_sha256": sha256_file(args.base),
        "fine": str(args.fine), "fine_sha256": sha256_file(args.fine),
    }
    if args.report:
        write_json(args.report, report)
    for task in TASKS:
        t = report["tasks"][task]["all"]
        print("%-8s accuracy %+.3f [%+.3f,%+.3f]  macro-F1 %+.3f [%+.3f,%+.3f]  ECE %+.3f"
              % (task,
                 t["accuracy"]["delta"], t["accuracy"]["ci_low"], t["accuracy"]["ci_high"],
                 t["macro_f1"]["delta"], t["macro_f1"]["ci_low"], t["macro_f1"]["ci_high"],
                 t["ece"]["delta"]))
        en = report["tasks"][task]["english"]
        if "accuracy" in en:
            print("         english n=%d accuracy %+.3f [%+.3f,%+.3f]"
                  % (en["n"], en["accuracy"]["delta"], en["accuracy"]["ci_low"],
                     en["accuracy"]["ci_high"]))
    if "cost" in report:
        print("cost/incident base=%.2f fine=%.2f delta=%+.2f"
              % (report["cost"]["base"]["per_incident"],
                 report["cost"]["fine"]["per_incident"],
                 report["cost"]["delta_per_incident"]))
    print("wrote", args.report or "(no report path)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
