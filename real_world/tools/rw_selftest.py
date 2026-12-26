"""End-to-end self-test of the real-world validation scaffold on fixture data only.

This exercises every script: fixture generation, schema/redaction validation, splitting,
manifest locking/verification, agreement, calibration, abstention, cost, comparison and
gate evaluation. It asserts mechanics, never model quality.

It must leave the real split files untouched. All outputs go under
``real_world/fixtures/``.

Run:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_selftest.py
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import yaml
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
FIX = ROOT / "real_world" / "fixtures"
SPLIT = FIX / "split"
PRED = FIX / "predictions"
CAL = FIX / "calibration"
REPORTS = FIX / "reports"
TOOLS = ROOT / "real_world" / "tools"

sys.path.insert(0, str(TOOLS))
from rw_common import datetime_from_iso, read_jsonl, sha256_file, write_jsonl  # noqa: E402
from rw_manifest import (  # noqa: E402
    build_manifest,
    temporal_order_errors,
    verify_manifest,
    write_manifest,
)
from rw_split import _family_earliest  # noqa: E402

PROFILES = ("multilingual", "laya-uk-tech-v1")


def run(args: List[str], allow_codes: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    proc = subprocess.run([PY] + args, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode not in allow_codes:
        raise AssertionError("command failed (%d): %s\nSTDOUT:\n%s\nSTDERR:\n%s"
                             % (proc.returncode, " ".join(args), proc.stdout, proc.stderr))
    return proc


def read(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def temporal_order_selftest() -> None:
    """Exercise UTC ordering and fail-closed manifest checks using fixtures only."""
    mixed_offsets = [
        {"incident_created_at": "2026-02-01T00:30:00+02:00"},
        {"incident_created_at": "2026-01-31T23:00:00Z"},
    ]
    earliest = _family_earliest(mixed_offsets)
    expected = datetime_from_iso("2026-02-01T00:30:00+02:00")
    assert earliest == expected, (earliest, expected)
    assert earliest < datetime_from_iso("2026-01-31T23:00:00Z")

    valid = {
        "train": [{"family_id": "train-family", "incident_created_at": "2026-01-01T00:00:00Z"}],
        "validation": [{"family_id": "validation-family", "incident_created_at": "2026-02-01T00:00:00Z"}],
        "calibration": [{"family_id": "calibration-family", "incident_created_at": "2026-03-01T00:00:00Z"}],
        "locked_test": [{"family_id": "test-family", "incident_created_at": "2026-04-01T00:00:00Z"}],
    }
    assert temporal_order_errors(valid) == []

    # Equal absolute instants at split boundaries are deliberately accepted.
    # The written UTC offsets differ, but all four records denote a boundary
    # at which the registered seed may have separated otherwise tied families.
    equal_boundaries = {
        "train": [
            {"family_id": "train-equal", "incident_created_at": "2026-01-01T00:00:00Z"}
        ],
        "validation": [
            {"family_id": "validation-equal", "incident_created_at": "2026-01-01T02:00:00+02:00"}
        ],
        "calibration": [
            {"family_id": "calibration-equal", "incident_created_at": "2026-01-02T00:00:00Z"}
        ],
        "locked_test": [
            {"family_id": "locked-equal", "incident_created_at": "2026-01-02T02:00:00+02:00"}
        ],
    }
    assert temporal_order_errors(equal_boundaries) == []

    # Specifically exercise calibration -> locked_test with different offsets:
    # calibration is 22:30Z and locked_test is 23:00Z, despite the written
    # local date/time appearing to move backwards.
    calibration_to_locked_offset = {
        "train": [
            {"family_id": "train-offset", "incident_created_at": "2026-01-01T00:00:00Z"}
        ],
        "validation": [
            {"family_id": "validation-offset", "incident_created_at": "2026-01-02T00:00:00Z"}
        ],
        "calibration": [
            {"family_id": "calibration-offset", "incident_created_at": "2026-02-01T00:30:00+02:00"}
        ],
        "locked_test": [
            {"family_id": "locked-offset", "incident_created_at": "2026-01-31T23:00:00Z"}
        ],
    }
    assert temporal_order_errors(calibration_to_locked_offset) == []

    # Reverse only that final pair by 30 minutes in absolute time. A parser
    # that compares local wall-clock spellings instead of UTC instants misses it.
    reversed_calibration_to_locked_offset = {
        **calibration_to_locked_offset,
        "calibration": [
            {"family_id": "calibration-reversed", "incident_created_at": "2026-01-31T23:00:00Z"}
        ],
        "locked_test": [
            {"family_id": "locked-reversed", "incident_created_at": "2026-02-01T00:30:00+02:00"}
        ],
    }
    assert any(
        "family time order" in error and "calibration and locked_test" in error
        for error in temporal_order_errors(reversed_calibration_to_locked_offset)
    )

    reversed_order = {
        **valid,
        "train": [{"family_id": "late-train", "incident_created_at": "2026-04-02T00:00:00Z"}],
        "validation": [{"family_id": "early-validation", "incident_created_at": "2026-04-02T01:00:00+02:00"}],
    }
    assert any("family time order" in error for error in temporal_order_errors(reversed_order))

    # Rebuild a fully self-consistent synthetic manifest for deliberately inverted
    # train/locked-test families. The verifier must reject it even with fresh hashes.
    with tempfile.TemporaryDirectory(prefix="temporal-order-", dir=str(FIX)) as temporary:
        bad_dir = Path(temporary) / "reversed"
        shutil.copytree(SPLIT, bad_dir)
        split_rows = {
            split: read_jsonl(bad_dir / (split + ".jsonl"))
            for split in ("train", "validation", "calibration", "locked_test")
        }
        train_families: Dict[str, List[Dict[str, Any]]] = {}
        locked_families: Dict[str, List[Dict[str, Any]]] = {}
        for row in split_rows["train"]:
            train_families.setdefault(str(row["family_id"]), []).append(row)
        for row in split_rows["locked_test"]:
            locked_families.setdefault(str(row["family_id"]), []).append(row)
        earliest_train = min(train_families, key=lambda name: _family_earliest(train_families[name]))
        latest_test = max(locked_families, key=lambda name: _family_earliest(locked_families[name]))

        split_rows["train"] = (
            [row for row in split_rows["train"] if str(row["family_id"]) != earliest_train]
            + locked_families[latest_test]
        )
        split_rows["locked_test"] = (
            [row for row in split_rows["locked_test"] if str(row["family_id"]) != latest_test]
            + train_families[earliest_train]
        )
        for split, rows in split_rows.items():
            rows.sort(key=lambda row: (datetime_from_iso(str(row["incident_created_at"])),
                                       str(row["incident_id"])))
            write_jsonl(bad_dir / (split + ".jsonl"), rows)

        forged = read(bad_dir / "split_manifest.json")
        files: Dict[str, Dict[str, Any]] = {}
        family_splits: Dict[str, str] = {}
        incidents: List[Dict[str, Any]] = []
        for split, rows in split_rows.items():
            name = split + ".jsonl"
            files[split] = {
                "path": name,
                "rows": len(rows),
                "sha256": sha256_file(bad_dir / name),
                "families": sorted({str(row["family_id"]) for row in rows}),
            }
            for row in rows:
                family = str(row["family_id"])
                family_splits[family] = split
                state = str(row.get("state", "")).strip()
                incidents.append({
                    "incident_id": row["incident_id"],
                    "family_id": family,
                    "incident_created_at": row["incident_created_at"],
                    "split": split,
                    "state_sha256": hashlib.sha256(state.encode("utf-8")).hexdigest(),
                })
        forged["files"] = files
        forged["family_splits"] = dict(sorted(family_splits.items()))
        forged["incidents"] = sorted(
            incidents,
            key=lambda row: (datetime_from_iso(str(row["incident_created_at"])), row["incident_id"]),
        )
        write_manifest(bad_dir, forged)

        try:
            verify_manifest(bad_dir, require_locked=True, require_real=False)
        except ValueError as exc:
            assert "family time order" in str(exc), str(exc)
        else:
            raise AssertionError("manifest verifier accepted reversed synthetic family times")

        try:
            build_manifest(bad_dir, seed=int(forged.get("seed", 42)),
                           protocol_version=str(forged.get("protocol_version", "rwv-1.0.0")))
        except ValueError as exc:
            assert "family time order" in str(exc), str(exc)
        else:
            raise AssertionError("manifest builder accepted reversed synthetic family times")


def main() -> int:
    # Preserve any real local incident splits byte-for-byte. They may legitimately
    # exist and contain data; self-test must not require them to be empty.
    real_split_names = ("train.jsonl", "validation.jsonl", "calibration.jsonl", "locked_test.jsonl")
    real_split_snapshot = {}
    for name in real_split_names:
        path = ROOT / "real_world" / name
        real_split_snapshot[name] = (
            hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        )

    for d in (SPLIT, PRED, CAL, REPORTS):
        d.mkdir(parents=True, exist_ok=True)

    print("[1/9] fixtures + schema validation")
    run([str(FIX / "generate_fixtures.py")])
    run([str(TOOLS / "rw_validate.py"), "--file", str(FIX / "demo_incidents.jsonl")])

    print("[2/9] split + manifest lock + verify")
    # Refuse to run against an existing lock without --force; fixtures are disposable.
    run([str(TOOLS / "rw_split.py"), "--source", str(FIX / "demo_incidents.jsonl"),
         "--out-dir", str(SPLIT), "--allow-fixtures", "--allow-unresolved", "--force"])
    manifest_check = run([str(TOOLS / "rw_manifest.py"), "--verify", "--out-dir", str(SPLIT)])
    info = json.loads(manifest_check.stdout)
    assert info["ok"] is True, info
    run([str(TOOLS / "rw_leakage.py"), "--split-dir", str(SPLIT),
         "--json-out", str(FIX / "leakage.json")])
    assert read(FIX / "leakage.json")["ok"] is True
    for split in ("train", "validation", "calibration", "locked_test"):
        run([str(TOOLS / "rw_validate.py"), "--file", str(SPLIT / ("%s.jsonl" % split)),
             "--require-adjudicated"])
    temporal_order_selftest()
    print("UTC family ordering and forged-manifest rejection: PASS")

    print("[3/9] agreement")
    agreement = run([str(TOOLS / "rw_agreement.py"), "--file",
                     str(FIX / "demo_incidents.jsonl"), "--json-out", str(FIX / "agreement.json")])
    ag = read(FIX / "agreement.json")
    assert ag["pairwise_cohen_kappa"]["failure"]["n_pairs"] >= 1
    assert ag["status_counts"]["disagreement"] >= 1

    print("[4/9] fixture predictions")
    run([str(FIX / "generate_fixture_predictions.py")])

    print("[5/9] calibration fit/apply on calibration split")
    for profile in PROFILES:
        run([str(TOOLS / "rw_calibration.py"), "fit",
             "--predictions", str(PRED / ("%s.calibration.jsonl" % profile)),
             "--out", str(CAL / ("%s.calibration_profile.json" % profile))])
        for split in ("calibration", "locked_test"):
            run([str(TOOLS / "rw_calibration.py"), "apply",
                 "--predictions", str(PRED / ("%s.%s.jsonl" % (profile, split))),
                 "--profile", str(CAL / ("%s.calibration_profile.json" % profile)),
                 "--out", str(PRED / ("%s.%s.calibrated.jsonl" % (profile, split))),
                 "--report", str(REPORTS / ("%s.%s.calibration.json" % (profile, split)))])
        rep = read(REPORTS / ("%s.locked_test.calibration.json" % profile))
        for task in ("domain", "failure"):
            assert "ece" in rep["tasks"][task]["raw"]
            assert "ece" in rep["tasks"][task]["calibrated"]
            assert "delta_calibrated_minus_raw" in rep["tasks"][task]["bootstrap"]["ece"]

    print("[6/9] abstention fit/apply")
    for profile in PROFILES:
        run([str(TOOLS / "rw_abstain.py"), "fit",
             "--predictions", str(PRED / ("%s.calibration.calibrated.jsonl" % profile)),
             "--target-error", "0.10", "--min-coverage", "0.40",
             "--out", str(CAL / ("%s.abstention.json" % profile))])
        run([str(TOOLS / "rw_abstain.py"), "apply",
             "--predictions", str(PRED / ("%s.locked_test.calibrated.jsonl" % profile)),
             "--policy", str(CAL / ("%s.abstention.json" % profile)),
             "--report", str(REPORTS / ("%s.locked_test.abstention.json" % profile))])
        policy = read(CAL / ("%s.abstention.json" % profile))
        assert set(policy["risk_tables"]) == {"domain", "failure"}
        assert set(policy["thresholds"]) == {"domain", "failure"}
        assert policy["target_error"] == 0.10 and policy["min_coverage"] == 0.40

    print("[7/9] cost-sensitive metrics")
    for profile in PROFILES:
        run([str(TOOLS / "rw_cost.py"),
             "--predictions", str(PRED / ("%s.locked_test.calibrated.jsonl" % profile)),
             "--policy", str(CAL / ("%s.abstention.json" % profile)),
             "--costs", str(ROOT / "validation" / "cost_matrix.yaml"),
             "--report", str(REPORTS / ("%s.locked_test.cost.json" % profile))])
        cost = read(REPORTS / ("%s.locked_test.cost.json" % profile))
        for task in ("domain", "failure"):
            assert "cost_per_incident" in cost["tasks"][task]
            assert "missed_critical_errors" in cost["tasks"][task]

    print("[8/9] paired family bootstrap comparison")
    run([str(TOOLS / "rw_compare.py"),
         "--base", str(PRED / "multilingual.locked_test.calibrated.jsonl"),
         "--fine", str(PRED / "laya-uk-tech-v1.locked_test.calibrated.jsonl"),
         "--base-policy", str(CAL / "multilingual.abstention.json"),
         "--fine-policy", str(CAL / "laya-uk-tech-v1.abstention.json"),
         "--costs", str(ROOT / "validation" / "cost_matrix.yaml"),
         "--report", str(REPORTS / "compare.locked_test.json")])
    compare = read(REPORTS / "compare.locked_test.json")
    for task in ("domain", "failure"):
        for metric in ("accuracy", "macro_f1", "ece"):
            block = compare["tasks"][task]["all"][metric]
            assert block["ci_low"] <= block["ci_high"]
    assert "cost" in compare

    print("[9/9] gate evaluation (fixture legacy delta is deliberately bad)")
    # Bind the fixture gate copy to this disposable fixture manifest; never edit the
    # production preregistration file from an infrastructure self-test.
    gates_config = yaml.safe_load((ROOT / "validation" / "preregistered_gates.yaml").read_text(encoding="utf-8"))
    import hashlib
    manifest_bytes = (SPLIT / "split_manifest.json").read_bytes()
    gates_config["preregistration"]["locked_manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    fixture_gates = FIX / "preregistered_gates.fixture.yaml"
    fixture_gates.write_text(yaml.safe_dump(gates_config, allow_unicode=True, sort_keys=False), encoding="utf-8")
    legacy = REPORTS / "legacy.fixture.json"
    legacy.write_text(json.dumps({
        "source": "fixture-only",
        "fixture": True,
        "accuracy_delta": -0.09,
        "note": "Synthetic legacy delta used only to prove the gate can fail.",
    }, indent=2), encoding="utf-8")
    gates = run([str(TOOLS / "rw_gates.py"),
                 "--gates", str(fixture_gates),
                 "--compare", str(REPORTS / "compare.locked_test.json"),
                 "--base-cost", str(REPORTS / "multilingual.locked_test.cost.json"),
                 "--fine-cost", str(REPORTS / "laya-uk-tech-v1.locked_test.cost.json"),
                 "--base-abstention", str(REPORTS / "multilingual.locked_test.abstention.json"),
                 "--fine-abstention", str(REPORTS / "laya-uk-tech-v1.locked_test.abstention.json"),
                 "--legacy", str(legacy),
                 "--manifest", str(SPLIT / "split_manifest.json"), "--fixture-mode",
                 "--report", str(REPORTS / "gates.fixture.json")],
                allow_codes=(0, 1))
    result = read(REPORTS / "gates.fixture.json")
    assert len(result["gates"]) == 7
    legacy_gate = next(g for g in result["gates"] if g["id"] == "legacy_degradation")
    assert legacy_gate["status"] == "fail", legacy_gate
    assert result["overall_status"] in {"fail", "incomplete"}

    # Existing real splits must remain byte-identical; absent files must stay absent.
    for name in real_split_names:
        real = ROOT / "real_world" / name
        actual = hashlib.sha256(real.read_bytes()).hexdigest() if real.exists() else None
        assert actual == real_split_snapshot[name], "self-test modified real split %s" % real

    print("\nSELFTEST PASS: all tools wired; results are fixture-only, not model quality.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
