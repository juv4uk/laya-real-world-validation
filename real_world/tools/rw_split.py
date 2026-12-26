"""Split adjudicated incidents into train / validation / calibration / locked test.

Split units are whole `family_id` clusters. Families are ordered by their earliest
`incident_created_at`; the latest families become the locked test, then calibration,
then validation, and the rest train. That keeps a temporal holdout as well as a
family holdout. No family or exact state text may cross splits.

The script writes pure incident JSONL rows; the split assignment lives in the
manifest, so it does not need a field that is absent from the incident schema.

Usage (fixture):
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_split.py \
        --source real_world/fixtures/demo_incidents.jsonl \
        --out-dir real_world/fixtures/split --allow-fixtures --allow-unresolved --force

Usage (real, after intake):
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_split.py \
        --source real_world/intake.jsonl --out-dir real_world --require-real
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import (  # noqa: E402
    PROTOCOL_VERSION,
    SchemaError,
    datetime_from_iso,
    read_jsonl,
    validate_record,
    write_jsonl,
)
from rw_manifest import MANIFEST_NAME, build_manifest, write_manifest  # noqa: E402


def _family_earliest(rows: List[Mapping[str, Any]]):
    """Return the family's earliest absolute instant, normalized to UTC."""
    return min(datetime_from_iso(str(r["incident_created_at"])) for r in rows)


def allocate(families: List[str], test_frac: float, cal_frac: float, val_frac: float) -> Dict[str, List[str]]:
    n = len(families)
    if n < 4:
        raise ValueError("need at least four adjudicated families, got %d" % n)
    test_n = max(1, int(round(n * test_frac)))
    cal_n = max(1, int(round(n * cal_frac)))
    val_n = max(1, int(round(n * val_frac)))
    while test_n + cal_n + val_n >= n:
        if val_n > 1:
            val_n -= 1
        elif cal_n > 1:
            cal_n -= 1
        elif test_n > 1:
            test_n -= 1
        else:
            raise ValueError("not enough families to keep a non-empty train split")
    train_n = n - test_n - cal_n - val_n
    return {
        "train": families[:train_n],
        "validation": families[train_n:train_n + val_n],
        "calibration": families[train_n + val_n:train_n + val_n + cal_n],
        "locked_test": families[train_n + val_n + cal_n:],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", required=True)
    ap.add_argument("--out-dir", default="real_world")
    ap.add_argument("--test-frac", type=float, default=0.30)
    ap.add_argument("--calibration-frac", type=float, default=0.20)
    ap.add_argument("--validation-frac", type=float, default=0.20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--protocol-version", default=PROTOCOL_VERSION)
    ap.add_argument("--allow-fixtures", action="store_true")
    ap.add_argument("--require-real", action="store_true")
    ap.add_argument("--allow-unresolved", action="store_true",
                    help="write pending/disagreement rows to unresolved.jsonl instead of failing")
    ap.add_argument("--force", action="store_true",
                    help="overwrite an existing locked manifest; do this only for a new protocol version")
    args = ap.parse_args()

    out = Path(args.out_dir)
    manifest_path = out / MANIFEST_NAME
    if manifest_path.exists() and not args.force:
        raise SystemExit("refusing to overwrite locked manifest %s; use --force only for a new protocol version"
                         % manifest_path)

    rows = read_jsonl(args.source)
    if not rows:
        raise SystemExit("source %s has no rows" % args.source)
    errors: List[str] = []
    adjudicated: List[Mapping[str, Any]] = []
    unresolved: List[Mapping[str, Any]] = []
    excluded: List[Mapping[str, Any]] = []
    for i, row in enumerate(rows, 1):
        errs = validate_record(row)
        errors.extend("%s:%d: %s" % (args.source, i, e) for e in errs)
        if errs:
            continue
        origin = row.get("record_origin")
        if args.require_real and origin != "real_incident":
            errors.append("%s:%d: record_origin is %r, expected real_incident" % (args.source, i, origin))
        if origin != "real_incident" and not args.allow_fixtures:
            errors.append("%s:%d: synthetic fixture row requires --allow-fixtures" % (args.source, i))
        if row["status"] == "adjudicated":
            adjudicated.append(row)
        elif row["status"] == "excluded":
            excluded.append(row)
        else:
            unresolved.append(row)
    if errors:
        raise SystemExit("source validation failed:\n  - " + "\n  - ".join(errors))
    if unresolved and not args.allow_unresolved:
        raise SystemExit("%d unresolved row(s); adjudicate them or pass --allow-unresolved" % len(unresolved))

    by_family: Dict[str, List[Mapping[str, Any]]] = {}
    for row in adjudicated:
        by_family.setdefault(str(row["family_id"]), []).append(row)
    # Compare normalized UTC instants, not timestamp strings with arbitrary offsets.
    # The registered seed is used only to order families with identical earliest times.
    same_time: Dict[str, List[str]] = {}
    for family, family_rows in by_family.items():
        instant = datetime_from_iso(_family_earliest(family_rows)).isoformat()
        same_time.setdefault(instant, []).append(family)
    rng = random.Random(args.seed)
    ordered: List[str] = []
    for instant in sorted(same_time):
        tied = sorted(same_time[instant])
        rng.shuffle(tied)
        ordered.extend(tied)
    assignment = allocate(ordered, args.test_frac, args.calibration_frac, args.validation_frac)

    out.mkdir(parents=True, exist_ok=True)
    for split, fams in assignment.items():
        selected = [row for fam in fams for row in by_family[fam]]
        selected.sort(key=lambda r: (r["incident_created_at"], r["incident_id"]))
        write_jsonl(out / ("%s.jsonl" % split), selected)
        print("%-12s families=%d rows=%d" % (split, len(fams), len(selected)))
        for fam in fams:
            print("  %-24s %s" % (fam, _family_earliest(by_family[fam])))
    if excluded:
        write_jsonl(out / "excluded.jsonl", excluded)
        print("excluded     rows=%d" % len(excluded))
    if unresolved:
        write_jsonl(out / "unresolved.jsonl", unresolved)
        print("unresolved   rows=%d" % len(unresolved))

    manifest = build_manifest(out, source=args.source, seed=args.seed,
                              protocol_version=args.protocol_version, locked=True,
                              require_real=args.require_real)
    write_manifest(out, manifest)
    print("locked manifest:", out / MANIFEST_NAME)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
