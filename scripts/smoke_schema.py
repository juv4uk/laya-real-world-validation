"""One-off smoke test: canonical schema on the *multilingual* checkpoint, pinned.

The router auto-selects `english` for English text, so every call here passes
model="multilingual" explicitly. Reports parameter device and VRAM.
"""
import json
import sys
import traceback

import torch
from laya import Router

sys.path.insert(0, "scripts")
from schema import QUESTIONS  # noqa: E402

router = Router(device="cuda", max_loaded=1, vega=False)

samples = {
    "uk": "Під час компіляції виникає помилка E2003: Identifier not found. "
          "Виконуваний файл не створюється, програму ще не запускали.",
    "uk-en": "У формі Lazarus кнопка Save видима, але GUI Click event та обробник OnClick "
             "не викликаються. Решта програми працює.",
    "en": "The computer is connected to the network, but DNS resolution fails and the "
          "server hostname cannot be turned into an IP address.",
}

for lang, state in samples.items():
    try:
        result = router.predict(state, QUESTIONS, model="multilingual")
        model = result["routing"]["model"]
        agent = router._agents[model]
        pdev = next(agent.model.parameters()).device
        print("\n===", lang, "===")
        print("model:", model, "| agent.device:", agent.device, "| params:", pdev)
        print("domain :", result["answers"]["domain"]["choice"],
              round(result["answers"]["domain"]["answer_confidence"], 4))
        print("failure:", result["answers"]["failure"]["choice"],
              round(result["answers"]["failure"]["answer_confidence"], 4))
    except Exception:
        traceback.print_exc()

torch.cuda.synchronize()
print("\nVRAM allocated MiB:", round(torch.cuda.memory_allocated() / 1024**2))
print("VRAM peak MiB:", round(torch.cuda.max_memory_allocated() / 1024**2))
print("VRAM reserved MiB:", round(torch.cuda.memory_reserved() / 1024**2))
