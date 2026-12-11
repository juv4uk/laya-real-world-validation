#!/usr/bin/env python3
"""Перевірка метаданих профілів, які /health віддає для TUI.

`/health` раніше віддавав лише імена профілів, тож TUI фізично не міг
показати роль, опис чи прапорець enabled. Тест фіксує форму нового поля
`profile_details` і те, що воно читає profiles.yaml без обчислень.

Запуск:  python scripts/test_health_profile_details.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

import serve_profiles as sp  # noqa: E402

REQUIRED_KEYS = {"source", "role", "description", "enabled"}
failures = []


def check(condition, message):
    if not condition:
        failures.append(message)


# 1. Форма: кожен запис має рівно чотири ключі.
details = sp.build_profile_details({
    "a": {"source": "s", "role": "r", "description": "d", "enabled": True},
})
check(set(details["a"]) == REQUIRED_KEYS,
      "profile_details entries must carry %s, got %s" % (REQUIRED_KEYS, set(details["a"])))
check(details["a"]["enabled"] is True, "enabled must stay a boolean")

# 2. Вимкнені профілі мусять бути присутні: 'enabled: false' — це інформація.
details = sp.build_profile_details({
    "on": {"source": "s", "role": "r", "description": "d", "enabled": True},
    "off": {"source": "s", "role": "r", "description": "d", "enabled": False},
})
check("off" in details, "disabled profiles must be listed, not dropped")
check(details["off"]["enabled"] is False, "disabled profile must report enabled=false")

# 3. Відсутні поля не валять сервіс: порожній рядок і типове enabled=true.
details = sp.build_profile_details({"bare": {}})
check(details["bare"]["source"] == "", "missing source must default to empty string")
check(details["bare"]["enabled"] is True, "missing enabled must default to true")
details = sp.build_profile_details({"null": None})
check(details["null"]["role"] == "", "a null spec must not raise")

# 4. Реальний profiles.yaml: три профілі, seed43 вимкнений.
import yaml  # noqa: E402

config = yaml.safe_load((ROOT / "real_world" / "serving" / "profiles.yaml").read_text(encoding="utf-8"))
real = sp.build_profile_details(config["profiles"])
check(len(real) == 3, "profiles.yaml declares three profiles, got %d" % len(real))
check(real["laya-uk-tech-v1-seed43"]["enabled"] is False,
      "seed43 is the replication control and must stay disabled")
check(real["laya-uk-tech-v1"]["role"] == "scoped_research",
      "laya-uk-tech-v1 role must be read from the file, not computed")
check(real["multilingual"]["role"] == "general_default",
      "multilingual role must be read from the file")
check(all(entry["description"] for entry in real.values()),
      "every declared profile must keep its description")

# 5. auto_task_detection читається з секції router.
check(config["router"]["auto_task_detection"] is False,
      "auto_task_detection must come from router config")

if failures:
    for failure in failures:
        print("FAIL " + failure)
    print("\nHEALTH-PROFILE-DETAILS: %d помилок" % len(failures))
    sys.exit(1)

print("профілів у profiles.yaml: %d" % len(real))
for name, entry in sorted(real.items()):
    print("  %-28s role=%-18s enabled=%s" % (name, entry["role"], entry["enabled"]))
print("\nHEALTH-PROFILE-DETAILS-OK")
