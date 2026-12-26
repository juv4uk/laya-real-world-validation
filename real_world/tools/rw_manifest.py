"""Create and verify the locked split manifest.

The manifest is the authority for which incident belongs to which split. It stores
per-file SHA-256 hashes, incident and family assignments, the split seed and the
protocol version. Once `locked` is true, verification refuses a changed locked split.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_manifest.py --create \
        --out-dir real_world/fixtures/split --source real_world/fixtures/demo_incidents.jsonl --allow-fixtures
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_manifest.py --verify \
        --out-dir real_world/fixtures/split
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import (  # noqa: E402
    PROTOCOL_VERSION,
    datetime_from_iso,
    read_jsonl,
    sha256_file,
    utcnow,
    write_json,
)

SPLIT_FILES = {
    "train": "train.jsonl",
    "validation": "validation.jsonl",
    "calibration": "calibration.jsonl",
    "locked_test": "locked_test.jsonl",
}
MANIFEST_NAME = "split_manifest.json"
SIDECAR_NAME = "split_manifest.sha256"
TEMPORAL_SPLIT_ORDER = ("train", "validation", "calibration", "locked_test")


def temporal_order_errors(
    rows_by_split: Mapping[str, List[Mapping[str, Any]]],
) -> List[str]:
    """Check that family earliest instants move forward across the four splits.

    Equal boundary instants are allowed: the registered seed may separate families
    whose earliest incident timestamps are identical.
    """
    errors: List[str] = []
    earliest_by_split: Dict[str, List[tuple[str, Any]]] = {}
    for split in TEMPORAL_SPLIT_ORDER:
        family_earliest: Dict[str, Any] = {}
        for row in rows_by_split.get(split, []):
            family = str(row.get("family_id", ""))
            try:
                instant = datetime_from_iso(str(row["incident_created_at"]))
            except (KeyError, TypeError, ValueError) as exc:
                errors.append(
                    "%s has an invalid incident_created_at for family %r: %s"
                    % (split, family, exc)
                )
                continue
            if family not in family_earliest or instant < family_earliest[family]:
                family_earliest[family] = instant
        earliest_by_split[split] = list(family_earliest.items())

    for previous, following in zip(TEMPORAL_SPLIT_ORDER, TEMPORAL_SPLIT_ORDER[1:]):
        previous_items = earliest_by_split[previous]
        following_items = earliest_by_split[following]
        if not previous_items or not following_items:
            continue
        latest_previous = max(instant for _, instant in previous_items)
        earliest_following = min(instant for _, instant in following_items)
        if latest_previous > earliest_following:
            errors.append(
                "family time order is reversed between %s and %s "
                "(latest previous=%s, earliest following=%s)"
                % (previous, following, latest_previous.isoformat(), earliest_following.isoformat())
            )
    return errors


def _split_from_filename(path: Path) -> Optional[str]:
    stem = path.stem
    if stem in SPLIT_FILES:
        return stem
    if stem == "locked_test":
        return "locked_test"
    return None


def build_manifest(out_dir: str | os.PathLike[str], source: Optional[str] = None,
                   seed: int = 42, protocol_version: str = PROTOCOL_VERSION,
                   locked: bool = True, require_real: bool = False) -> Dict[str, Any]:
    root = Path(out_dir)
    files: Dict[str, Dict[str, Any]] = {}
    incidents: List[Dict[str, Any]] = []
    family_splits: Dict[str, str] = {}
    state_by_split: Dict[str, Dict[str, str]] = {}
    rows_by_split: Dict[str, List[Mapping[str, Any]]] = {}
    origins: set[str] = set()
    for split, name in SPLIT_FILES.items():
        path = root / name
        if not path.exists():
            raise FileNotFoundError("missing split file %s" % path)
        rows = read_jsonl(path)
        rows_by_split[split] = rows
        if not rows:
            raise ValueError("split file %s is empty; refusing to lock an empty real split" % path)
        files[split] = {
            "path": name,
            "rows": len(rows),
            "sha256": sha256_file(path),
            "families": sorted({str(r["family_id"]) for r in rows}),
        }
        for row in rows:
            family = str(row["family_id"])
            if family in family_splits and family_splits[family] != split:
                raise ValueError("family %r appears in both %s and %s" % (family, family_splits[family], split))
            family_splits[family] = split
            state = str(row.get("state", "")).strip()
            if state:
                if state in state_by_split.get("__global__", {}):
                    raise ValueError("identical state text in multiple splits: %r" % state[:80])
                state_by_split.setdefault("__global__", {})[state] = split
            origins.add(str(row.get("record_origin")))
            incidents.append({
                "incident_id": row["incident_id"],
                "family_id": family,
                "incident_created_at": row["incident_created_at"],
                "split": split,
                "state_sha256": __import__("hashlib").sha256(state.encode("utf-8")).hexdigest(),
            })
    temporal_errors = temporal_order_errors(rows_by_split)
    if temporal_errors:
        raise ValueError("split family chronology is invalid:\\n  - " + "\\n  - ".join(temporal_errors))
    if require_real and origins != {"real_incident"}:
        raise ValueError("manifest contains non-real record origins: %r" % sorted(origins))
    incidents.sort(
        key=lambda r: (datetime_from_iso(str(r["incident_created_at"])), r["incident_id"])
    )
    manifest = {
        "manifest_version": "1.0",
        "protocol_version": protocol_version,
        "created_at": utcnow(),
        "seed": int(seed),
        "source": str(source) if source else None,
        "source_sha256": sha256_file(source) if source else None,
        "split_policy": "whole_family_time_ordered",
        "bootstrap_unit": "family_id",
        "record_origins": sorted(origins),
        "files": files,
        "family_splits": dict(sorted(family_splits.items())),
        "incidents": incidents,
        "locked": bool(locked),
        "locked_at": utcnow() if locked else None,
    }
    return manifest


def write_manifest(out_dir: str | os.PathLike[str], manifest: Mapping[str, Any]) -> Path:
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / MANIFEST_NAME
    write_json(path, manifest)
    sidecar = root / SIDECAR_NAME
    digest = sha256_file(path)
    sidecar.write_text("%s  %s\n" % (digest, MANIFEST_NAME), encoding="utf-8")
    return path


def verify_manifest(out_dir: str | os.PathLike[str],
                    manifest_path: Optional[str] = None,
                    require_locked: bool = True,
                    require_real: bool = False) -> Dict[str, Any]:
    root = Path(out_dir)
    path = Path(manifest_path) if manifest_path else root / MANIFEST_NAME
    if not path.exists():
        raise FileNotFoundError("manifest not found: %s" % path)
    with open(path, encoding="utf-8") as f:
        manifest = json.load(f)
    errors: List[str] = []
    if require_locked and not manifest.get("locked"):
        errors.append("manifest is not locked")
    if manifest.get("protocol_version") != PROTOCOL_VERSION:
        errors.append("protocol_version is %r, expected %r"
                      % (manifest.get("protocol_version"), PROTOCOL_VERSION))
    sidecar = path.with_name(SIDECAR_NAME)
    if not sidecar.exists():
        errors.append("manifest SHA-256 sidecar is missing")
    else:
        sidecar_fields = sidecar.read_text(encoding="utf-8").split()
        if len(sidecar_fields) < 1:
            errors.append("manifest SHA-256 sidecar is empty")
        else:
            expected = sidecar_fields[0]
            actual = sha256_file(path)
            if expected != actual:
                errors.append("manifest SHA-256 changed: sidecar=%s actual=%s" % (expected, actual))
    files = manifest.get("files", {})
    seen_family: Dict[str, str] = {}
    seen_state: Dict[str, str] = {}
    incident_ids: set[str] = set()
    rows_by_split: Dict[str, List[Mapping[str, Any]]] = {}
    for split, name in SPLIT_FILES.items():
        info = files.get(split)
        if not info:
            errors.append("manifest has no entry for split %r" % split)
            continue
        p = root / name
        if not p.exists():
            errors.append("missing split file %s" % p)
            continue
        actual_hash = sha256_file(p)
        if info.get("sha256") != actual_hash:
            errors.append("%s changed: manifest=%s actual=%s"
                          % (p, info.get("sha256"), actual_hash))
        rows = read_jsonl(p)
        rows_by_split[split] = rows
        if len(rows) != info.get("rows"):
            errors.append("%s row count %d != manifest %r" % (p, len(rows), info.get("rows")))
        origins = {str(r.get("record_origin")) for r in rows}
        if require_real and origins != {"real_incident"}:
            errors.append("%s contains non-real origins %r" % (p, sorted(origins)))
        for row in rows:
            iid = str(row["incident_id"])
            fam = str(row["family_id"])
            if iid in incident_ids:
                errors.append("duplicate incident_id %r" % iid)
            incident_ids.add(iid)
            if fam in seen_family and seen_family[fam] != split:
                errors.append("family %r occurs in %s and %s" % (fam, seen_family[fam], split))
            seen_family[fam] = split
            state = str(row.get("state", "")).strip()
            if state:
                if state in seen_state and seen_state[state] != split:
                    errors.append("state text occurs in multiple splits: %r" % state[:80])
                seen_state[state] = split
    errors.extend(temporal_order_errors(rows_by_split))
    # The manifest's own incident list must agree with the files.
    listed = {(str(r["incident_id"]), str(r["split"])) for r in manifest.get("incidents", [])}
    actual = set()
    for split, name in SPLIT_FILES.items():
        for row in read_jsonl(root / name):
            actual.add((str(row["incident_id"]), split))
    if listed != actual:
        errors.append("manifest incident list does not match split files")
    out = {
        "ok": not errors,
        "manifest": str(path),
        "manifest_sha256": sha256_file(path),
        "protocol_version": manifest.get("protocol_version"),
        "locked": bool(manifest.get("locked")),
        "files": {k: v.get("sha256") for k, v in files.items()},
        "errors": errors,
    }
    if errors:
        raise ValueError("manifest verification failed:\n  - " + "\n  - ".join(errors))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--create", action="store_true")
    mode.add_argument("--verify", action="store_true")
    ap.add_argument("--out-dir", default=str(Path("real_world") / "fixtures" / "split"))
    ap.add_argument("--source", default=None)
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--protocol-version", default=PROTOCOL_VERSION)
    ap.add_argument("--allow-fixtures", action="store_true")
    ap.add_argument("--require-real", action="store_true")
    args = ap.parse_args()

    if args.create:
        manifest = build_manifest(args.out_dir, source=args.source, seed=args.seed,
                                  protocol_version=args.protocol_version, locked=True,
                                  require_real=args.require_real)
        path = write_manifest(args.out_dir, manifest)
        print("wrote", path, "sha256", sha256_file(path))
        return 0

    info = verify_manifest(args.out_dir, manifest_path=args.manifest,
                           require_locked=True, require_real=args.require_real)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
