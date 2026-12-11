"""Перевірка /health: усі 8 полів плюс profile_details і auto_task_detection.

Запуск: python scripts/test_health_details.py

Тест не потребує laya, torch і GPU: він підставляє заглушку замість Router
і викликає СПРАВЖНІЙ метод ProfileService.health.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

from serve_profiles import ProfileService, build_profile_details  # noqa: E402

REQUIRED_HEALTH_FIELDS = {
    "max_loaded", "device", "default_profile", "auto_load_default",
    "load_error", "loaded", "registered", "profiles",
    "profile_details", "auto_task_detection",
    # Діагностика
    "server_version", "requests_total", "requests_failed",
    "last_response_ms", "config_path",
}

SPECS = {
    "multilingual": {
        "source": "multilingual", "role": "general_default",
        "description": "Stock Laya multilingual checkpoint. Untouched.", "enabled": True,
    },
    "laya-uk-tech-v1": {
        "source": "artifacts/laya-multilingual-uk-tech-v1", "role": "scoped_research",
        "description": "Seed-42 head-only fine-tune.", "enabled": True,
    },
    "laya-uk-tech-v1-seed43": {
        "source": "artifacts/laya-multilingual-uk-tech-v1-seed43",
        "role": "replication_control", "description": "Seed-43 control.", "enabled": False,
    },
}


def fake_service() -> SimpleNamespace:
    """Мінімальний об'єкт із тими самими полями, що й справжній сервіс."""
    service = SimpleNamespace(
        lock=threading.Lock(),
        metrics_lock=threading.Lock(),
        max_loaded=1,
        device="cuda",
        default_profile="laya-uk-tech-v1",
        auto_load_default=True,
        load_error=None,
        auto_task_detection=False,
        server_version="test",
        requests_total=0,
        requests_failed=0,
        last_response_ms=None,
        config_path="real_world/serving/profiles.yaml",
        profile_names=sorted(SPECS),
        profile_specs={k: v for k, v in SPECS.items() if v.get('enabled', True)},
        all_profile_specs=SPECS,
        router=SimpleNamespace(loaded=["laya-uk-tech-v1"],
                               registered=sorted(SPECS)),
    )
    service._diagnostics_snapshot = lambda: {
        "requests_total": service.requests_total,
        "requests_failed": service.requests_failed,
        "last_response_ms": service.last_response_ms,
        "config_path": service.config_path,
    }
    return service


def test_all_health_fields_present() -> None:
    payload = ProfileService.health(fake_service())
    missing = REQUIRED_HEALTH_FIELDS - set(payload)
    assert not missing, f"health is missing fields: {sorted(missing)}"


def test_profile_details_carry_metadata() -> None:
    payload = ProfileService.health(fake_service())
    details = payload["profile_details"]
    assert set(details) == set(SPECS), "every configured profile must be described"
    entry = details["laya-uk-tech-v1"]
    assert entry["role"] == "scoped_research"
    assert entry["description"].startswith("Seed-42")
    assert entry["enabled"] is True
    assert entry["source"] == "artifacts/laya-multilingual-uk-tech-v1"
    assert details["laya-uk-tech-v1-seed43"]["enabled"] is False


def test_missing_metadata_becomes_none_not_invented() -> None:
    details = build_profile_details({"bare": {"source": "x"}})
    assert details["bare"] == {
        "role": None, "description": None, "enabled": None, "source": "x",
    }, "absent metadata must be None, never invented"


def test_load_error_is_surfaced() -> None:
    service = fake_service()
    service.load_error = "RuntimeError: checkpoint incomplete"
    payload = ProfileService.health(service)
    assert payload["load_error"] == "RuntimeError: checkpoint incomplete", (
        "load_error must reach the client verbatim"
    )


def test_auto_task_detection_is_surfaced() -> None:
    service = fake_service()
    service.auto_task_detection = True
    assert ProfileService.health(service)["auto_task_detection"] is True


def test_diagnostics_fields_are_present() -> None:
    payload = ProfileService.health(fake_service())
    assert payload["server_version"], "server_version must not be empty"
    assert payload["requests_total"] == 0
    assert payload["requests_failed"] == 0
    assert payload["last_response_ms"] is None
    assert payload["config_path"].endswith("profiles.yaml")


def test_server_version_is_a_single_constant() -> None:
    import serve_profiles as module

    assert module.SERVER_VERSION.startswith("LayaProfileServer/"), (
        "the version must be one named constant, not a literal in the handler"
    )


def test_http_handler_updates_counters_and_last_response_time() -> None:
    from http.server import ThreadingHTTPServer
    from threading import Thread
    from urllib.error import HTTPError
    from urllib.request import urlopen

    module = sys.modules["serve_profiles"]
    service = fake_service()
    service.health = lambda: ProfileService.health(service)
    server = ThreadingHTTPServer(("127.0.0.1", 0), module.make_handler(service))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = "http://127.0.0.1:%d" % server.server_address[1]
    try:
        with urlopen(base + "/health", timeout=3) as response:
            assert response.status == 200
        try:
            urlopen(base + "/missing", timeout=3)
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("unknown route must return HTTP 404")

        snapshot = ProfileService.health(service)
        assert snapshot["requests_total"] == 2, snapshot
        assert snapshot["requests_failed"] == 1, snapshot
        assert snapshot["last_response_ms"] is not None, snapshot
        assert snapshot["last_response_ms"] >= 0, snapshot
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)


def main() -> int:
    tests = [value for name, value in sorted(globals().items())
             if name.startswith("test_") and callable(value)]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"\n{len(tests)} tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

