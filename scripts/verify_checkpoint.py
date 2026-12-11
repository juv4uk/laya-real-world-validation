"""Verify the exported fine-tune through the official Laya API.

1. ``laya.load(dir, device="cuda")`` builds an Agent, parameters on cuda:0.
2. The saved config still names the multilingual encoder and records the run.
3. ``Router(device="cuda", max_loaded=1, vega=False)`` with the built-in name
   ``multilingual`` re-pointed at the directory answers a question and reports
   ``routing.model == "multilingual"``.
"""
import json
import os
import sys

import torch
import laya
from laya import Router

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import QUESTIONS  # noqa: E402

FT = os.path.abspath("artifacts/laya-multilingual-uk-tech-v1")
BASE = r"C:\Users\juv4u\.cache\huggingface\hub\models--convaiinnovations--laya\snapshots\ed6524f5ce8961e6b8dbd25004fa9b8ac8e80ec5\multilingual"

print("laya:", laya.__version__, "| torch:", torch.__version__)
with open(os.path.join(FT, "rl_agent_config.json"), encoding="utf-8") as f:
    cfg = json.load(f)
print("cfg.encoder:", cfg["encoder"])
print("cfg.max_len/head_max_len:", cfg["max_len"], cfg["head_max_len"])
print("cfg.fine_tuned:", cfg.get("fine_tuned"))
print("cfg.training.freeze_encoder:", cfg["training"]["laya_train"]["freeze_encoder"])
ft_size = os.path.getsize(os.path.join(FT, "model.safetensors"))
base_size = os.path.getsize(os.path.join(BASE, "model.safetensors"))
print("weights bytes: fine-tune=%d base=%d same=%s" % (ft_size, base_size, ft_size == base_size))

# 1) Direct official load.
agent = laya.load(FT, device="cuda")
pdev = next(agent.model.parameters()).device
print("\ndirect laya.load -> agent.device:", agent.device, "| parameter.device:", pdev)
assert agent.device.type == "cuda" and pdev.type == "cuda", "not on CUDA"
del agent
torch.cuda.empty_cache()

# 2) Router with the built-in model name re-pointed at the directory.
router = Router(device="cuda", max_loaded=1, vega=False)
canonical = router.register(
    "multilingual", FT,
    description="UK/EN technical-diagnostics fine-tune of the multilingual checkpoint",
)
print("register ->", canonical, "| source:", router.models["multilingual"])
res = router.predict(
    "Під час компіляції виникає помилка Identifier not found, EXE не створюється.",
    QUESTIONS, model="multilingual",
)
print("routing.model:", res["routing"]["model"])
print("domain :", res["answers"]["domain"]["choice"],
      round(res["answers"]["domain"]["answer_confidence"], 4))
print("failure:", res["answers"]["failure"]["choice"],
      round(res["answers"]["failure"]["answer_confidence"], 4))
a2 = router._agents["multilingual"]
p2 = next(a2.model.parameters()).device
print("router agent current device after use:", torch.cuda.current_device(),
      "| parameters:", p2)
assert res["routing"]["model"] == "multilingual"
assert p2.type == "cuda"
print("\nVERIFY: OK")
