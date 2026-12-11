"""Evaluate the pre-registered gates against the recorded reports.

This script never fits anything. It reads the compare/cost/abstention/legacy reports,
checks the frozen thresholds from ``validation/preregistered_gates.yaml`` and returns
``pass`` / ``fail`` / ``not_evaluated`` per gate plus an overall status.

Usage:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_gates.py \
        --gates validation/preregistered_gates.yaml \
        --compare real_world/reports/compare.locked_test.json \
        --base-cost real_world/reports/multilingual.locked_test.cost.json \
        --fine-cost real_world/reports/laya-uk-tech-v1.locked_test.cost.json \
        --base-abstention real_world/reports/multilingual.locked_test.abstention.json \
        --fine-abstention real_world/reports/laya-uk-tech-v1.locked_test.abstention.json \
        --legacy real_world/reports/legacy.locked_test.json \
        --manifest real_world/split_manifest.json \
        --report real_world/reports/gates.locked_test.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rw_common import PROTOCOL_VERSION, load_yaml, sha256_file, write_json  # noqa: E402
from rw_manifest import verify_manifest  # noqa: E402

TASKS = ("domain", "failure")


def _load(path: Optional[str]) -> Optional[Dict[str, Any]]:
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _result(gate_id: str, status: str, detail: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": gate_id, "status": status, "detail": detail}


def check_failure_macro_f1(compare: Mapping[str, Any]) -> Dict[str, Any]:
    m = compare["tasks"]["failure"]["all"]["macro_f1"]
    ok = float(m["ci_low"]) > 0.0
    return _result("failure_macro_f1_positive", "pass" if ok else "fail", {
        "delta": m["delta"], "ci_low": m["ci_low"], "ci_high": m["ci_high"],
        "rule": "ci_low > 0.0",
    })


def check_domain_non_inferiority(compare: Mapping[str, Any]) -> Dict[str, Any]:
    m = compare["tasks"]["domain"]["all"]["macro_f1"]
    ok = float(m["ci_low"]) >= -0.02
    return _result("domain_non_inferiority", "pass" if ok else "fail", {
        "delta": m["delta"], "ci_low": m["ci_low"], "ci_high": m["ci_high"],
        "margin": -0.02, "rule": "ci_low >= -0.02",
    })


def check_english(compare: Mapping[str, Any]) -> Dict[str, Any]:
    details = {}
    ok = True
    measured = False
    for task in TASKS:
        en = compare["tasks"][task]["english"]
        if "accuracy" not in en:
            details[task] = {"status": "no_english_rows"}
            ok = False
            continue
        measured = True
        point = float(en["accuracy"]["delta"])
        details[task] = {
            "n": en["n"], "delta": point,
            "ci_low": en["accuracy"]["ci_low"], "ci_high": en["accuracy"]["ci_high"],
            "rule": "point >= -0.03",
            "ok": point >= -0.03,
        }
        ok = ok and details[task]["ok"]
    status = "not_evaluated" if not measured else ("pass" if ok else "fail")
    return _result("english_degradation", status, details)


def check_legacy(legacy: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if not legacy:
        return _result("legacy_degradation", "not_evaluated", {"reason": "no legacy report supplied"})
    delta = legacy.get("accuracy_delta")
    if delta is None:
        return _result("legacy_degradation", "not_evaluated",
                       {"reason": "legacy report has no accuracy_delta"})
    ok = float(delta) >= -0.02
    return _result("legacy_degradation", "pass" if ok else "fail", {
        "accuracy_delta": delta, "rule": "point >= -0.02",
        "source": legacy.get("source"),
    })


def check_ece(compare: Mapping[str, Any]) -> Dict[str, Any]:
    details = {}
    ok = True
    for task in TASKS:
        m = compare["tasks"][task]["all"]["ece"]
        task_ok = float(m["ci_high"]) <= 0.02
        details[task] = {
            "delta": m["delta"], "ci_low": m["ci_low"], "ci_high": m["ci_high"],
            "rule": "ci_high <= 0.02", "ok": task_ok,
        }
        ok = ok and task_ok
    return _result("ece_no_worse_after_calibration", "pass" if ok else "fail", details)


def check_confident_errors(base_cost: Optional[Mapping[str, Any]],
                           fine_cost: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if not base_cost or not fine_cost:
        return _result("confident_error_gate", "not_evaluated",
                       {"reason": "cost reports missing"})
    details = {}
    ok = True
    for task in TASKS:
        b = base_cost["tasks"][task]["confident_error_rate"]
        f = fine_cost["tasks"][task]["confident_error_rate"]
        task_ok = float(f) <= float(b) and float(f) <= 0.05
        details[task] = {
            "base_rate": b, "fine_rate": f,
            "rules": ["fine <= base", "fine <= 0.05"], "ok": task_ok,
        }
        ok = ok and task_ok
    return _result("confident_error_gate", "pass" if ok else "fail", details)


def check_abstention(gates: Mapping[str, Any], base_abstention: Optional[Mapping[str, Any]],
                     fine_abstention: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    gate = next(g for g in gates["gates"] if g["id"] == "abstention_contract")
    target = float(gate["target_error"])
    min_cov = float(gate["min_coverage"])
    if not base_abstention or not fine_abstention:
        return _result("abstention_contract", "not_evaluated",
                       {"reason": "abstention reports missing",
                        "target_error": target, "min_coverage": min_cov})
    details = {}
    ok = True
    for name, report in (("base", base_abstention), ("fine", fine_abstention)):
        policy = report.get("policy", {})
        if abs(float(policy.get("target_error", -1)) - target) > 1e-9 or \
                abs(float(policy.get("min_coverage", -1)) - min_cov) > 1e-9:
            details[name] = {"error": "policy target_error/min_coverage disagree with preregistration",
                             "policy": policy}
            ok = False
            continue
        details[name] = {}
        for task in TASKS:
            m = report["tasks"][task]
            task_ok = float(m["selective_risk"]) <= target and float(m["coverage"]) >= min_cov
            details[name][task] = {
                "selective_risk": m["selective_risk"], "coverage": m["coverage"],
                "accepted_errors": m["accepted_errors"],
                "rule": "risk <= target_error and coverage >= min_coverage",
                "ok": task_ok,
            }
            ok = ok and task_ok
    return _result("abstention_contract", "pass" if ok else "fail",
                   {"target_error": target, "min_coverage": min_cov, **details})


def evaluate_gates(gates: Mapping[str, Any], **reports: Any) -> Dict[str, Any]:
    checks = [
        check_failure_macro_f1(reports["compare"]),
        check_domain_non_inferiority(reports["compare"]),
        check_english(reports["compare"]),
        check_legacy(reports.get("legacy")),
        check_ece(reports["compare"]),
        check_confident_errors(reports.get("base_cost"), reports.get("fine_cost")),
        check_abstention(gates, reports.get("base_abstention"), reports.get("fine_abstention")),
    ]
    statuses = [c["status"] for c in checks]
    if all(s == "pass" for s in statuses):
        overall = "pass"
    elif any(s == "fail" for s in statuses):
        overall = "fail"
    else:
        overall = "incomplete"
    return {
        "protocol_version": gates["preregistration"]["protocol_version"],
        "overall_status": overall,
        "n_pass": statuses.count("pass"),
        "n_fail": statuses.count("fail"),
        "n_not_evaluated": statuses.count("not_evaluated"),
        "gates": checks,
        "note": "This evaluates recorded reports; it never fits or re-tunes anything.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gates", default="validation/preregistered_gates.yaml")
    ap.add_argument("--compare", required=True)
    ap.add_argument("--base-cost", default=None)
    ap.add_argument("--fine-cost", default=None)
    ap.add_argument("--base-abstention", default=None)
    ap.add_argument("--fine-abstention", default=None)
    ap.add_argument("--legacy", default=None)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--fixture-mode", action="store_true", help="permit synthetic fixture manifests for self-test only")
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    gates = load_yaml(args.gates)
    if gates["preregistration"]["protocol_version"] != PROTOCOL_VERSION:
        raise SystemExit("gates protocol_version %r != code %r"
                         % (gates["preregistration"]["protocol_version"], PROTOCOL_VERSION))
    reports = {
        "compare": _load(args.compare),
        "base_cost": _load(args.base_cost),
        "fine_cost": _load(args.fine_cost),
        "base_abstention": _load(args.base_abstention),
        "fine_abstention": _load(args.fine_abstention),
        "legacy": _load(args.legacy),
    }
    result = evaluate_gates(gates, **reports)
    result["gates_sha256"] = sha256_file(args.gates)
    if gates["preregistration"].get("frozen") is not True:
        raise SystemExit("preregistered gates must be frozen")
    manifest_status: Dict[str, Any]
    try:
        expected = str(gates["preregistration"].get("locked_manifest_sha256", ""))
        if not expected or expected == "TO_BE_FILLED_AT_LOCK_TIME":
            raise ValueError("locked_manifest_sha256 must be frozen before gate evaluation")
        manifest_check = verify_manifest(
            str(Path(args.manifest).parent),
            manifest_path=args.manifest,
            require_locked=True,
            require_real=not args.fixture_mode,
        )
        actual = manifest_check["manifest_sha256"]
        if expected != actual:
            raise ValueError("locked manifest hash mismatch: expected=%s actual=%s" % (expected, actual))
        manifest_status = {"status": "pass", "sha256": actual, "protocol_version": manifest_check["protocol_version"]}
    except Exception as exc:
        manifest_status = {"status": "fail", "error": str(exc)}
        result["overall_status"] = "fail"
    result["manifest_integrity"] = manifest_status
    result["manifest_sha256"] = manifest_status.get("sha256")
    if args.report:
        write_json(args.report, result)
    print(json.dumps({k: result[k] for k in
                      ("overall_status", "n_pass", "n_fail", "n_not_evaluated")}, indent=2))
    for gate in result["gates"]:
        print("%-34s %s" % (gate["id"], gate["status"]))
    print("wrote", args.report or "(no report path)")
    return 0 if result["overall_status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
