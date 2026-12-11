"""Generate synthetic *predictions* to exercise calibration, abstention and cost tooling.

This does NOT run a model. It reads the fixture split files and writes plausible
prediction rows so the evaluation pipeline can be tested end to end without touching
GPU, checkpoints or the fine-tune. The resulting numbers are infrastructure results,
never model-quality results.

Profiles written:
    multilingual     - stands in for the stock checkpoint
    laya-uk-tech-v1  - stands in for the fine-tune

Run:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\fixtures\\generate_fixture_predictions.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))

from rw_common import DOMAIN_LABELS, FAILURE_LABELS, read_jsonl, write_jsonl  # noqa: E402

SPLIT_DIR = HERE / "split"
PRED_DIR = HERE / "predictions"
SPLITS = ("train", "validation", "calibration", "locked_test")

# Probability that the stand-in profile copies the gold label, per split. Pretending the
# fine-tune is a little better is enough to exercise the comparison code.
PROFILE_QUALITY = {
    "multilingual": {"train": 0.62, "validation": 0.60, "calibration": 0.60, "locked_test": 0.60},
    "laya-uk-tech-v1": {"train": 0.75, "validation": 0.72, "calibration": 0.73, "locked_test": 0.72},
}
# Bump this salt to reshuffle which fixture rows the stand-in gets right. It only affects
# the synthetic prediction generator, never real data.
SALT = "v2"


def _rand(*parts: str) -> float:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") / float(2 ** 64)


def _pick(true_label: str, labels: List[str], quality: float, *seed_parts: str) -> str:
    if _rand(*seed_parts) < quality:
        return true_label
    alternatives = [l for l in labels if l != true_label]
    return alternatives[int(_rand("alt", *seed_parts) * len(alternatives)) % len(alternatives)]


def _probs(chosen: str, labels: List[str], quality: float, *seed_parts: str) -> Dict[str, float]:
    # A confident-but-not-certain distribution: chosen label gets the bulk, a runner-up
    # gets enough mass that entropy is meaningful, the rest is small.
    top = 0.55 + 0.35 * quality + 0.05 * _rand("top", *seed_parts)
    runner = min(0.35, (1.0 - top) * (0.5 + 0.4 * _rand("runner", *seed_parts)))
    probs = {label: 0.0 for label in labels}
    probs[chosen] = top
    remaining = 1.0 - top
    runner_label = labels[(labels.index(chosen) + 1) % len(labels)] if len(labels) > 1 else chosen
    probs[runner_label] = runner
    remaining -= runner
    rest = [l for l in labels if l not in (chosen, runner_label)]
    if rest:
        for label in rest:
            probs[label] = remaining / len(rest)
    total = sum(probs.values())
    return {k: round(v / total, 6) for k, v in probs.items()}


def _compatible_failures(domain: str) -> List[str]:
    from rw_common import FAILURE_DOMAIN_COMPAT
    out = [f for f in FAILURE_LABELS if domain in FAILURE_DOMAIN_COMPAT.get(f, set())]
    return out or list(FAILURE_LABELS)


def make_row(incident: Mapping[str, Any], profile: str, split: str) -> Dict[str, Any]:
    quality = PROFILE_QUALITY[profile][split]
    parts = (SALT, profile, split, str(incident["incident_id"]))
    domain = _pick(incident["domain"], DOMAIN_LABELS, quality, "domain", *parts)
    # Keep most predictions internally coherent (failure plausible for the predicted
    # domain) so the contradiction gate is a real signal rather than the default state.
    compatible = _compatible_failures(domain)
    if _rand("coherence", *parts) < 0.85:
        if incident["failure"] in compatible and _rand("failure", *parts) < quality:
            failure = incident["failure"]
        else:
            failure = compatible[int(_rand("compat", *parts) * len(compatible)) % len(compatible)]
    else:
        failure = _pick(incident["failure"], FAILURE_LABELS, quality, "failure", *parts)
    domain_probs = _probs(domain, DOMAIN_LABELS, quality, "dprobs", *parts)
    failure_probs = _probs(failure, FAILURE_LABELS, quality, "fprobs", *parts)
    # Deliberately plant a few confident errors on compatible labels so the
    # confident-error gate has something to fire on in the fixture run.
    if _rand("plant", *parts) < 0.08:
        wrong = next((l for l in compatible if l != incident["failure"]), failure)
        failure = wrong
        failure_probs = {label: 0.02 for label in FAILURE_LABELS}
        failure_probs[wrong] = 0.90
        total = sum(failure_probs.values())
        failure_probs = {k: round(v / total, 6) for k, v in failure_probs.items()}
    evidence_count = len(incident.get("evidence", []))
    multi_hint = incident.get("multi_cause") is True
    return {
        "incident_id": incident["incident_id"],
        "family_id": incident["family_id"],
        "profile": profile,
        "split": split,
        "language": incident.get("language"),
        "source_system": incident.get("source_system"),
        "expected": {"domain": incident["domain"], "failure": incident["failure"]},
        "pred": {"domain": domain, "failure": failure},
        "probabilities": {"domain": domain_probs, "failure": failure_probs},
        "raw_answer_confidence": {
            "domain": max(domain_probs.values()),
            "failure": max(failure_probs.values()),
        },
        "signals": {
            "evidence_sufficient": evidence_count >= 2,
            "symptom_root_uncertain": incident.get("symptom_vs_root_cause") in {"unclear", "mixed"},
            "multi_cause_suspected": multi_hint,
        },
        "evidence_count": evidence_count,
        "record_origin": "synthetic_fixture",
    }


def main() -> int:
    PRED_DIR.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        source = SPLIT_DIR / ("%s.jsonl" % split)
        if not source.exists():
            raise SystemExit("missing %s; run rw_split.py first" % source)
        incidents = read_jsonl(source)
        for profile in PROFILE_QUALITY:
            rows = [make_row(i, profile, split) for i in incidents]
            out = PRED_DIR / ("%s.%s.jsonl" % (profile, split))
            write_jsonl(out, rows)
            print("wrote %s (%d rows)" % (out, len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
