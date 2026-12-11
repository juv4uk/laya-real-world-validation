"""Task-specific abstention gates for Laya real-world validation.

Confidence thresholds are fitted independently for domain and failure on the
calibration split. Evidence absence fails closed. A large runner-up probability is
reported as ambiguity evidence, but is never treated as proof of multiple causes.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Mapping, Sequence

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
OUTCOMES = (
    "accepted",
    "needs_review",
    "insufficient_information",
    "multiple_causes",
    "conflicting_predictions",
)
DEFAULT_ENTROPY_CUTOFF = 0.85


def task_probs(row: Mapping[str, Any], task: str) -> Dict[str, float]:
    calibrated = row.get("calibrated_probabilities", {}).get(task)
    if calibrated:
        return {str(k): float(v) for k, v in calibrated.items()}
    probs = row.get("probabilities", {}).get(task)
    if not probs:
        raise ValueError("row %r has no probabilities for %s" % (row.get("incident_id"), task))
    return {str(k): float(v) for k, v in probs.items()}


def signals_for(row: Mapping[str, Any]) -> Dict[str, Any]:
    """Collect prediction and intake signals without consulting gold labels."""
    confidences: Dict[str, float] = {}
    entropies: Dict[str, float] = {}
    runner_up_mass: Dict[str, float] = {}
    for task in TASKS:
        probs = task_probs(row, task)
        _label, confidence = top_confidence(probs)
        confidences[task] = confidence
        entropies[task] = normalized_entropy(list(probs.values()))
        ordered = sorted((float(value) for value in probs.values()), reverse=True)
        runner_up_mass[task] = ordered[1] if len(ordered) > 1 else 0.0

    predicted_failure = str(row.get("pred", {}).get("failure", ""))
    predicted_domain = str(row.get("pred", {}).get("domain", ""))
    allowed_domains = FAILURE_DOMAIN_COMPAT.get(predicted_failure, set())
    contradictory = (
        bool(allowed_domains)
        and predicted_domain not in allowed_domains
        and predicted_domain != "unknown_or_multiple"
    )

    supplied = row.get("signals") or {}
    if "evidence_sufficient" in supplied:
        evidence_sufficient = bool(supplied["evidence_sufficient"])
        evidence_source = str(supplied.get("evidence_source", "intake"))
    elif row.get("evidence_count") is not None:
        evidence_sufficient = int(row["evidence_count"]) >= 1
        evidence_source = "redacted_evidence_presence"
    else:
        # Fail closed. Missing evidence metadata must never silently count as evidence.
        evidence_sufficient = False
        evidence_source = "missing_evidence_metadata"

    multi_cause_suspected = bool(supplied.get("multi_cause_suspected", False))
    if predicted_failure == "unknown_or_multiple" or predicted_domain == "unknown_or_multiple":
        multi_cause_suspected = True

    return {
        "confidence": {task: round(confidences[task], 6) for task in TASKS},
        "entropy": {task: round(entropies[task], 6) for task in TASKS},
        "runner_up_mass": {task: round(runner_up_mass[task], 6) for task in TASKS},
        "evidence_sufficient": evidence_sufficient,
        "evidence_source": evidence_source,
        "multi_cause_suspected": multi_cause_suspected,
        "cross_task_contradiction": contradictory,
        "symptom_root_uncertain": bool(supplied.get("symptom_root_uncertain", False)),
    }


def _context_outcome(signals: Mapping[str, Any]) -> tuple[str | None, List[str]]:
    if not signals["evidence_sufficient"]:
        return "insufficient_information", ["evidence_missing_or_unverified"]
    if signals["multi_cause_suspected"]:
        return "multiple_causes", ["explicit_multi_cause_or_unknown_label"]
    if signals["cross_task_contradiction"]:
        return "conflicting_predictions", ["failure_label_incompatible_with_domain"]
    if signals["symptom_root_uncertain"]:
        return "needs_review", ["symptom_vs_root_cause_unclear"]
    return None, []


def _task_threshold(policy: Mapping[str, Any], task: str) -> Mapping[str, Any]:
    thresholds = policy["thresholds"]
    if task not in thresholds or not isinstance(thresholds[task], Mapping):
        raise ValueError("abstention policy has no independent threshold for %s" % task)
    return thresholds[task]


def decide(row: Mapping[str, Any], policy: Mapping[str, Any]) -> Dict[str, Any]:
    signals = signals_for(row)
    common_outcome, common_reasons = _context_outcome(signals)
    task_outcomes: Dict[str, Dict[str, Any]] = {}

    for task in TASKS:
        reasons = list(common_reasons)
        if common_outcome is not None:
            outcome = common_outcome
        else:
            threshold = _task_threshold(policy, task)
            confidence = float(signals["confidence"][task])
            entropy = float(signals["entropy"][task])
            if confidence < float(threshold["confidence"]):
                outcome = "needs_review"
                reasons.append("task_specific_calibrated_confidence_below_threshold")
            elif entropy > float(threshold["entropy_cutoff"]):
                outcome = "needs_review"
                reasons.append("task_specific_entropy_above_cutoff")
            else:
                outcome = "accepted"
        task_outcomes[task] = {"outcome": outcome, "reasons": reasons}

    if common_outcome is not None:
        overall = common_outcome
        reasons = common_reasons
    elif all(task_outcomes[task]["outcome"] == "accepted" for task in TASKS):
        overall = "accepted"
        reasons = []
    else:
        overall = "needs_review"
        reasons = [
            "%s:%s" % (task, reason)
            for task in TASKS
            for reason in task_outcomes[task]["reasons"]
        ]

    return {
        "outcome": overall,
        "task_outcomes": task_outcomes,
        "reasons": reasons,
        "signals": signals,
    }


def risk_table(
    rows: Sequence[Mapping[str, Any]],
    target_task: str,
    entropy_cutoff: float = DEFAULT_ENTROPY_CUTOFF,
) -> List[Dict[str, Any]]:
    """Risk/coverage curve for one task using only that task's confidence."""
    if target_task not in TASKS:
        raise ValueError("unknown task %r" % target_task)
    if not rows:
        raise ValueError("cannot fit abstention on an empty calibration split")

    prepared = []
    confidences = []
    for row in rows:
        signals = signals_for(row)
        common_outcome, _reasons = _context_outcome(signals)
        confidence = float(signals["confidence"][target_task])
        entropy = float(signals["entropy"][target_task])
        blocked = common_outcome is not None or entropy > entropy_cutoff
        prepared.append((row, confidence, blocked))
        confidences.append(confidence)

    # Include an explicit zero-coverage candidate. If the target risk is infeasible,
    # the fallback must never accidentally select the least conservative threshold.
    candidates = sorted(set(round(value, 8) for value in confidences), reverse=True)
    candidates.insert(0, max(candidates) + 1e-6)
    table: List[Dict[str, Any]] = []
    for threshold in candidates:
        accepted = [
            row for row, confidence, blocked in prepared
            if not blocked and confidence >= threshold
        ]
        errors = sum(
            1 for row in accepted
            if row["expected"][target_task] != row["pred"][target_task]
        )
        table.append({
            "threshold": threshold,
            "accepted": len(accepted),
            "coverage": safe_div(len(accepted), len(rows)),
            "accepted_errors": errors,
            "selective_risk": safe_div(errors, len(accepted)),
        })
    return table


def _choose_threshold(
    table: Sequence[Mapping[str, Any]],
    target_error: float,
    min_coverage: float,
) -> tuple[Mapping[str, Any], str]:
    feasible = [
        item for item in table
        if float(item["coverage"]) >= min_coverage
        and float(item["selective_risk"]) <= target_error
    ]
    if feasible:
        chosen = max(feasible, key=lambda item: (item["coverage"], -item["threshold"]))
        return chosen, "feasible"

    # If the contract is infeasible on calibration, minimise observed risk first,
    # then minimise coverage (more abstention), then prefer the stricter threshold.
    chosen = min(
        table,
        key=lambda item: (
            float(item["selective_risk"]),
            float(item["coverage"]),
            -float(item["threshold"]),
        ),
    )
    return chosen, "target_not_met_on_calibration"


def fit_policy(
    rows: Sequence[Mapping[str, Any]],
    target_error: float,
    min_coverage: float,
    entropy_cutoff: float = DEFAULT_ENTROPY_CUTOFF,
    task_target_errors: Mapping[str, float] | None = None,
    task_min_coverages: Mapping[str, float] | None = None,
) -> Dict[str, Any]:
    if not rows:
        raise ValueError("cannot fit abstention on an empty calibration split")
    if not (0.0 < target_error < 1.0):
        raise ValueError("target_error must be in (0, 1)")
    if not (0.0 <= min_coverage <= 1.0):
        raise ValueError("min_coverage must be in [0, 1]")

    thresholds: Dict[str, Dict[str, float]] = {}
    task_reports: Dict[str, Dict[str, Any]] = {}
    risk_tables: Dict[str, List[Dict[str, Any]]] = {}
    errors = dict(task_target_errors or {})
    coverages = dict(task_min_coverages or {})

    for task in TASKS:
        task_error = float(errors.get(task, target_error))
        task_coverage = float(coverages.get(task, min_coverage))
        if not (0.0 < task_error < 1.0):
            raise ValueError("%s target_error must be in (0, 1)" % task)
        if not (0.0 <= task_coverage <= 1.0):
            raise ValueError("%s min_coverage must be in [0, 1]" % task)

        table = risk_table(rows, task, entropy_cutoff)
        chosen, status = _choose_threshold(table, task_error, task_coverage)
        thresholds[task] = {
            "confidence": float(chosen["threshold"]),
            "entropy_cutoff": float(entropy_cutoff),
        }
        risk_tables[task] = list(table)
        task_reports[task] = {
            "target_error": task_error,
            "min_coverage": task_coverage,
            "calibration_selective_risk": float(chosen["selective_risk"]),
            "calibration_coverage": float(chosen["coverage"]),
            "status": status,
            "chosen_threshold": dict(chosen),
        }

    return {
        "abstention_version": "2.0",
        "protocol_version": PROTOCOL_VERSION,
        "created_at": utcnow(),
        "fit_split": "calibration",
        "n": len(rows),
        "target_error": target_error,
        "min_coverage": min_coverage,
        "thresholds": thresholds,
        "tasks": task_reports,
        "risk_tables": risk_tables,
        # Compatibility convenience; canonical data is task-keyed above.
        "risk_table": risk_tables["failure"],
        "note": (
            "Domain and failure thresholds are fitted independently on calibration. "
            "Missing evidence fails closed. Runner-up probability is diagnostic only; "
            "it is not treated as proof of multiple causes. Never re-tune on locked test."
        ),
    }


def _outcome_metrics(
    rows: Sequence[Mapping[str, Any]],
    decisions: Sequence[Mapping[str, Any]],
    task: str,
) -> Dict[str, Any]:
    outcomes = [decision["task_outcomes"][task]["outcome"] for decision in decisions]
    base = selective_metrics(rows, task, outcomes)
    counts = {outcome: outcomes.count(outcome) for outcome in OUTCOMES}
    correct_accepted = sum(
        1 for row, outcome in zip(rows, outcomes)
        if outcome == "accepted" and row["expected"][task] == row["pred"][task]
    )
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


def apply_policy(
    rows: Sequence[Mapping[str, Any]],
    policy: Mapping[str, Any],
) -> Dict[str, Any]:
    decisions = [decide(row, policy) for row in rows]
    return {
        "policy": {
            key: policy[key]
            for key in ("protocol_version", "target_error", "min_coverage", "thresholds", "tasks")
            if key in policy
        },
        "n": len(rows),
        "tasks": {
            task: _outcome_metrics(rows, decisions, task)
            for task in TASKS
        },
        "decisions": [
            {
                "incident_id": row.get("incident_id"),
                "outcome": decision["outcome"],
                "task_outcomes": decision["task_outcomes"],
                "reasons": decision["reasons"],
                "signals": decision["signals"],
            }
            for row, decision in zip(rows, decisions)
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    fit = sub.add_parser("fit")
    fit.add_argument("--predictions", required=True)
    fit.add_argument("--target-error", type=float, required=True)
    fit.add_argument("--min-coverage", type=float, default=0.0)
    fit.add_argument("--domain-target-error", type=float, default=None)
    fit.add_argument("--failure-target-error", type=float, default=None)
    fit.add_argument("--domain-min-coverage", type=float, default=None)
    fit.add_argument("--failure-min-coverage", type=float, default=None)
    fit.add_argument("--entropy-cutoff", type=float, default=DEFAULT_ENTROPY_CUTOFF)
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
        target_errors = {
            task: value for task, value in (
                ("domain", args.domain_target_error),
                ("failure", args.failure_target_error),
            ) if value is not None
        }
        task_coverages = {
            task: value for task, value in (
                ("domain", args.domain_min_coverage),
                ("failure", args.failure_min_coverage),
            ) if value is not None
        }
        policy = fit_policy(
            rows,
            args.target_error,
            args.min_coverage,
            args.entropy_cutoff,
            task_target_errors=target_errors,
            task_min_coverages=task_coverages,
        )
        policy["source_predictions"] = str(args.predictions)
        policy["source_sha256"] = sha256_file(args.predictions)
        write_json(args.out, policy)
        for task in TASKS:
            item = policy["tasks"][task]
            print(
                "%-8s threshold=%.4f coverage=%.3f risk=%.3f status=%s"
                % (
                    task,
                    policy["thresholds"][task]["confidence"],
                    item["calibration_coverage"],
                    item["calibration_selective_risk"],
                    item["status"],
                )
            )
        print("wrote", args.out)
        return 0

    with open(args.policy, encoding="utf-8") as stream:
        policy = json.load(stream)
    report = apply_policy(rows, policy)
    report["policy_source"] = str(args.policy)
    report["policy_sha256"] = sha256_file(args.policy)
    report["predictions_source"] = str(args.predictions)
    report["predictions_sha256"] = sha256_file(args.predictions)
    if args.report:
        write_json(args.report, report)
    for task in TASKS:
        item = report["tasks"][task]
        print(
            "%-8s coverage=%.3f selective_risk=%.3f accepted_errors=%d review=%d"
            % (
                task,
                item["coverage"],
                item["selective_risk"],
                item["accepted_errors"],
                item["human_review_count"],
            )
        )
    print("wrote", args.report or "(no report path)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
