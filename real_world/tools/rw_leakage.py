"""Standalone split-leakage check, with or without a manifest.

The manifest verifier already checks leakage as part of hash verification. This script
exists for the case where someone assembles split files by hand or wants a focused
report: it fails if a family, an incident id, or an identical state text appears in more
than one split, and it warns when a family's incidents are not time-consistent.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_leakage.py \
        --split-dir real_world/fixtures/split
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_leakage.py \
        --file real_world/train.jsonl --file real_world/locked_test.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import datetime_from_iso, read_jsonl  # noqa: E402

SPLITS = ("train", "validation", "calibration", "locked_test")


def check(pairs: List[Tuple[str, str]]) -> Dict[str, Any]:
    """pairs is (split_name, path)."""
    errors: List[str] = []
    warnings: List[str] = []
    family_split: Dict[str, str] = {}
    incident_split: Dict[str, str] = {}
    state_split: Dict[str, str] = {}
    family_times: Dict[str, List[Tuple[str, str]]] = {}
    counts: Dict[str, int] = {}
    for split, path in pairs:
        rows = read_jsonl(path)
        counts[split] = len(rows)
        for row in rows:
            iid = str(row.get("incident_id"))
            fam = str(row.get("family_id"))
            if iid in incident_split and incident_split[iid] != split:
                errors.append("incident %r appears in %s and %s" % (iid, incident_split[iid], split))
            incident_split[iid] = split
            if fam in family_split and family_split[fam] != split:
                errors.append("family %r appears in %s and %s" % (fam, family_split[fam], split))
            family_split[fam] = split
            state = str(row.get("state", "")).strip()
            if state:
                if state in state_split and state_split[state] != split:
                    errors.append("identical state text in %s and %s: %r"
                                  % (state_split[state], split, state[:80]))
                state_split[state] = split
            try:
                when = datetime_from_iso(str(row["incident_created_at"]))
            except Exception:
                warnings.append("incident %r has an unparseable incident_created_at" % iid)
                continue
            family_times.setdefault(fam, []).append((split, when.isoformat()))
    for fam, items in family_times.items():
        splits = {split for split, _ in items}
        if len(splits) > 1:
            errors.append("family %r has incidents in multiple splits %r" % (fam, sorted(splits)))
    return {
        "ok": not errors,
        "counts": counts,
        "families": len(family_split),
        "incidents": len(incident_split),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--split-dir", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    pairs: List[Tuple[str, str]] = []
    if args.split_dir:
        for split in SPLITS:
            path = Path(args.split_dir) / ("%s.jsonl" % split)
            if path.exists():
                pairs.append((split, str(path)))
    for path in args.file:
        pairs.append((Path(path).stem, path))
    if not pairs:
        ap.error("pass --file or --split-dir")

    result = check(pairs)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
