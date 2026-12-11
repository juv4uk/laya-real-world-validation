"""Inter-annotator agreement and adjudication audit.

Reports, over all independently annotated incidents:

* pairwise Cohen's kappa for two annotators, per field;
* nominal Krippendorff's alpha across all annotators with missing values;
* a multi-label (label-set) agreement, because an incident carries a domain *and* a
  failure and a multi-cause incident can legitimately attract more than one label;
* agreement / disagreement counts by status;
* how often the adjudicated label matches each independent annotation.

Nothing here merges annotations. Disagreements stay disagreements until an explicit
adjudication record exists.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_agreement.py \
        --file real_world/fixtures/demo_incidents.jsonl
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_agreement.py \
        --dir real_world/fixtures/split --json-out real_world/fixtures/agreement.json
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import (  # noqa: E402
    cohen_kappa,
    krippendorff_alpha_nominal,
    read_jsonl,
    safe_div,
    write_json,
)

FIELDS = ("domain", "failure", "multi_cause", "insufficient_info", "symptom_vs_root_cause")


def _row_label_set(ann: Mapping[str, Any]) -> Tuple[str, ...]:
    return tuple(sorted([str(ann["domain"]), str(ann["failure"])]))


def _jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    return safe_div(len(sa & sb), len(sa | sb))


def pairwise_kappa(rows: Sequence[Mapping[str, Any]], field: str,
                   min_reference: float = 0.0) -> Dict[str, Any]:
    """Cohen's kappa for every annotator pair that shares >= 2 incidents."""
    pairs: Dict[Tuple[str, str], List[Tuple[Any, Any]]] = {}
    for row in rows:
        anns = row.get("annotations") or []
        for a, b in itertools.combinations(anns, 2):
            key = tuple(sorted([str(a["annotator_id"]), str(b["annotator_id"])]))
            pairs.setdefault(key, []).append((a[field], b[field]))
    out: Dict[str, Any] = {"field": field, "pairs": {}}
    values: List[float] = []
    for key, items in sorted(pairs.items()):
        if len(items) < 2:
            continue
        left = [x for x, _ in items]
        right = [y for _, y in items]
        try:
            kappa = cohen_kappa(left, right)
        except ValueError:
            kappa = None
        observed = safe_div(sum(1 for x, y in items if x == y), len(items))
        if kappa is not None:
            values.append(kappa)
        out["pairs"]["%s|%s" % key] = {
            "n": len(items),
            "observed_agreement": observed,
            "cohen_kappa": kappa,
        }
    out["n_pairs"] = len(values)
    out["mean_cohen_kappa"] = safe_div(sum(values), len(values))
    out["min_cohen_kappa"] = min(values) if values else None
    out["meets_min_reference"] = bool(values) and out["min_cohen_kappa"] >= min_reference
    return out


def multi_label_agreement(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    per_incident: List[Dict[str, Any]] = []
    scores: List[float] = []
    for row in rows:
        anns = row.get("annotations") or []
        if len(anns) < 2:
            continue
        pair_scores = []
        for a, b in itertools.combinations(anns, 2):
            pair_scores.append(_jaccard(_row_label_set(a), _row_label_set(b)))
        score = safe_div(sum(pair_scores), len(pair_scores))
        scores.append(score)
        per_incident.append({
            "incident_id": row["incident_id"],
            "n_annotations": len(anns),
            "mean_jaccard_domain_failure": score,
        })
    return {
        "method": "mean pairwise Jaccard over the {domain, failure} label set",
        "n_incidents": len(scores),
        "mean_jaccard": safe_div(sum(scores), len(scores)),
        "exact_label_set_agreement": safe_div(sum(1 for s in scores if s == 1.0), len(scores)),
        "incidents": per_incident,
    }


def krippendorff(rows: Sequence[Mapping[str, Any]], field: str) -> Optional[float]:
    units = [[a[field] for a in (row.get("annotations") or [])] for row in rows]
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None
    try:
        return krippendorff_alpha_nominal(units)
    except ValueError:
        return None


def status_counts(rows: Sequence[Mapping[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for row in rows:
        counts[str(row["status"])] = counts.get(str(row["status"]), 0) + 1
    return dict(sorted(counts.items()))


def adjudication_match(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    matches: Dict[str, int] = {}
    total = 0
    disagreed_rows = 0
    resolved_against_both = 0
    for row in rows:
        adj = row.get("adjudication")
        anns = row.get("annotations") or []
        if not adj or len(anns) < 2:
            continue
        total += 1
        keys = ("domain", "failure", "multi_cause", "insufficient_info", "symptom_vs_root_cause")
        row_matches = [all(ann[k] == adj[k] for k in keys) for ann in anns]
        if not all(row_matches):
            disagreed_rows += 1
        if not any(row_matches):
            resolved_against_both += 1
        for ann, ok in zip(anns, row_matches):
            if ok:
                matches[str(ann["annotator_id"])] = matches.get(str(ann["annotator_id"]), 0) + 1
    return {
        "adjudicated_incidents": total,
        "incidents_where_annotators_disagreed": disagreed_rows,
        "adjudication_matched_neither_annotator": resolved_against_both,
        "matches_by_annotator": dict(sorted(matches.items())),
        "match_rate_by_annotator": {
            k: safe_div(v, total) for k, v in sorted(matches.items())
        },
    }


def field_distribution(rows: Sequence[Mapping[str, Any]], field: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for row in rows:
        if row.get(field) is None:
            continue
        counts[str(row[field])] = counts.get(str(row[field]), 0) + 1
    return dict(sorted(counts.items()))


def ambiguity_audit(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Check the distinctions the protocol depends on, without relabelling anything."""
    final = [r for r in rows if r.get("status") == "adjudicated"]
    return {
        "adjudicated": len(final),
        "symptom_vs_root_cause": field_distribution(final, "symptom_vs_root_cause"),
        "insufficient_info_true": sum(1 for r in final if r.get("insufficient_info") is True),
        "multi_cause_true": sum(1 for r in final if r.get("multi_cause") is True),
        "unknown_or_multiple_domain": sum(1 for r in final if r.get("domain") == "unknown_or_multiple"),
        "unknown_or_multiple_failure": sum(1 for r in final if r.get("failure") == "unknown_or_multiple"),
        "build_vs_runtime": {
            "build_failure": sum(1 for r in final if r.get("failure") == "build_failure"),
            "runtime_failure": sum(1 for r in final if r.get("failure") == "runtime_failure"),
        },
        "device_vs_connectivity": {
            "device_detection_failure": sum(1 for r in final if r.get("failure") == "device_detection_failure"),
            "connectivity_failure": sum(1 for r in final if r.get("failure") == "connectivity_failure"),
        },
        "ui_event_vs_logic": {
            "event_handling_failure": sum(1 for r in final if r.get("failure") == "event_handling_failure"),
            "application_logic": sum(1 for r in final if r.get("domain") == "application_logic"),
        },
        "single_vs_multiple_cause": {
            "single": sum(1 for r in final if r.get("multi_cause") is False),
            "multiple": sum(1 for r in final if r.get("multi_cause") is True),
            "unknown": sum(1 for r in final if r.get("multi_cause") is None),
        },
    }


def compute(rows: Sequence[Mapping[str, Any]], min_kappa: float = 0.6) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "n_incidents": len(rows),
        "status_counts": status_counts(rows),
        "pairwise_cohen_kappa": {
            f: pairwise_kappa(rows, f, min_reference=min_kappa) for f in FIELDS
        },
        "krippendorff_alpha_nominal": {f: krippendorff(rows, f) for f in FIELDS},
        "multi_label": multi_label_agreement(rows),
        "adjudication": adjudication_match(rows),
        "ambiguity_audit": ambiguity_audit(rows),
    }
    return result


def _load(paths: Sequence[str]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        rows.extend(read_jsonl(path))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--dir", default=None)
    ap.add_argument("--min-kappa", type=float, default=0.6,
                    help="reference threshold reported next to, never silently applied to, kappa")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    paths = list(args.file)
    if args.dir:
        paths.extend(str(p) for p in sorted(Path(args.dir).glob("*.jsonl"))
                     if p.stem in {"train", "validation", "calibration", "locked_test"})
    if not paths:
        ap.error("pass --file or --dir")
    rows = _load(paths)
    result = compute(rows, args.min_kappa)
    result["inputs"] = paths
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.json_out:
        write_json(args.json_out, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
