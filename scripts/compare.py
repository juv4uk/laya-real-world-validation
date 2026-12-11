"""Compare baseline vs fine-tuned evaluation JSONs and emit a markdown + JSON summary.

Both files must come from scripts/evaluate.py on the same test file, so `per_row`
is aligned row-for-row. The only randomness is the bootstrap, which is seeded.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import DOMAIN_LABELS, FAILURE_LABELS  # noqa: E402

TASKS = {"domain": DOMAIN_LABELS, "failure": FAILURE_LABELS}


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _acc(rows, task):
    return sum(int(r["expected"][task] == r["pred"][task]) for r in rows) / len(rows)


def _bootstrap_delta(base, ft, task, n_boot=5000, seed=12345):
    """Paired bootstrap over rows: resample rows, recompute acc(ft) - acc(base)."""
    rng = random.Random(seed)
    n = len(base)
    deltas = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        b = sum(int(base[i]["expected"][task] == base[i]["pred"][task]) for i in idx) / n
        f = sum(int(ft[i]["expected"][task] == ft[i]["pred"][task]) for i in idx) / n
        deltas.append(f - b)
    deltas.sort()
    lo = deltas[int(0.025 * n_boot)]
    hi = deltas[int(0.975 * n_boot) - 1]
    share_pos = sum(1 for d in deltas if d > 0) / n_boot
    return {"delta": round(_acc(ft, task) - _acc(base, task), 4),
            "ci95": [round(lo, 4), round(hi, 4)],
            "share_boot_gt_0": round(share_pos, 4)}


def _fmt_confusion(conf):
    labels, mat = conf["labels"], conf["matrix"]
    width = max(len(l) for l in labels) + 1
    head = " " * width + " ".join("%4s" % l[:4] for l in labels)
    lines = [head]
    for lab, row in zip(labels, mat):
        lines.append(lab.ljust(width) + " ".join("%4d" % v for v in row))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", default="artifacts/eval_baseline.json")
    ap.add_argument("--finetuned", default="artifacts/eval_finetuned.json")
    ap.add_argument("--out-json", default="artifacts/comparison.json")
    ap.add_argument("--out-md", default="artifacts/comparison.md")
    args = ap.parse_args()

    base, ft = _load(args.baseline), _load(args.finetuned)
    b_rows, f_rows = base["per_row"], ft["per_row"]
    if len(b_rows) != len(f_rows):
        raise SystemExit("row count differs")
    for b, f in zip(b_rows, f_rows):
        if b["state"] != f["state"]:
            raise SystemExit("per_row alignment differs")

    report = {"baseline_source": base["scope"]["source"],
              "finetuned_source": ft["scope"]["source"],
              "n_rows": len(b_rows), "tasks": {}}

    md = ["# Baseline vs fine-tuned comparison", ""]
    md.append("- Baseline source: `%s`" % base["scope"]["source"])
    md.append("- Fine-tuned source: `%s`" % ft["scope"]["source"])
    md.append("- Independent test rows: %d (one `state` yields one `domain` and one `failure` item)" % len(b_rows))
    md.append("")

    for task in TASKS:
        bt, ftk = base["tasks"][task], ft["tasks"][task]
        boot = _bootstrap_delta(b_rows, f_rows, task)
        entry = {
            "baseline": {"accuracy": bt["accuracy"], "macro_f1": bt["macro_f1"],
                         "macro_precision": bt["macro_precision"], "macro_recall": bt["macro_recall"],
                         "ece": bt["calibration"]["ece"]["ece"],
                         "brier_top1": bt["calibration"]["brier_top1"],
                         "mean_confidence": bt["calibration"]["mean_confidence"],
                         "by_language": bt["by_language"]},
            "finetuned": {"accuracy": ftk["accuracy"], "macro_f1": ftk["macro_f1"],
                          "macro_precision": ftk["macro_precision"], "macro_recall": ftk["macro_recall"],
                          "ece": ftk["calibration"]["ece"]["ece"],
                          "brier_top1": ftk["calibration"]["brier_top1"],
                          "mean_confidence": ftk["calibration"]["mean_confidence"],
                          "by_language": ftk["by_language"]},
            "delta": {
                "accuracy": round(ftk["accuracy"] - bt["accuracy"], 4),
                "macro_f1": round(ftk["macro_f1"] - bt["macro_f1"], 4),
                "ece": round(ftk["calibration"]["ece"]["ece"] - bt["calibration"]["ece"]["ece"], 4),
            },
            "bootstrap": boot,
            "per_class": {},
            "confusion": {"baseline": bt["confusion"], "finetuned": ftk["confusion"]},
        }
        for lab in TASKS[task]:
            entry["per_class"][lab] = {
                "support": bt["per_class"][lab]["support"],
                "baseline_f1": bt["per_class"][lab]["f1"],
                "finetuned_f1": ftk["per_class"][lab]["f1"],
                "delta_f1": round(ftk["per_class"][lab]["f1"] - bt["per_class"][lab]["f1"], 4),
            }
        report["tasks"][task] = entry

        md += ["## Task `%s`" % task, "",
               "| metric | baseline | fine-tuned | delta |",
               "|---|---:|---:|---:|",
               "| accuracy | %.3f | %.3f | %+.3f |" % (bt["accuracy"], ftk["accuracy"], entry["delta"]["accuracy"]),
               "| macro F1 | %.3f | %.3f | %+.3f |" % (bt["macro_f1"], ftk["macro_f1"], entry["delta"]["macro_f1"]),
               "| macro precision | %.3f | %.3f | %+.3f |" % (bt["macro_precision"], ftk["macro_precision"], round(ftk["macro_precision"] - bt["macro_precision"], 4)),
               "| macro recall | %.3f | %.3f | %+.3f |" % (bt["macro_recall"], ftk["macro_recall"], round(ftk["macro_recall"] - bt["macro_recall"], 4)),
               "| ECE | %.3f | %.3f | %+.3f |" % (bt["calibration"]["ece"]["ece"], ftk["calibration"]["ece"]["ece"], entry["delta"]["ece"]),
               "| Brier top-1 | %.3f | %.3f | %+.3f |" % (bt["calibration"]["brier_top1"], ftk["calibration"]["brier_top1"], round(ftk["calibration"]["brier_top1"] - bt["calibration"]["brier_top1"], 4)),
               "| mean confidence | %.3f | %.3f | %+.3f |" % (bt["calibration"]["mean_confidence"], ftk["calibration"]["mean_confidence"], round(ftk["calibration"]["mean_confidence"] - bt["calibration"]["mean_confidence"], 4)),
               "",
               "Paired bootstrap over %d rows, 5000 resamples: delta accuracy %+.3f, 95%% CI [%+.3f, %+.3f], share > 0 = %.3f."
               % (len(b_rows), boot["delta"], boot["ci95"][0], boot["ci95"][1], boot["share_boot_gt_0"]),
               "",
               "### Per-language accuracy", "",
               "| lang | n | baseline acc | fine-tuned acc | delta | baseline macroF1 | fine-tuned macroF1 |",
               "|---|---:|---:|---:|---:|---:|---:|"]
        for lang in sorted(bt["by_language"]):
            b = bt["by_language"][lang]
            f = ftk["by_language"][lang]
            md.append("| %s | %d | %.3f | %.3f | %+.3f | %.3f | %.3f |"
                      % (lang, b["n"], b["accuracy"], f["accuracy"], f["accuracy"] - b["accuracy"],
                         b["macro_f1"], f["macro_f1"]))
        md += ["", "### Per-class F1", "",
               "| label | support | baseline F1 | fine-tuned F1 | delta |",
               "|---|---:|---:|---:|---:|"]
        for lab, pc in entry["per_class"].items():
            md.append("| %s | %d | %.3f | %.3f | %+.3f |"
                      % (lab, pc["support"], pc["baseline_f1"], pc["finetuned_f1"], pc["delta_f1"]))
        md += ["", "### Confusion matrix — baseline (rows true, cols predicted)", "",
               "```", _fmt_confusion(bt["confusion"]), "```", "",
               "### Confusion matrix — fine-tuned (rows true, cols predicted)", "",
               "```", _fmt_confusion(ftk["confusion"]), "```", ""]

    # Legacy regression.
    md += ["## Legacy regression (`test_laya_*.py` schemas, not the independent test)", "",
           "| source | n | baseline acc | fine-tuned acc | delta |",
           "|---|---:|---:|---:|---:|"]
    leg = {"sources": {}, "overall": {}}
    for source in sorted(set(base["legacy"]) | set(ft["legacy"])):
        if source == "_overall":
            continue
        b = base["legacy"].get(source, {"n": 0, "accuracy": None})
        f = ft["legacy"].get(source, {"n": 0, "accuracy": None})
        md.append("| %s | %d | %.3f | %.3f | %+.3f |"
                  % (source, b["n"], b["accuracy"], f["accuracy"], f["accuracy"] - b["accuracy"]))
        leg["sources"][source] = {"n": b["n"], "baseline_accuracy": b["accuracy"],
                                  "finetuned_accuracy": f["accuracy"],
                                  "delta": round(f["accuracy"] - b["accuracy"], 4)}
    bo = base["legacy"]["_overall"]
    fo = ft["legacy"]["_overall"]
    md += ["| **overall** | %d | %.3f | %.3f | %+.3f |"
           % (bo["n"], bo["accuracy"], fo["accuracy"], fo["accuracy"] - bo["accuracy"]), ""]
    leg["overall"] = {"n": bo["n"], "baseline_accuracy": bo["accuracy"],
                      "finetuned_accuracy": fo["accuracy"],
                      "delta": round(fo["accuracy"] - bo["accuracy"], 4)}
    report["legacy"] = leg

    # Latency / VRAM.
    report["latency"] = {"baseline": base["latency"], "finetuned": ft["latency"]}
    report["vram"] = {"baseline": base["vram"], "finetuned": ft["vram"]}
    md += ["## Latency and VRAM", "",
           "| metric | baseline | fine-tuned |", "|---|---:|---:|",
           "| mean ms | %.1f | %.1f |" % (base["latency"]["mean_ms"], ft["latency"]["mean_ms"]),
           "| median ms | %.1f | %.1f |" % (base["latency"]["median_ms"], ft["latency"]["median_ms"]),
           "| p95 ms | %.1f | %.1f |" % (base["latency"]["p95_ms"], ft["latency"]["p95_ms"]),
           "| peak VRAM MiB | %d | %d |" % (base["vram"]["peak_allocated_mib"], ft["vram"]["peak_allocated_mib"]),
           "| current VRAM MiB | %d | %d |" % (base["vram"]["current_allocated_mib"], ft["vram"]["current_allocated_mib"]),
           ""]

    os.makedirs(os.path.dirname(args.out_json) or ".", exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with open(args.out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))
    print("\nwrote", args.out_json, "and", args.out_md)


if __name__ == "__main__":
    main()
