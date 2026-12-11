"""Latency, cold-load, and VRAM benchmark for each serving profile.

Run one profile at a time with ``max_loaded=1``. The benchmark deliberately measures:

* cold load (router has nothing resident);
* a warm-up predict, excluded from percentiles;
* repeated inference p50 / p95 / mean;
* peak, reserved, and allocated VRAM for that profile;
* unload and reload in both directions (A->B and B->A) and the peak memory of the
  full swap. If the GPU cannot hold both, the swap is what the service will pay.

This requires CUDA and the real checkpoints. It is never part of the fixture checks.

Run:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\serving\\bench_profiles.py \
        --profiles real_world/serving/profiles.yaml \
        --state "Помилка компіляції E2003 Identifier not found; EXE не створено." \
        --repeats 20 --out real_world/reports/serving_benchmark.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))
from rw_common import load_yaml, utcnow, write_json  # noqa: E402


def _questions() -> Dict[str, Any]:
    path = ROOT / "scripts" / "schema.py"
    spec = importlib.util.spec_from_file_location("laya_schema", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.QUESTIONS


def _vram() -> Dict[str, Any]:
    import torch
    if not torch.cuda.is_available():
        return {"cuda": False}
    free, total = torch.cuda.mem_get_info()
    return {
        "cuda": True,
        "device": torch.cuda.get_device_name(0),
        "allocated_mib": torch.cuda.memory_allocated() / 1024 ** 2,
        "reserved_mib": torch.cuda.memory_reserved() / 1024 ** 2,
        "peak_allocated_mib": torch.cuda.max_memory_allocated() / 1024 ** 2,
        "peak_reserved_mib": torch.cuda.max_memory_reserved() / 1024 ** 2,
        "free_mib": free / 1024 ** 2,
        "total_mib": total / 1024 ** 2,
    }


def _reset_peak() -> None:
    import torch
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()


def _timed_predict(router: Any, profile: str, state: str, questions: Mapping[str, Any]) -> Tuple[float, Any]:
    import torch
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    start = time.perf_counter()
    answer = router.predict(state, dict(questions), model=profile)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    return time.perf_counter() - start, answer


def bench_profile(router: Any, profile: str, state: str, questions: Mapping[str, Any],
                  repeats: int, warmup: int = 2) -> Dict[str, Any]:
    router.unload()
    _reset_peak()
    t0 = time.perf_counter()
    router.load(profile)
    import torch
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    cold_load_s = time.perf_counter() - t0
    before = _vram()
    for _ in range(warmup):
        _timed_predict(router, profile, state, questions)
    latencies: List[float] = []
    last_answer: Optional[Any] = None
    for _ in range(repeats):
        dt, last_answer = _timed_predict(router, profile, state, questions)
        latencies.append(dt)
    after = _vram()
    latencies.sort()
    return {
        "profile": profile,
        "cold_load_s": cold_load_s,
        "warmup_runs": warmup,
        "repeats": repeats,
        "latency_ms": {
            "mean": statistics.fmean(latencies) * 1000,
            "p50": statistics.median(latencies) * 1000,
            "p95": latencies[min(len(latencies) - 1, int(round(0.95 * (len(latencies) - 1))))] * 1000,
            "min": latencies[0] * 1000,
            "max": latencies[-1] * 1000,
        },
        "vram_before": before,
        "vram_after_predict": after,
        "answer_keys": sorted(last_answer.keys()) if isinstance(last_answer, dict) else None,
    }


def bench_swap(router: Any, first: str, second: str, state: str,
               questions: Mapping[str, Any]) -> Dict[str, Any]:
    import torch
    router.unload()
    _reset_peak()
    router.load(first)
    _timed_predict(router, first, state, questions)
    peak_first = _vram()
    _reset_peak()
    t0 = time.perf_counter()
    router.load(second)                    # evicts `first` under max_loaded=1
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    swap_forward_s = time.perf_counter() - t0
    peak_forward = _vram()
    _reset_peak()
    t1 = time.perf_counter()
    router.load(first)                     # evicts `second`
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    swap_back_s = time.perf_counter() - t1
    peak_back = _vram()
    return {
        "first": first,
        "second": second,
        "swap_forward_s": swap_forward_s,
        "swap_back_s": swap_back_s,
        "peak_first_mib": peak_first.get("peak_allocated_mib"),
        "peak_forward_swap_mib": peak_forward.get("peak_allocated_mib"),
        "peak_back_swap_mib": peak_back.get("peak_allocated_mib"),
        "peak_forward_swap_reserved_mib": peak_forward.get("peak_reserved_mib"),
        "peak_back_swap_reserved_mib": peak_back.get("peak_reserved_mib"),
        "free_after_mib": _vram().get("free_mib"),
        "loaded_after": list(router.loaded()),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profiles", default="real_world/serving/profiles.yaml")
    ap.add_argument("--state", default="Помилка компіляції E2003 Identifier not found; EXE не створено.")
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--out", default="real_world/reports/serving_benchmark.json")
    ap.add_argument("--profiles-to-run", nargs="*", default=None)
    args = ap.parse_args()

    config = load_yaml(args.profiles)
    router_cfg = config.get("router", {})
    enabled = {name: spec for name, spec in config["profiles"].items() if spec.get("enabled", True)}
    selected = [p for p in (args.profiles_to_run or sorted(enabled)) if p in enabled]
    if not selected:
        raise SystemExit("no runnable profiles selected")
    if len(selected) > 2:
        raise SystemExit("benchmark at most two profiles so the swap pair is unambiguous")
    if int(router_cfg.get("max_loaded", 1)) != 1:
        raise SystemExit("this benchmark assumes max_loaded=1")

    from laya.router import Router
    router = Router(
        models={name: spec["source"] for name, spec in enabled.items()},
        device=str(router_cfg.get("device", "cuda")),
        max_loaded=1,
        default=str(router_cfg.get("default", "multilingual")),
        auto_task_detection=bool(router_cfg.get("auto_task_detection", False)),
    )
    questions = _questions()
    report: Dict[str, Any] = {"created_at": utcnow(), "profiles": {}, "selected": selected}
    for profile in selected:
        print("benchmarking", profile)
        report["profiles"][profile] = bench_profile(
            router, profile, args.state, questions, args.repeats, args.warmup)
    if len(selected) == 2:
        print("benchmarking swap", selected)
        report["swap"] = bench_swap(router, selected[0], selected[1], args.state, questions)
    report["router"] = {"max_loaded": 1, "device": router_cfg.get("device", "cuda")}
    report["note"] = ("Infrastructure/machine benchmark. It says nothing about model quality, "
                      "and it must be run separately from the fixture checks.")
    write_json(args.out, report)
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
