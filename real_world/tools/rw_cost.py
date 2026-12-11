"""Cost-sensitive evaluation, reported separately from accuracy and macro-F1.

Costs come from ``validation/cost_matrix.yaml``. Decisions come from the frozen
abstention policy (``rw_abstain``), so the cost report cannot quietly use a different
gate than the selective-risk report.

Reported:
* total cost and cost per incident, per task and combined;
* confident-error count and rate;
* unnecessary-review rate (reviews spent on incidents the model classified correctly);
* missed critical errors, using the config's cross-category confusions.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_cost.py \
        --predictions real_world/predictions/multilingual.locked_test.calibrated.jsonl \
        --policy real_world/calibration/multilingual.abstention.json \
        --costs validation/cost_matrix.yaml \
        --report real_world/reports/multilingual.locked_test.cost.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import load_yaml, read_jsonl, safe_div, sha256_file, write_json  # noqa: E402
from rw_abstain import decide  # noqa: E402
from rw_stats import accuracy, macro_f1, per_class_prf  # noqa: E402

TASKS = ("domain", "failure")


def _is_critical(row: Mapping[str, Any], confusions: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    for entry in confusions:
        if (row["expected"]["failure"] in entry["expected_any"]
                and row["pred"]["failure"] in entry["predicted_any"]):
            return {"critical": True, "name": entry["name"]}
    return {"critical": False, "name": None}


def _decide_all(rows: Sequence[Mapping[str, Any]], policy: Mapping[str, Any]) -> List[Dict[str, Any]]:
    return [decide(r, policy) for r in rows]


def _task_cost(rows: Sequence[Mapping[str, Any]], decisions: Sequence[Mapping[str, Any]],
               task: str, config: Mapping[str, Any]) -> Dict[str, Any]:
    costs = config["costs"]
    confident_threshold = float(config.get("confident_threshold", 0.9))
    confusions = config.get("critical_confusions", [])
    total = 0.0
    confident_errors = 0
    ordinary_errors = 0
    correct_accepted = 0
    review_correct = 0
    review_total = 0
    missed_critical = []
    for row, decision in zip(rows, decisions):
        outcome = decision["task_outcomes"][task]["outcome"]
        correct = row["expected"][task] == row["pred"][task]
        confidence = float(decision["signals"]["confidence"][task])
        if outcome == "accepted":
            if correct:
                total += float(costs["correct_classification"])
                correct_accepted += 1
            elif confidence >= confident_threshold:
                total += float(costs["confident_wrong_diagnosis"])
                confident_errors += 1
            else:
                total += float(costs["ordinary_wrong_diagnosis"])
                ordinary_errors += 1
            if not correct:
                crit = _is_critical(row, confusions)
                if crit["critical"]:
                    missed_critical.append({
                        "incident_id": row.get("incident_id"),
                        "confusion": crit["name"],
                        "expected": row["expected"]["failure"],
                        "predicted": row["pred"]["failure"],
                        "confidence": confidence,
                    })
        else:
            total += float(costs.get(outcome, costs["needs_review"]))
            review_total += 1
            if correct:
                review_correct += 1
    n = len(rows)
    return {
        "task": task,
        "n": n,
        "total_cost": total,
        "cost_per_incident": safe_div(total, n),
        "accuracy": accuracy(rows, task),
        "macro_f1": macro_f1(rows, task),
        "per_class": per_class_prf(rows, task)[0],
        "accepted_correct": correct_accepted,
        "ordinary_errors": ordinary_errors,
        "confident_errors": confident_errors,
        "confident_error_rate": safe_div(confident_errors, n),
        "review_total": review_total,
        "review_on_correct": review_correct,
        "unnecessary_review_rate": safe_div(review_correct, review_total),
        "missed_critical_errors": missed_critical,
        "missed_critical_error_count": len(missed_critical),
    }


def evaluate(rows: Sequence[Mapping[str, Any]], policy: Mapping[str, Any],
             config: Mapping[str, Any]) -> Dict[str, Any]:
    decisions = _decide_all(rows, policy)
    tasks = {task: _task_cost(rows, decisions, task, config) for task in TASKS}
    combined_total = sum(tasks[t]["total_cost"] for t in TASKS)
    return {
        "cost_matrix_version": config.get("cost_matrix_version"),
        "protocol_version": config.get("protocol_version"),
        "confident_threshold": config.get("confident_threshold"),
        "n": len(rows),
        "tasks": tasks,
        "combined_total_cost": combined_total,
        "combined_cost_per_incident": safe_div(combined_total, 2 * len(rows)),
        "note": ("Accuracy and macro-F1 are shown only as context. The gate is the cost, "
                 "the confident-error count and the missed-critical-error list."),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--policy", required=True)
    ap.add_argument("--costs", default="validation/cost_matrix.yaml")
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    rows = read_jsonl(args.predictions)
    with open(args.policy, encoding="utf-8") as f:
        policy = json.load(f)
    config = load_yaml(args.costs)
    report = evaluate(rows, policy, config)
    report["inputs"] = {
        "predictions": str(args.predictions),
        "predictions_sha256": sha256_file(args.predictions),
        "policy": str(args.policy),
        "policy_sha256": sha256_file(args.policy),
        "costs": str(args.costs),
        "costs_sha256": sha256_file(args.costs),
    }
    if args.report:
        write_json(args.report, report)
    for task in TASKS:
        m = report["tasks"][task]
        print("%-8s cost/incident=%.2f confident_errors=%d missed_critical=%d unnecessary_review=%.2f"
              % (task, m["cost_per_incident"], m["confident_errors"],
                 m["missed_critical_error_count"], m["unnecessary_review_rate"]))
    print("wrote", args.report or "(no report path)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
