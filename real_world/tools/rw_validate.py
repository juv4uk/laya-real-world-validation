"""Validate incident JSONL files, including family leakage and split exclusivity.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_validate.py \
        --file real_world/fixtures/demo_incidents.jsonl

For real data:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_validate.py \
        --file real_world/intake.jsonl --real-only
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import (  # noqa: E402
    SchemaError,
    read_jsonl,
    validate_jsonl_file,
)

SPLIT_NAMES = ("train", "validation", "calibration", "locked_test")


def expand_files(values: Iterable[str]) -> List[str]:
    files: List[str] = []
    for value in values:
        p = Path(value)
        if p.is_dir():
            files.extend(str(x) for x in sorted(p.glob("*.jsonl")))
        else:
            files.append(str(p))
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", action="append", required=True, help="JSONL file or directory; repeatable")
    ap.add_argument("--real-only", action="store_true",
                    help="reject synthetic_fixture rows (use for real_world/train.jsonl etc.)")
    ap.add_argument("--require-adjudicated", action="store_true")
    ap.add_argument("--manifest", default=None,
                    help="verify a split manifest (family/state disjointness and hashes) in addition to rows")
    ap.add_argument("--summary-out", default=None)
    args = ap.parse_args()

    files = expand_files(args.file)
    if not files:
        print("no JSONL files found", file=sys.stderr)
        return 2

    summary: Dict[str, Any] = {"files": {}, "errors": [], "manifest": None}
    for path in files:
        try:
            summary["files"][path] = validate_jsonl_file(
                path,
                require_adjudicated=args.require_adjudicated,
                allow_fixtures=not args.real_only,
            )
        except SchemaError as exc:
            summary["errors"].extend("%s: %s" % (path, e) for e in exc.errors)

    if args.manifest:
        try:
            from rw_manifest import verify_manifest
            manifest_dir = Path(args.manifest).parent
            summary["manifest"] = verify_manifest(manifest_dir, manifest_path=args.manifest,
                                                  require_locked=True,
                                                  require_real=args.real_only)
        except Exception as exc:
            summary["errors"].extend(str(exc).splitlines())

    if args.summary_out:
        Path(args.summary_out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.summary_out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

    for path, info in summary["files"].items():
        print("%-60s rows=%d families=%d" % (path, info["rows"], info["families"]))
    if summary["errors"]:
        print("\nVALIDATION FAILED (%d error(s)):" % len(summary["errors"]), file=sys.stderr)
        for err in summary["errors"]:
            print("  - " + err, file=sys.stderr)
        return 1
    print("\nVALIDATION OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
