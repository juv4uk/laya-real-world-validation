"""Evaluate the base `multilingual` checkpoint or the UK-tech fine-tune on identical data.

Modes
-----
baseline   Router serves the built-in `multilingual` checkpoint.
finetuned  Router re-points the built-in name `multilingual` at the local fine-tune
           (``router.register("multilingual", ft_dir)``), so the model definition stays
           `multilingual` and the official load path is exercised.

Both modes use ``Router(device="cuda", max_loaded=1, vega=False)``. English text is
*not* allowed to drift to the separate `english` checkpoint: every prediction passes
``model="multilingual"`` explicitly.

Nothing is tuned here. The test set is scored once; the validation set is only used
by the training run to report before/after.

Outputs a JSON blob with, per task (domain, failure):
  accuracy, macro precision/recall/F1, per-class P/R/F1/support, confusion matrix,
  per-language-group accuracy and macro-F1, ECE, Brier(top-1), mean confidence.
Plus latency (mean/median/p95 over rows) and CUDA peak/current memory, and legacy
regression accuracy on the original test_laya_*.py question schemas.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import DOMAIN_LABELS, FAILURE_LABELS  # noqa: E402

from laya import Router  # noqa: E402

TASKS = {"domain": DOMAIN_LABELS, "failure": FAILURE_LABELS}


def _read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _prf(y_true, y_pred, labels):
    """Per-class precision/recall/F1/support and macro averages."""
    per = {}
    for lab in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == lab and p == lab)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != lab and p == lab)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == lab and p != lab)
        support = sum(1 for t in y_true if t == lab)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per[lab] = {"support": support, "precision": round(prec, 4),
                    "recall": round(rec, 4), "f1": round(f1, 4)}
    present = [lab for lab in labels if per[lab]["support"] > 0]
    macro = {
        "precision": round(sum(per[l]["precision"] for l in present) / len(present), 4) if present else 0.0,
        "recall": round(sum(per[l]["recall"] for l in present) / len(present), 4) if present else 0.0,
        "f1": round(sum(per[l]["f1"] for l in present) / len(present), 4) if present else 0.0,
    }
    return per, macro


def _confusion(y_true, y_pred, labels):
    idx = {lab: i for i, lab in enumerate(labels)}
    mat = [[0] * len(labels) for _ in labels]
    for t, p in zip(y_true, y_pred):
        mat[idx[t]][idx[p]] += 1
    return {"labels": labels, "matrix": mat}


def _ece(confs, correct, bins=10):
    """Expected calibration error over the top-1 confidence."""
    total = len(confs)
    if not total:
        return None
    ece = 0.0
    rows = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        sel = [i for i, c in enumerate(confs) if (lo <= c < hi) or (b == bins - 1 and c == hi)]
        if not sel:
            rows.append({"bin": b, "n": 0, "avg_conf": None, "accuracy": None})
            continue
        avg_conf = sum(confs[i] for i in sel) / len(sel)
        acc = sum(correct[i] for i in sel) / len(sel)
        ece += (len(sel) / total) * abs(avg_conf - acc)
        rows.append({"bin": b, "n": len(sel), "avg_conf": round(avg_conf, 4),
                     "accuracy": round(acc, 4)})
    return {"ece": round(ece, 4), "bins": rows}


def _brier_top1(confs, correct):
    if not confs:
        return None
    return round(sum((c - k) ** 2 for c, k in zip(confs, correct)) / len(confs), 4)


def _task_metrics(rows, task, labels):
    y_true = [r["expected"][task] for r in rows]
    y_pred = [r["pred"][task] for r in rows]
    confs = [r["conf"][task] for r in rows]
    correct = [int(t == p) for t, p in zip(y_true, y_pred)]
    per, macro = _prf(y_true, y_pred, labels)
    acc = sum(correct) / len(correct) if correct else None
    by_lang = {}
    for lang in sorted({r["lang"] for r in rows}):
        idx = [i for i, r in enumerate(rows) if r["lang"] == lang]
        yt = [y_true[i] for i in idx]
        yp = [y_pred[i] for i in idx]
        _, lm = _prf(yt, yp, labels)
        by_lang[lang] = {
            "n": len(idx),
            "accuracy": round(sum(int(a == b) for a, b in zip(yt, yp)) / len(idx), 4),
            "macro_f1": lm["f1"],
        }
    return {
        "n": len(rows),
        "accuracy": round(acc, 4) if acc is not None else None,
        "macro_precision": macro["precision"],
        "macro_recall": macro["recall"],
        "macro_f1": macro["f1"],
        "per_class": per,
        "confusion": _confusion(y_true, y_pred, labels),
        "by_language": by_lang,
        "calibration": {
            "ece": _ece(confs, correct),
            "brier_top1": _brier_top1(confs, correct),
            "mean_confidence": round(sum(confs) / len(confs), 4) if confs else None,
        },
    }


def _legacy_metrics(router, path):
    rows = _read_jsonl(path)
    by_source = {}
    mismatches = []
    for row in rows:
        answers = router.predict(row["state"], row["questions"], model="multilingual")["answers"]
        source = row["meta"]["source"]
        for qid, expected in row["expected"].items():
            predicted = answers[qid]["choice"]
            slot = by_source.setdefault(source, {"n": 0, "correct": 0, "mismatches": []})
            slot["n"] += 1
            if predicted == expected:
                slot["correct"] += 1
            else:
                slot["mismatches"].append(
                    {"qid": qid, "expected": expected, "predicted": predicted,
                     "state": row["state"]})
    out = {}
    total_n = total_c = 0
    for source, slot in sorted(by_source.items()):
        acc = slot["correct"] / slot["n"] if slot["n"] else None
        out[source] = {"n": slot["n"], "accuracy": round(acc, 4),
                       "mismatch_count": len(slot["mismatches"]),
                       "mismatches": slot["mismatches"]}
        total_n += slot["n"]
        total_c += slot["correct"]
        mismatches.extend(slot["mismatches"])
    out["_overall"] = {"n": total_n, "accuracy": round(total_c / total_n, 4) if total_n else None,
                       "mismatch_count": len(mismatches)}
    return out, mismatches


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["baseline", "finetuned"], required=True)
    ap.add_argument("--test", default="data/test.jsonl")
    ap.add_argument("--legacy", default="data/legacy_regression.jsonl")
    ap.add_argument("--ft-dir", default="artifacts/laya-multilingual-uk-tech-v1")
    ap.add_argument("--out", default=None)
    ap.add_argument("--warmup", type=int, default=3)
    args = ap.parse_args()

    out = args.out or ("artifacts/eval_%s.json" % args.mode)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    rows = _read_jsonl(args.test)
    if not rows:
        raise SystemExit("no test rows in %s" % args.test)
    questions = rows[0]["questions"]
    for r in rows:
        if r["questions"] != questions:
            raise SystemExit("test rows do not share one question schema")

    # Fresh process per mode: build the Router, then (for the fine-tune) re-point the
    # built-in `multilingual` name at the local directory before anything is loaded.
    router = Router(device="cuda", max_loaded=1, vega=False)
    if args.mode == "finetuned":
        ft_dir = os.path.abspath(args.ft_dir)
        if not os.path.isfile(os.path.join(ft_dir, "model.safetensors")):
            raise SystemExit("no model.safetensors in %s" % ft_dir)
        router.register("multilingual", ft_dir,
                        description="UK/EN technical-diagnostics fine-tune of the multilingual checkpoint")

    scope = {
        "mode": args.mode,
        "device_requested": "cuda",
        "source": (os.path.abspath(args.ft_dir) if args.mode == "finetuned" else "built-in multilingual"),
        "router_models_multilingual": str(router.models.get("multilingual")),
        "registered": router.registered,
        "torch": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    }

    # Latency: warm up outside the timed loop.
    timeline = []
    for i, row in enumerate(rows[: max(0, args.warmup)]):
        router.predict(row["state"], row["questions"], model="multilingual")

    evaluated = []
    for row in rows:
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        result = router.predict(row["state"], row["questions"], model="multilingual")
        torch.cuda.synchronize()
        dt = (time.perf_counter() - t0) * 1000.0
        timeline.append(dt)
        if result["routing"]["model"] != "multilingual":
            raise RuntimeError("routed to %r, expected multilingual" % result["routing"]["model"])
        answers = result["answers"]
        evaluated.append({
            "state": row["state"],
            "lang": row["meta"]["lang"],
            "family": row["meta"]["family"],
            "expected": {"domain": row["expected"]["domain"],
                         "failure": row["expected"]["failure"]},
            "pred": {"domain": answers["domain"]["choice"],
                     "failure": answers["failure"]["choice"]},
            "conf": {"domain": answers["domain"]["answer_confidence"],
                     "failure": answers["failure"]["answer_confidence"]},
        })

    # Device check on the actually loaded agent.
    agent = router._agents["multilingual"]
    pdev = next(agent.model.parameters()).device
    scope["agent_device"] = str(agent.device)
    scope["parameter_device"] = str(pdev)
    scope["parameters_on_cuda"] = pdev.type == "cuda"
    if pdev.type != "cuda":
        raise RuntimeError("parameters are on %s, not cuda" % pdev)

    tasks = {task: _task_metrics(evaluated, task, labels) for task, labels in TASKS.items()}
    latency = {
        "rows": len(timeline),
        "mean_ms": round(statistics.mean(timeline), 2),
        "median_ms": round(statistics.median(timeline), 2),
        "p95_ms": round(sorted(timeline)[min(len(timeline) - 1, int(len(timeline) * 0.95))], 2),
        "min_ms": round(min(timeline), 2),
        "max_ms": round(max(timeline), 2),
    }
    vram = {
        "peak_allocated_mib": round(torch.cuda.max_memory_allocated() / 1024 ** 2),
        "current_allocated_mib": round(torch.cuda.memory_allocated() / 1024 ** 2),
        "peak_reserved_mib": round(torch.cuda.max_memory_reserved() / 1024 ** 2),
        "total_mib": round(torch.cuda.get_device_properties(0).total_memory / 1024 ** 2),
    }
    legacy, legacy_mismatches = _legacy_metrics(router, args.legacy)

    payload = {
        "scope": scope,
        "tasks": tasks,
        "latency": latency,
        "vram": vram,
        "legacy": legacy,
        "legacy_mismatches": legacy_mismatches,
        "per_row": evaluated,
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print("mode: %s | source: %s" % (args.mode, scope["source"]))
    print("params: %s | agent: %s | routed model pinned: multilingual"
          % (scope["parameter_device"], scope["agent_device"]))
    for task in TASKS:
        m = tasks[task]
        print("\n[%s] n=%d acc=%.4f macroF1=%.4f  ECE=%.4f"
              % (task, m["n"], m["accuracy"], m["macro_f1"], m["calibration"]["ece"]["ece"]))
        for lang, g in m["by_language"].items():
            print("   %-5s n=%2d acc=%.4f macroF1=%.4f"
                  % (lang, g["n"], g["accuracy"], g["macro_f1"]))
    print("\nlatency ms: mean=%.1f median=%.1f p95=%.1f"
          % (latency["mean_ms"], latency["median_ms"], latency["p95_ms"]))
    print("VRAM MiB: peak=%d current=%d total=%d"
          % (vram["peak_allocated_mib"], vram["current_allocated_mib"], vram["total_mib"]))
    print("legacy overall: n=%d acc=%.4f"
          % (legacy["_overall"]["n"], legacy["_overall"]["accuracy"]))
    print("wrote", out)


if __name__ == "__main__":
    main()
