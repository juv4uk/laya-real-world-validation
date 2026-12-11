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
import subprocess
import sys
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
