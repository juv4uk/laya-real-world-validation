"""Abstention: fit decision thresholds on calibration only, apply to locked test.

The decision gate deliberately uses more than a confidence number:

* calibrated per-task confidence (primary);
* predictive entropy (an ambiguity trigger, never the sole signal);
* evidence sufficiency (from the intake, not from the gold label);
* cross-task contradiction (a failure label that cannot belong to the predicted domain);
* multi-cause suspicion (top-2 mass, or an explicit intake signal);
* symptom-vs-root-cause ambiguity (an explicit intake signal, because neither choice
  head predicts it).

Outcomes: ``accepted``, ``needs_review``, ``insufficient_information``,
``multiple_causes``, ``conflicting_predictions``.

The threshold is fitted on ``calibration.jsonl`` for a *pre-registered* ``target_error``
and minimum coverage, then frozen. Applying it to the locked test only measures the
consequences; it never changes the threshold.

Usage:
    # Fit once, on the calibration split
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_abstain.py fit \
        --predictions real_world/predictions/multilingual.calibration.calibrated.jsonl \
        --target-error 0.10 --min-coverage 0.40 \
        --out real_world/calibration/multilingual.abstention.json

    # Apply the frozen policy to the locked test
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_abstain.py apply \
        --predictions real_world/predictions/multilingual.locked_test.calibrated.jsonl \
        --policy real_world/calibration/multilingual.abstention.json \
        --report real_world/reports/multilingual.locked_test.abstention.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import (  # noqa: E402
    FAILURE_DOMAIN_COMPAT,
    PROTOCOL_VERSION,
    normalized_entropy,
    read_jsonl,
    safe_div,
    sha256_file,
    top_confidence,
    utcnow,
    write_json,
)
from rw_stats import selective_metrics  # noqa: E402

TASKS = ("domain", "failure")
OUTCOMES = ("accepted", "needs_review", "insufficient_information", "multiple_causes",
            "conflicting_predictions")
DEFAULT_ENTROPY_CUTOFF = 0.85
DEFAULT_SECOND_MASS_CUTOFF = 0.30


def task_probs(row: Mapping[str, Any], task: str) -> Dict[str, float]:
    calibrated = row.get("calibrated_probabilities", {}).get(task)
    if calibrated:
        return {str(k): float(v) for k, v in calibrated.items()}
    probs = row.get("probabilities", {}).get(task)
    if not probs:
        raise ValueError("row %r has no probabilities for %s" % (row.get("incident_id"), task))
    return {str(k): float(v) for k, v in probs.items()}


def signals_for(row: Mapping[str, Any], *, entropy_cutoff: float, top2_cutoff: float) -> Dict[str, Any]:
    confidences = {}
    entropies = {}
    second_mass = {}
    for task in TASKS:
        probs = task_probs(row, task)
        _label, conf = top_confidence(probs)
        confidences[task] = conf
        entropies[task] = normalized_entropy(list(probs.values()))
        ordered = sorted((float(v) for v in probs.values()), reverse=True)
        # Mass on the runner-up label. A large runner-up is the multi-cause smell; the
        # combined top-1+top-2 mass is large even for a single confident answer.
        second_mass[task] = ordered[1] if len(ordered) > 1 else 0.0
    min_conf = min(confidences.values())
    max_entropy = max(entropies.values())
    predicted_failure = str(row["pred"]["failure"])
    predicted_domain = str(row["pred"]["domain"])
    allowed_domains = FAILURE_DOMAIN_COMPAT.get(predicted_failure, set())
    contradictory = bool(allowed_domains) and predicted_domain not in allowed_domains
    supplied = row.get("signals") or {}
    evidence_sufficient = supplied.get("evidence_sufficient")
    if evidence_sufficient is None:
        evidence_sufficient = int(row.get("evidence_count", 2)) >= 2
    symptom_root_uncertain = bool(supplied.get("symptom_root_uncertain", False))
    multi_cause_suspected = bool(supplied.get("multi_cause_suspected", False)) or (
        max(second_mass.values()) >= top2_cutoff
    ) or predicted_failure == "unknown_or_multiple" or predicted_domain == "unknown_or_multiple"
    return {
        "confidence": {t: round(confidences[t], 6) for t in TASKS},
        "min_confidence": round(min_conf, 6),
        "entropy": {t: round(entropies[t], 6) for t in TASKS},
        "max_entropy": round(max_entropy, 6),
        "second_label_mass": {t: round(second_mass[t], 6) for t in TASKS},
        "evidence_sufficient": bool(evidence_sufficient),
        "cross_task_contradiction": contradictory,
        "multi_cause_suspected": bool(multi_cause_suspected),
        "symptom_root_uncertain": symptom_root_uncertain,
        "entropy_over_cutoff": max_entropy > entropy_cutoff,
    }


def decide(row: Mapping[str, Any], policy: Mapping[str, Any]) -> Dict[str, Any]:
    thresholds = policy["thresholds"]
    signals = signals_for(row,
                          entropy_cutoff=float(thresholds["entropy_cutoff"]),
                          top2_cutoff=float(thresholds["second_mass_cutoff"]))
    outcome = "accepted"
    reasons: List[str] = []
    if not signals["evidence_sufficient"]:
        outcome = "insufficient_information"
        reasons.append("evidence_insufficient")
    elif signals["multi_cause_suspected"]:
        outcome = "multiple_causes"
        reasons.append("multi_cause_suspected")
    elif signals["cross_task_contradiction"]:
        outcome = "conflicting_predictions"
        reasons.append("failure_label_incompatible_with_domain")
    elif signals["symptom_root_uncertain"]:
        outcome = "needs_review"
        reasons.append("symptom_vs_root_cause_unclear")
    elif signals["min_confidence"] < float(thresholds["confidence"]):
        outcome = "needs_review"
        reasons.append("calibrated_confidence_below_threshold")
    elif signals["entropy_over_cutoff"]:
        outcome = "needs_review"
        reasons.append("entropy_above_cutoff")
    return {"outcome": outcome, "reasons": reasons, "signals": signals}


def risk_table(rows: Sequence[Mapping[str, Any]], target_task: str = "failure",
               entropy_cutoff: float = DEFAULT_ENTROPY_CUTOFF,
               second_mass_cutoff: float = DEFAULT_SECOND_MASS_CUTOFF) -> List[Dict[str, Any]]:
    """Selective risk as a function of the confidence threshold.

    Non-confidence gates (evidence, multi-cause, contradiction, symptom ambiguity,
    entropy) are applied first, so the coverage reported here is the coverage the
    full decision gate will actually achieve at each confidence threshold.
    """
    prepared = []
    for row in rows:
        signals = signals_for(row, entropy_cutoff=entropy_cutoff,
                              top2_cutoff=second_mass_cutoff)
        blocked = (
            not signals["evidence_sufficient"]
            or signals["multi_cause_suspected"]
            or signals["cross_task_contradiction"]
            or signals["symptom_root_uncertain"]
            or signals["entropy_over_cutoff"]
        )
        prepared.append((row, signals, blocked))
    values = sorted({round(s["min_confidence"], 6) for _r, s, _b in prepared}, reverse=True)
    table = []
    for t in values:
        accepted = [r for r, s, blocked in prepared if not blocked and s["min_confidence"] >= t]
        errors = sum(1 for r in accepted if r["expected"][target_task] != r["pred"][target_task])
        table.append({
            "threshold": t,
            "accepted": len(accepted),
            "coverage": safe_div(len(accepted), len(rows)),
            "accepted_errors": errors,
            "selective_risk": safe_div(errors, len(accepted)),
        })
    return table


def fit_policy(rows: Sequence[Mapping[str, Any]], target_error: float, min_coverage: float,
               entropy_cutoff: float, second_mass_cutoff: float) -> Dict[str, Any]:
    if not (0.0 < target_error < 1.0):
        raise ValueError("target_error must be in (0, 1)")
    if not (0.0 <= min_coverage <= 1.0):
        raise ValueError("min_coverage must be in [0, 1]")
    # Estimate the confidence threshold over the *whole calibration split* so the
    # reported coverage/risk is the quantity the policy will actually achieve.
    table = risk_table(rows, "failure", entropy_cutoff, second_mass_cutoff)
    feasible = [r for r in table
                if r["coverage"] >= min_coverage and r["selective_risk"] <= target_error]
    if feasible:
        chosen = max(feasible, key=lambda r: (r["coverage"], -r["threshold"]))
        status = "feasible"
    else:
        # No threshold meets the contract. Pick the highest coverage that stays under
        # target_error on the *observed* calibration data, else the safest threshold;
        # record that the contract was not met instead of silently pretending it was.
        under = [r for r in table if r["selective_risk"] <= target_error]
        chosen = max(under, key=lambda r: r["coverage"]) if under else table[-1]
        status = "target_not_met_on_calibration"
    return {
        "abstention_version": "1.0",
        "protocol_version": PROTOCOL_VERSION,
        "created_at": utcnow(),
        "fit_split": "calibration",
        "n": len(rows),
        "target_error": target_error,
        "min_coverage": min_coverage,
        "thresholds": {
            "confidence": chosen["threshold"],
            "entropy_cutoff": entropy_cutoff,
            "second_mass_cutoff": second_mass_cutoff,
        },
        "calibration_selective_risk": chosen["selective_risk"],
        "calibration_coverage": chosen["coverage"],
        "status": status,
        "risk_table": table,
        "note": ("Thresholds are frozen here and must not be re-tuned on the locked test. "
                 "Entropy and the contextual flags are secondary triggers; confidence is primary."),
    }


def _outcome_metrics(rows: Sequence[Mapping[str, Any]], decisions: Sequence[Mapping[str, Any]],
                     task: str) -> Dict[str, Any]:
    outcomes = [d["outcome"] for d in decisions]
    base = selective_metrics(rows, task, outcomes)
    counts = {o: outcomes.count(o) for o in OUTCOMES}
    correct_accepted = sum(1 for r, o in zip(rows, outcomes)
                           if o == "accepted" and r["expected"][task] == r["pred"][task])
    return {
        "task": task,
        "outcome_counts": counts,
        "human_review_count": len(rows) - counts["accepted"],
        "human_review_rate": safe_div(len(rows) - counts["accepted"], len(rows)),
        "coverage": base["coverage"],
        "accepted": base["accepted"],
        "accepted_errors": base["accepted_errors"],
        "selective_accuracy": base["selective_accuracy"],
        "selective_risk": base["selective_risk"],
        "accepted_correct": correct_accepted,
    }


def apply_policy(rows: Sequence[Mapping[str, Any]], policy: Mapping[str, Any]) -> Dict[str, Any]:
    decisions = [decide(r, policy) for r in rows]
    return {
        "policy": {k: policy[k] for k in ("protocol_version", "target_error", "min_coverage", "thresholds")},
        "n": len(rows),
        "tasks": {task: _outcome_metrics(rows, decisions, task) for task in TASKS},
        "decisions": [
            {
                "incident_id": r.get("incident_id"),
                "outcome": d["outcome"],
                "reasons": d["reasons"],
                "signals": d["signals"],
            }
            for r, d in zip(rows, decisions)
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    fit = sub.add_parser("fit")
    fit.add_argument("--predictions", required=True)
    fit.add_argument("--target-error", type=float, required=True)
    fit.add_argument("--min-coverage", type=float, default=0.0)
    fit.add_argument("--entropy-cutoff", type=float, default=DEFAULT_ENTROPY_CUTOFF)
    fit.add_argument("--second-mass-cutoff", type=float, default=DEFAULT_SECOND_MASS_CUTOFF)
    fit.add_argument("--out", required=True)

    app = sub.add_parser("apply")
    app.add_argument("--predictions", required=True)
    app.add_argument("--policy", required=True)
    app.add_argument("--report", default=None)

    args = ap.parse_args()
    rows = read_jsonl(args.predictions)
    if not rows:
        raise SystemExit("no predictions in %s" % args.predictions)
    if args.command == "fit":
        policy = fit_policy(rows, args.target_error, args.min_coverage,
                            args.entropy_cutoff, args.second_mass_cutoff)
        policy["source_predictions"] = str(args.predictions)
        policy["source_sha256"] = sha256_file(args.predictions)
        write_json(args.out, policy)
        print("threshold=%.4f coverage=%.3f risk=%.3f status=%s"
              % (policy["thresholds"]["confidence"], policy["calibration_coverage"],
                 policy["calibration_selective_risk"], policy["status"]))
        print("wrote", args.out)
        return 0

    with open(args.policy, encoding="utf-8") as f:
        policy = json.load(f)
    report = apply_policy(rows, policy)
    report["policy_source"] = str(args.policy)
    report["policy_sha256"] = sha256_file(args.policy)
    report["predictions_source"] = str(args.predictions)
    report["predictions_sha256"] = sha256_file(args.predictions)
    if args.report:
        write_json(args.report, report)
    for task in TASKS:
        m = report["tasks"][task]
        print("%-8s coverage=%.3f selective_risk=%.3f accepted_errors=%d review=%d"
              % (task, m["coverage"], m["selective_risk"], m["accepted_errors"],
                 m["human_review_count"]))
    print("wrote", args.report or "(no report path)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
