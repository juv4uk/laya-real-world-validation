"""External, per-task post-hoc calibration for the real-world evaluation.

The shipped Laya temperature is keyed by question type/option bucket, so `domain` and
`failure` (both Laya `choice` questions with 6 and 8 options) share one calibration
bucket in the checkpoint. This script fits a *separate* temperature per task on the
locked `calibration.jsonl` predictions and never edits the installed package or the
checkpoint.

Prediction row contract (one line per incident per profile)::

    {
      "incident_id": "...", "family_id": "...", "profile": "multilingual",
      "expected": {"domain": "...", "failure": "..."},
      "pred": {"domain": "...", "failure": "..."},
      "probabilities": {"domain": {"label": p, ...}, "failure": {"label": p, ...}},
      "raw_answer_confidence": {"domain": 0.7, "failure": 0.5},
      "logits": {"domain": {...}, "failure": {...}}      # optional, preserved if present
    }

Raw probabilities (and logits when supplied) are always preserved in the output;
calibrated values are added alongside, never substituted.

Commands::

    # Fit on calibration only, write a reusable profile
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_calibration.py fit \
        --predictions real_world/predictions/multilingual.calibration.jsonl \
        --out real_world/calibration/multilingual.calibration_profile.json

    # Apply to another split and report metrics
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_calibration.py apply \
        --predictions real_world/predictions/multilingual.locked_test.jsonl \
        --profile real_world/calibration/multilingual.calibration_profile.json \
        --out real_world/predictions/multilingual.locked_test.calibrated.jsonl \
        --report real_world/reports/multilingual.locked_test.calibration.json
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import (  # noqa: E402
    PROTOCOL_VERSION,
    read_jsonl,
    sha256_file,
    utcnow,
    write_json,
    write_jsonl,
)
from rw_stats import (  # noqa: E402
    calibration_curve,
    confident_errors,
    ece,
    family_bootstrap,
    brier_multiclass,
    nll,
    paired_family_bootstrap,
    per_class_prf,
    accuracy,
)

TASKS = ("domain", "failure")
TEMP_MIN, TEMP_MAX = 0.05, 20.0


def _probs(row: Mapping[str, Any], task: str) -> Dict[str, float]:
    probs = row.get("probabilities", {}).get(task)
    if not probs:
        raise ValueError("row %r has no probabilities for %s" % (row.get("incident_id"), task))
    total = sum(float(v) for v in probs.values())
    if total <= 0:
        raise ValueError("row %r has non-positive probability sum for %s" % (row.get("incident_id"), task))
    return {str(k): float(v) / total for k, v in probs.items()}


def temperature_scale(probs: Mapping[str, float], temperature: float) -> Dict[str, float]:
    """Apply p' = softmax(log(p) / T); log(p) is the logit up to an additive constant."""
    t = min(max(float(temperature), TEMP_MIN), TEMP_MAX)
    scaled = {k: math.log(max(float(v), 1e-12)) / t for k, v in probs.items()}
    peak = max(scaled.values())
    exps = {k: math.exp(v - peak) for k, v in scaled.items()}
    total = sum(exps.values())
    return {k: v / total for k, v in exps.items()}


def nll_for_temperature(rows: Sequence[Mapping[str, Any]], task: str, temperature: float) -> float:
    total = 0.0
    for row in rows:
        probs = temperature_scale(_probs(row, task), temperature)
        total += -math.log(max(1e-12, probs.get(row["expected"][task], 0.0)))
    return total / len(rows) if rows else 0.0


def fit_temperature(rows: Sequence[Mapping[str, Any]], task: str) -> Dict[str, Any]:
    if not rows:
        raise ValueError("cannot fit calibration on an empty split")
    # Coarse-to-fine grid search: deterministic, dependency-free, and monotone in NLL
    # for this one-parameter family. Refine around the best coarse point twice.
    best_t, best_nll = 1.0, nll_for_temperature(rows, task, 1.0)
    lo, hi, steps = TEMP_MIN, TEMP_MAX, 60
    for i in range(steps + 1):
        t = lo + (hi - lo) * i / steps
        value = nll_for_temperature(rows, task, t)
        if value < best_nll:
            best_t, best_nll = t, value
    for _ in range(2):
        span = (hi - lo) / steps
        lo, hi = max(TEMP_MIN, best_t - span), min(TEMP_MAX, best_t + span)
        for i in range(21):
            t = lo + (hi - lo) * i / 20
            value = nll_for_temperature(rows, task, t)
            if value < best_nll:
                best_t, best_nll = t, value
    raw_nll = nll(rows, task)
    return {
        "task": task,
        "temperature": best_t,
        "at_bound": bool(abs(best_t - TEMP_MIN) < 1e-9 or abs(best_t - TEMP_MAX) < 1e-9),
        "nll_before": raw_nll,
        "nll_after": best_nll,
        "n": len(rows),
        "search_bounds": [TEMP_MIN, TEMP_MAX],
    }


def calibrated_rows(rows: Sequence[Mapping[str, Any]], temps: Mapping[str, float]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for row in rows:
        new = copy.deepcopy(row)
        new.setdefault("raw_probabilities", copy.deepcopy(row.get("probabilities", {})))
        if row.get("logits"):
            new.setdefault("raw_logits", copy.deepcopy(row["logits"]))
        cal_probs: Dict[str, Dict[str, float]] = {}
        cal_conf: Dict[str, float] = {}
        for task in TASKS:
            probs = temperature_scale(_probs(row, task), temps[task])
            cal_probs[task] = probs
            cal_conf[task] = max(probs.values())
        new["calibrated_probabilities"] = cal_probs
        new["calibrated_confidence"] = cal_conf
        new["calibration_temperatures"] = dict(temps)
        out.append(new)
    return out


def _metrics(rows: Sequence[Mapping[str, Any]], task: str) -> Dict[str, Any]:
    return {
        "n": len(rows),
        "accuracy": accuracy(rows, task),
        "macro_f1": per_class_prf(rows, task)[1]["f1"],
        "ece": ece(rows, task),
        "brier_top1": _brier_top1(rows, task),
        "brier_multiclass": brier_multiclass(rows, task),
        "nll": nll(rows, task),
        "calibration_curve": calibration_curve(rows, task),
    }


def _brier_top1(rows: Sequence[Mapping[str, Any]], task: str) -> float:
    from rw_stats import _task_confidence  # local import keeps rw_stats' private helper private-ish
    if not rows:
        return 0.0
    return sum((_task_confidence(r, task) - int(r["expected"][task] == r["pred"][task])) ** 2
               for r in rows) / len(rows)


def _metric_fn(metric: str, task: str):
    if metric == "ece":
        return lambda rows: ece(rows, task)
    if metric == "brier":
        return lambda rows: brier_multiclass(rows, task)
    if metric == "nll":
        return lambda rows: nll(rows, task)
    raise ValueError("unknown metric %r" % metric)


def compare(rows: Sequence[Mapping[str, Any]], temps: Mapping[str, float],
            confident_threshold: float = 0.9) -> Dict[str, Any]:
    raw = rows
    cal = calibrated_rows(rows, temps)
    report: Dict[str, Any] = {
        "calibration_temperatures": dict(temps),
        "confident_error_threshold": confident_threshold,
        "tasks": {},
    }
    for task in TASKS:
        task_report = {
            "raw": _metrics(raw, task),
            "calibrated": _metrics(cal, task),
            "confident_errors_raw": confident_errors(raw, task, confident_threshold),
            "confident_errors_calibrated": confident_errors(cal, task, confident_threshold),
            "bootstrap": {},
        }
        for metric in ("ece", "brier", "nll"):
            fn = _metric_fn(metric, task)
            task_report["bootstrap"][metric] = {
                "raw": family_bootstrap(raw, fn),
                "calibrated": family_bootstrap(cal, fn),
                "delta_calibrated_minus_raw": paired_family_bootstrap(raw, cal, fn),
            }
        report["tasks"][task] = task_report
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    fit = sub.add_parser("fit")
    fit.add_argument("--predictions", required=True)
    fit.add_argument("--out", required=True)
    fit.add_argument("--protocol-version", default=PROTOCOL_VERSION)

    apply_p = sub.add_parser("apply")
    apply_p.add_argument("--predictions", required=True)
    apply_p.add_argument("--profile", required=True)
    apply_p.add_argument("--out", required=True)
    apply_p.add_argument("--report", default=None)
    apply_p.add_argument("--confident-threshold", type=float, default=0.9)

    args = ap.parse_args()
    if args.command == "fit":
        rows = read_jsonl(args.predictions)
        if not rows:
            raise SystemExit("no calibration predictions in %s" % args.predictions)
        fitted = {task: fit_temperature(rows, task) for task in TASKS}
        profile = {
            "calibration_version": "1.0",
            "protocol_version": args.protocol_version,
            "created_at": utcnow(),
            "source_predictions": str(args.predictions),
            "source_sha256": sha256_file(args.predictions),
            "n": len(rows),
            "fitted": fitted,
            "temperatures": {task: fitted[task]["temperature"] for task in TASKS},
            "shared_upstream_bucket": "choice:6-10",
            "note": ("Fitted externally per task; the checkpoint's shared choice bucket and its "
                     "stored temperature are not modified."),
        }
        write_json(args.out, profile)
        print(json.dumps(profile["temperatures"], indent=2))
        print("wrote", args.out)
        return 0

    rows = read_jsonl(args.predictions)
    with open(args.profile, encoding="utf-8") as f:
        profile = json.load(f)
    temps = {task: float(profile["temperatures"][task]) for task in TASKS}
    cal = calibrated_rows(rows, temps)
    write_jsonl(args.out, cal)
    report = compare(rows, temps, args.confident_threshold)
    report["profile"] = str(args.profile)
    report["profile_sha256"] = sha256_file(args.profile)
    report["predictions"] = str(args.predictions)
    report["predictions_sha256"] = sha256_file(args.predictions)
    if args.report:
        write_json(args.report, report)
    for task in TASKS:
        t = report["tasks"][task]
        print("%-8s raw ECE=%.4f calibrated ECE=%.4f  raw NLL=%.4f calibrated NLL=%.4f"
              % (task, t["raw"]["ece"], t["calibrated"]["ece"], t["raw"]["nll"], t["calibrated"]["nll"]))
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
