"""Metrics and family-level bootstrap used by every evaluator.

The bootstrap resamples whole `family_id` clusters, not individual rows. That is the
unit that the split protocol keeps intact, so it is also the unit uncertainty should
respect. All functions are dependency-free apart from the local common helpers.
"""
from __future__ import annotations

import math
import random
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from rw_common import (
    DOMAIN_LABELS,
    FAILURE_LABELS,
    normalized_entropy,
    safe_div,
    top_confidence,
)

TASK_LABELS = {"domain": DOMAIN_LABELS, "failure": FAILURE_LABELS}


def accuracy(rows: Sequence[Mapping[str, Any]], task: str) -> float:
    return safe_div(sum(int(r["expected"][task] == r["pred"][task]) for r in rows), len(rows))


def per_class_prf(rows: Sequence[Mapping[str, Any]], task: str,
                  labels: Optional[Sequence[str]] = None) -> Tuple[Dict[str, Dict[str, float]], Dict[str, float]]:
    labels = list(labels or TASK_LABELS[task])
    y_true = [r["expected"][task] for r in rows]
    y_pred = [r["pred"][task] for r in rows]
    per: Dict[str, Dict[str, float]] = {}
    for lab in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lab and p == lab)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lab and p == lab)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lab and p != lab)
        support = sum(1 for t in y_true if t == lab)
        prec = safe_div(tp, tp + fp)
        rec = safe_div(tp, tp + fn)
        f1 = safe_div(2 * prec * rec, prec + rec)
        per[lab] = {"support": support, "precision": prec, "recall": rec, "f1": f1}
    present = [lab for lab in labels if per[lab]["support"] > 0]
    macro = {
        "precision": safe_div(sum(per[l]["precision"] for l in present), len(present)),
        "recall": safe_div(sum(per[l]["recall"] for l in present), len(present)),
        "f1": safe_div(sum(per[l]["f1"] for l in present), len(present)),
    }
    return per, macro


def macro_f1(rows: Sequence[Mapping[str, Any]], task: str,
             labels: Optional[Sequence[str]] = None) -> float:
    return per_class_prf(rows, task, labels)[1]["f1"]


def confusion(rows: Sequence[Mapping[str, Any]], task: str,
              labels: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    labels = list(labels or TASK_LABELS[task])
    idx = {lab: i for i, lab in enumerate(labels)}
    mat = [[0] * len(labels) for _ in labels]
    for r in rows:
        mat[idx[r["expected"][task]]][idx[r["pred"][task]]] += 1
    return {"labels": labels, "matrix": mat}


def _task_probs(row: Mapping[str, Any], task: str) -> Dict[str, float]:
    calibrated = row.get("calibrated_probabilities", {}).get(task)
    if calibrated:
        return {str(k): float(v) for k, v in calibrated.items()}
    probs = row.get("probabilities", {}).get(task)
    if probs:
        return {str(k): float(v) for k, v in probs.items()}
    # Fallback: one-hot from the prediction. This is only for old files that predate
    # probability capture; calibration and gates must use real probability output.
    return {str(row["pred"][task]): 1.0}


def _task_confidence(row: Mapping[str, Any], task: str) -> float:
    if "calibrated_confidence" in row and task in row["calibrated_confidence"]:
        return float(row["calibrated_confidence"][task])
    if "raw_answer_confidence" in row and task in row["raw_answer_confidence"]:
        return float(row["raw_answer_confidence"][task])
    return top_confidence(_task_probs(row, task))[1]


def _task_entropy(row: Mapping[str, Any], task: str) -> float:
    return normalized_entropy(list(_task_probs(row, task).values()))


def ece(rows: Sequence[Mapping[str, Any]], task: str, bins: int = 10) -> float:
    values = [(_task_confidence(r, task), int(r["expected"][task] == r["pred"][task])) for r in rows]
    if not values:
        return 0.0
    total = len(values)
    score = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        selected = [v for v in values if (lo <= v[0] < hi) or (b == bins - 1 and v[0] == hi)]
        if not selected:
            continue
        avg_conf = sum(v[0] for v in selected) / len(selected)
        acc = sum(v[1] for v in selected) / len(selected)
        score += (len(selected) / total) * abs(avg_conf - acc)
    return score


def calibration_curve(rows: Sequence[Mapping[str, Any]], task: str, bins: int = 10) -> List[Dict[str, Any]]:
    values = [(_task_confidence(r, task), int(r["expected"][task] == r["pred"][task])) for r in rows]
    out = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        selected = [v for v in values if (lo <= v[0] < hi) or (b == bins - 1 and v[0] == hi)]
        out.append({
            "bin": b,
            "low": round(lo, 4),
            "high": round(hi, 4),
            "n": len(selected),
            "avg_confidence": round(sum(v[0] for v in selected) / len(selected), 4) if selected else None,
            "accuracy": round(sum(v[1] for v in selected) / len(selected), 4) if selected else None,
        })
    return out


def brier_top1(rows: Sequence[Mapping[str, Any]], task: str) -> float:
    if not rows:
        return 0.0
    return safe_div(sum((_task_confidence(r, task) - int(r["expected"][task] == r["pred"][task])) ** 2
                        for r in rows), len(rows))


def brier_multiclass(rows: Sequence[Mapping[str, Any]], task: str,
                     labels: Optional[Sequence[str]] = None) -> float:
    labels = list(labels or TASK_LABELS[task])
    if not rows:
        return 0.0
    total = 0.0
    for r in rows:
        probs = _task_probs(r, task)
        total += sum((float(probs.get(lab, 0.0)) - (1.0 if r["expected"][task] == lab else 0.0)) ** 2
                     for lab in labels)
    return total / len(rows)


def nll(rows: Sequence[Mapping[str, Any]], task: str) -> float:
    values = []
    for r in rows:
        p = max(1e-12, float(_task_probs(r, task).get(r["expected"][task], 0.0)))
        values.append(-math.log(p))
    return safe_div(sum(values), len(values))


def confident_errors(rows: Sequence[Mapping[str, Any]], task: str,
                     threshold: float) -> Dict[str, Any]:
    errors = [r for r in rows if r["expected"][task] != r["pred"][task]]
    confident = [r for r in errors if _task_confidence(r, task) >= threshold]
    return {
        "threshold": threshold,
        "errors": len(errors),
        "confident_errors": len(confident),
        "confident_error_rate": safe_div(len(confident), len(rows)),
        "confident_error_share_of_errors": safe_div(len(confident), len(errors)),
        "incident_ids": [r.get("incident_id") for r in confident],
    }


def selective_metrics(rows: Sequence[Mapping[str, Any]], task: str,
                      decisions: Sequence[str]) -> Dict[str, Any]:
    if len(rows) != len(decisions):
        raise ValueError("rows and decisions must align")
    accepted_idx = [i for i, d in enumerate(decisions) if d == "accepted"]
    reviewed_idx = [i for i, d in enumerate(decisions) if d != "accepted"]
    accepted_correct = sum(int(rows[i]["expected"][task] == rows[i]["pred"][task]) for i in accepted_idx)
    reviewed_correct = sum(int(rows[i]["expected"][task] == rows[i]["pred"][task]) for i in reviewed_idx)
    return {
        "n": len(rows),
        "accepted": len(accepted_idx),
        "reviewed": len(reviewed_idx),
        "coverage": safe_div(len(accepted_idx), len(rows)),
        "selective_accuracy": safe_div(accepted_correct, len(accepted_idx)),
        "selective_risk": safe_div(len(accepted_idx) - accepted_correct, len(accepted_idx)),
        "review_accuracy": safe_div(reviewed_correct, len(reviewed_idx)),
        "accepted_errors": len(accepted_idx) - accepted_correct,
    }


# ---------------------------------------------------------------------------
# Family bootstrap
# ---------------------------------------------------------------------------
def _cluster(rows: Sequence[Mapping[str, Any]]) -> Dict[str, List[Mapping[str, Any]]]:
    out: Dict[str, List[Mapping[str, Any]]] = {}
    for r in rows:
        key = str(r.get("family_id") or r.get("incident_id"))
        out.setdefault(key, []).append(r)
    return out


def family_bootstrap(rows: Sequence[Mapping[str, Any]],
                     metric: Callable[[Sequence[Mapping[str, Any]]], float],
                     n_boot: int = 5000, seed: int = 20261211,
                     confidence: float = 0.95) -> Dict[str, Any]:
    if not rows:
        raise ValueError("family_bootstrap needs rows")
    clusters = _cluster(rows)
    keys = sorted(clusters)
    rng = random.Random(seed)
    point = metric(rows)
    values: List[float] = []
    for _ in range(n_boot):
        sample: List[Mapping[str, Any]] = []
        for _ in range(len(keys)):
            sample.extend(clusters[keys[rng.randrange(len(keys))]])
        values.append(metric(sample))
    values.sort()
    alpha = (1.0 - confidence) / 2.0
    lo = values[max(0, int(alpha * n_boot))]
    hi = values[min(n_boot - 1, int((1.0 - alpha) * n_boot) - 1)]
    return {
        "point": point,
        "ci_low": lo,
        "ci_high": hi,
        "n_boot": n_boot,
        "n_families": len(keys),
        "seed": seed,
        "confidence": confidence,
    }


def pair_rows(base: Sequence[Mapping[str, Any]],
              fine: Sequence[Mapping[str, Any]]) -> List[Tuple[Mapping[str, Any], Mapping[str, Any]]]:
    by_id = {str(r.get("incident_id")): r for r in fine}
    pairs = []
    for b in base:
        key = str(b.get("incident_id"))
        if key not in by_id:
            raise ValueError("fine-tuned predictions missing incident %r" % key)
        pairs.append((b, by_id[key]))
    if len(pairs) != len(fine):
        extra = set(by_id) - {str(b.get("incident_id")) for b in base}
        raise ValueError("fine-tuned predictions contain extra incidents: %r" % sorted(extra)[:5])
    return pairs


def paired_family_bootstrap(
    base: Sequence[Mapping[str, Any]],
    fine: Sequence[Mapping[str, Any]],
    metric: Callable[[Sequence[Mapping[str, Any]]], float],
    n_boot: int = 5000,
    seed: int = 20261211,
    confidence: float = 0.95,
) -> Dict[str, Any]:
    """CI for metric(fine) - metric(base), resampling families as paired clusters."""
    pairs = pair_rows(base, fine)
    clusters: Dict[str, List[Tuple[Mapping[str, Any], Mapping[str, Any]]]] = {}
    for b, f in pairs:
        key = str(b.get("family_id") or b.get("incident_id"))
        clusters.setdefault(key, []).append((b, f))
    keys = sorted(clusters)
    rng = random.Random(seed)
    point = metric([f for _b, f in pairs]) - metric([b for b, _f in pairs])
    values: List[float] = []
    for _ in range(n_boot):
        b_sample: List[Mapping[str, Any]] = []
        f_sample: List[Mapping[str, Any]] = []
        for _ in range(len(keys)):
            for b, f in clusters[keys[rng.randrange(len(keys))]]:
                b_sample.append(b)
                f_sample.append(f)
        values.append(metric(f_sample) - metric(b_sample))
    values.sort()
    alpha = (1.0 - confidence) / 2.0
    lo = values[max(0, int(alpha * n_boot))]
    hi = values[min(n_boot - 1, int((1.0 - alpha) * n_boot) - 1)]
    return {
        "delta": point,
        "ci_low": lo,
        "ci_high": hi,
        "n_boot": n_boot,
        "n_families": len(keys),
        "seed": seed,
        "confidence": confidence,
        "share_gt_zero": sum(1 for v in values if v > 0) / n_boot,
    }


def metric_accuracy(task: str) -> Callable[[Sequence[Mapping[str, Any]]], float]:
    return lambda rows: accuracy(rows, task)


def metric_macro_f1(task: str) -> Callable[[Sequence[Mapping[str, Any]]], float]:
    return lambda rows: macro_f1(rows, task)


def metric_ece(task: str) -> Callable[[Sequence[Mapping[str, Any]]], float]:
    return lambda rows: ece(rows, task)


def metric_cost(cost_fn: Callable[[Sequence[Mapping[str, Any]]], float]) -> Callable[[Sequence[Mapping[str, Any]]], float]:
    return cost_fn
