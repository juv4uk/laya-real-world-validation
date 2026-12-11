"""Final integrity checks for the delivered dataset and checkpoints."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import QUESTIONS, DOMAIN_LABELS, FAILURE_LABELS  # noqa: E402

EXPECT = {"train": 126, "validation": 30, "test": 36}
for split, n in EXPECT.items():
    path = "data/%s.jsonl" % split
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    assert len(rows) == n, (split, len(rows))
    for r in rows:
        assert r["questions"] == QUESTIONS, "schema drift in %s" % split
        assert r["expected"]["domain"] in DOMAIN_LABELS
        assert r["expected"]["failure"] in FAILURE_LABELS
        for q in r["questions"].values():
            assert isinstance(q["criteria"], dict) and q["criteria"], "empty criteria"
    print("%-10s rows=%d OK (schema identical, labels valid, criteria non-empty)" % (split, len(rows)))

legacy = [json.loads(l) for l in open("data/legacy_regression.jsonl", encoding="utf-8") if l.strip()]
assert len(legacy) == 48
print("legacy     rows=%d OK" % len(legacy))

for d in ("artifacts/laya-multilingual-uk-tech-v1", "artifacts/laya-multilingual-uk-tech-v1-seed43"):
    cfg = json.load(open(os.path.join(d, "rl_agent_config.json"), encoding="utf-8"))
    qs = json.load(open(os.path.join(d, "questions.json"), encoding="utf-8"))
    assert os.path.isfile(os.path.join(d, "model.safetensors"))
    assert cfg["encoder"] == "jhu-clsp/mmBERT-base"
    assert cfg.get("fine_tuned") is True
    assert cfg["training"]["laya_train"]["freeze_encoder"] is True
    assert qs == QUESTIONS, "checkpoint questions.json differs from schema"
    print("%-52s config OK, questions.json matches schema" % d)

print("ALL CHECKS PASSED")
