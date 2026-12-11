"""Measure token budget for the canonical questions and the dataset states."""
import json
import os
import sys

from transformers import AutoTokenizer

sys.path.insert(0, "scripts")
from schema import QUESTIONS  # noqa: E402
from laya.common import build_head  # noqa: E402
from laya.agent import _fix_tokenizer_config  # noqa: E402

snap = r"C:\Users\juv4u\.cache\huggingface\hub\models--convaiinnovations--laya\snapshots\ed6524f5ce8961e6b8dbd25004fa9b8ac8e80ec5\multilingual"
_fix_tokenizer_config(snap)
tok = AutoTokenizer.from_pretrained(os.path.join(snap, "tokenizer"))

print("mask token:", tok.mask_token, tok.mask_token_id)
for hml in (192, 256, 320, 384, 512):
    total = 0
    for qid, q in QUESTIONS.items():
        q_int = {"t": q["type"], "ins": q["instructions"], "crit": q["criteria"]}
        ids, markers, stats = build_head(tok, q_int, head_max_len=hml)
        total += len(ids)
        print("head_max_len=%3d %-8s tokens=%3d options=%d distinct=%d per_option=%r"
              % (hml, qid, len(ids), stats["options"], stats["options_distinct"],
                 stats["tokens_per_option"]))
    print("  combined:", total)

print("\nstate token lengths (max_len tokenizer budget, no specials):")
for split in ("train", "validation", "test"):
    lens = []
    with open("data/%s.jsonl" % split, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            ids = tok(row["state"], add_special_tokens=False)["input_ids"]
            lens.append(len(ids))
    lens.sort()
    print("  %-10s n=%d min=%d p50=%d p95=%d max=%d"
          % (split, len(lens), lens[0], lens[len(lens) // 2],
             lens[min(len(lens) - 1, int(len(lens) * 0.95))], lens[-1]))
