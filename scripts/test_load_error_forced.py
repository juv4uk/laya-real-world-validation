"""load_error мусить з'являтися від СПРАВЖНЬОЇ невдачі, а не від підстановки.

Навіщо. Критерій приймання: «load_error видно завжди, коли він не порожній —
перевірити штучною помилкою». Наявний test_health_details.py ставить
service.load_error вручну, тобто доводить лише, що поле доходить до клієнта.

Цей файл доводить інше: коли завантаження справді падає, бекенд сам записує
причину в load_error, і вона доходить до /health незміненою.

Запуск:
    python scripts/test_load_error_forced.py

Не потребує laya, torch, ваг і мережі: Router підмінюється заглушкою, а
невдача виникає на перевірці локального чекпойнта.
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module():
    laya = types.ModuleType("laya")

    class Router:
        def __init__(self, **kwargs):
            self.loaded = []
            self.registered = list(kwargs.get("models", {}))

        def load(self, profile):
            self.loaded = [profile]

        def unload(self, profile=None):
            self.loaded = []

    router_module = types.ModuleType("laya.router")
    router_module.Router = Router
    laya.router = router_module
    sys.modules["laya"] = laya
    sys.modules["laya.router"] = router_module

    spec = importlib.util.spec_from_file_location(
        "serve_profiles", ROOT / "real_world" / "serving" / "serve_profiles.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def broken_config() -> dict:
    """Конфігурація, у якої локальний чекпойнт наперед відсутній."""
    return {
        "router": {
            "max_loaded": 1,
            "default": "missing-checkpoint",
            "auto_load_default": True,
            "device": "cpu",
            "auto_task_detection": False,
        },
        "profiles": {
            "missing-checkpoint": {
                "source": "artifacts/this-checkpoint-does-not-exist",
                "role": "scoped_research",
                "description": "Профіль, чий чекпойнт навмисно відсутній.",
                "enabled": True,
            }
        },
    }


def main() -> int:
    module = load_module()
    service = module.ProfileService(broken_config())

    health = service.health()
    error = health["load_error"]

    assert error, (
        "load_error порожній після справжньої невдачі завантаження — "
        "користувач знову побачить «не завантажилось» без причини"
    )
    print(f"load_error: {error}")

    # Причина мусить бути САМЕ та, що сталася, а не загальне «помилка».
    assert "FileNotFoundError" in error, (
        f"load_error не називає тип винятку: {error!r}"
    )
    assert "does not exist" in error or "incomplete" in error, (
        f"load_error не називає причину: {error!r}"
    )
    assert "missing-checkpoint" in error, (
        f"load_error не називає профіль: {error!r}"
    )

    # Нічого не завантажилось — і це видно.
    assert health["loaded"] == [], f"після невдачі loaded мусить бути порожній: {health['loaded']}"

    # Помилка не ламає решту полів: панель мусить показати й стан.
    for field in ("device", "max_loaded", "default_profile", "profiles"):
        assert field in health, f"після невдачі зникло поле {field}"

    print(f"loaded: {health['loaded']}")
    print(f"default_profile: {health['default_profile']}")
    print("LOAD_ERROR_FORCED=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
