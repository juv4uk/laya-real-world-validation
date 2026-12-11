"""Generate local prediction JSONL for one registered Laya profile and one split.

Predictions contain no incident text/evidence. Gold labels appear only under expected.
No adjudicated multi_cause or insufficient_info flag is passed as an inference signal;
doing so would leak the target annotation into the decision gate.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, Mapping

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))
from rw_common import load_yaml, read_jsonl, sha256_file, utcnow, write_jsonl  # noqa: E402
from rw_manifest import verify_manifest  # noqa: E402


def load_questions() -> Dict[str, Any]:
    path = ROOT / "scripts" / "schema.py"
    spec = importlib.util.spec_from_file_location("laya_project_schema", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load scripts/schema.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.QUESTIONS


def prediction_row(
    row: Mapping[str, Any],
    profile: str,
    source_split: str,
    manifest_sha256: str,
    questions_sha256: str,
    result: Mapping[str, Any],
) -> Dict[str, Any]:
    answers = result.get("answers", {})
    pred: Dict[str, str] = {}
    probabilities: Dict[str, Dict[str, float]] = {}
    raw_confidence: Dict[str, float] = {}
    logits: Dict[str, Any] = {}

    for task in ("domain", "failure"):
        answer = answers.get(task)
        if not isinstance(answer, Mapping) or "choice" not in answer:
            raise ValueError("Laya response is missing typed answer for %s" % task)
        pred[task] = str(answer["choice"])
        probabilities[task] = {
            str(label): float(probability)
            for label, probability in answer.get("probabilities", {}).items()
        }
        raw_confidence[task] = float(
            answer.get("answer_confidence", max(probabilities[task].values()))
        )
        if answer.get("logits") is not None:
            logits[task] = answer["logits"]

    evidence_count = len(row.get("evidence") or [])
    return {
        "incident_id": row["incident_id"],
        "family_id": row["family_id"],
        "language": row["language"],
        "profile": profile,
        "model_route": result.get("routing", {}).get("model"),
        "expected": {"domain": row["domain"], "failure": row["failure"]},
        "pred": pred,
        "probabilities": probabilities,
        "raw_answer_confidence": raw_confidence,
        "logits": logits or None,
        "evidence_count": evidence_count,
        "signals": {
            "evidence_sufficient": evidence_count >= 1,
            "evidence_source": "redacted_evidence_presence",
            "multi_cause_suspected": False,
            "symptom_root_uncertain": False,
        },
        "provenance": {
            "source_split": source_split,
            "manifest_sha256": manifest_sha256,
            "questions_sha256": questions_sha256,
            "generated_at": utcnow(),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profiles", default="real_world/serving/profiles.yaml")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--split", choices=("train", "validation", "calibration", "locked_test"), required=True)
    ap.add_argument("--input", required=True, help="adjudicated real incident JSONL for the selected split")
    ap.add_argument("--manifest", required=True, help="locked split manifest; sidecar and split hashes are checked")
    ap.add_argument("--out", required=True)
    ap.add_argument("--force", action="store_true", help="allow replacing an existing prediction file")
    args = ap.parse_args()

    source = Path(args.input)
    output = Path(args.out)
    if output.exists() and not args.force:
        raise SystemExit("refusing to overwrite %s; use --force explicitly" % output)

    manifest_path = Path(args.manifest)
    manifest_info = verify_manifest(
        str(manifest_path.parent),
        manifest_path=str(manifest_path),
        require_locked=True,
        require_real=True,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    split_info = manifest.get("files", {}).get(args.split)
    if not split_info:
        raise SystemExit("manifest has no split entry for %s" % args.split)
    if sha256_file(source) != split_info["sha256"]:
        raise SystemExit("input file hash does not match locked split %s" % args.split)

    rows = read_jsonl(source)
    if not rows:
        raise SystemExit("selected split is empty")
    for index, row in enumerate(rows, 1):
        if row.get("record_origin") != "real_incident" or row.get("status") != "adjudicated":
            raise SystemExit("row %d is not an adjudicated real_incident" % index)
        if row.get("domain") is None or row.get("failure") is None:
            raise SystemExit("row %d has no adjudicated domain/failure labels" % index)

    config = load_yaml(args.profiles)
    router_config = config.get("router", {})
    profiles = config.get("profiles", {})
    enabled = {name: spec for name, spec in profiles.items() if spec.get("enabled", True)}
    if args.profile not in enabled:
        raise SystemExit("profile is unknown or disabled: %s" % args.profile)
    profile_source = str(enabled[args.profile]["source"])

    from laya.router import Router

    router = Router(
        models={name: spec["source"] for name, spec in enabled.items()},
        device=str(router_config.get("device", "cuda")),
        max_loaded=1,
        default=args.profile,
        auto_task_detection=False,
    )
    router.load(args.profile)

    questions = load_questions()
    questions_sha256 = hashlib.sha256(
        json.dumps(questions, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()

    predictions = []
    for index, row in enumerate(rows, 1):
        evidence = "\n".join(str(item) for item in (row.get("evidence") or []))
        state = str(row["state"])
        if evidence:
            state += "\n\nПідтверджені фрагменти:\n" + evidence
        result = router.predict(state, questions, model=args.profile)
        route = result.get("routing", {}).get("model")
        if route != args.profile:
            raise RuntimeError("requested profile %s but Router reported %s" % (args.profile, route))
        item = prediction_row(
            row, args.profile, args.split, manifest_info["manifest_sha256"],
            questions_sha256, result,
        )
        item["profile_source"] = profile_source
        predictions.append(item)
        print("[%d/%d] %s" % (index, len(rows), row["incident_id"]))

    write_jsonl(output, predictions)
    print("profile:", args.profile)
    print("split:", args.split)
    print("source_sha256:", sha256_file(source))
    print("manifest_sha256:", manifest_info["manifest_sha256"])
    print("wrote:", output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
