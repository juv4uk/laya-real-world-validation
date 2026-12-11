"""Model-free tests for the complete /health contract and request diagnostics."""
from __future__ import annotations

import sys
import time
import threading
import types
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

import serve_profiles  # noqa: E402
from serve_profiles import ProfileService  # noqa: E402

CONFIG = {
    "router": {
        "max_loaded": 1,
        "default": "laya-uk-tech-v1",
        "auto_load_default": False,
        "device": "cpu",
        "auto_task_detection": True,
    },
    "profiles": {
        "multilingual": {
            "source": "multilingual",
            "role": "general_default",
            "description": "Stock Laya multilingual checkpoint.",
            "enabled": True,
        },
        "laya-uk-tech-v1": {
            "source": "artifacts/laya-multilingual-uk-tech-v1",
            "role": "scoped_research",
            "description": "Seed-42 head-only fine-tune.",
            "enabled": True,
        },
        "laya-uk-tech-v1-seed43": {
            "source": "artifacts/laya-multilingual-uk-tech-v1-seed43",
            "role": "replication_control",
            "description": "Seed-43 control.",
            "enabled": False,
        },
    },
}


class FakeRouter:
    """Router replacement: proves ProfileService wiring without model/GPU."""

    def __init__(self, models, device, max_loaded, default, auto_task_detection):
        self.models = dict(models)
        self.device = device
        self.max_loaded = max_loaded
        self.default = default
        self.auto_task_detection = auto_task_detection
        self.loaded = []
        self.registered = sorted(models)

    def load(self, profile):
        raise RuntimeError("synthetic load failure")

    def unload(self, profile=None):
        self.loaded = []

    def predict(self, state, questions, model=None):
        return {"answers": {}}


def make_service() -> ProfileService:
    laya_module = types.ModuleType("laya")
    router_module = types.ModuleType("laya.router")
    router_module.Router = FakeRouter
    laya_module.router = router_module

    with patch.dict(sys.modules, {"laya": laya_module, "laya.router": router_module}):
        with patch.object(
            serve_profiles,
            "_load_questions",
            return_value={"domain": {}, "failure": {}},
        ):
            return ProfileService(
                CONFIG,
                device_override="cpu",
                auto_load_default=False,
                config_path="real_world/serving/profiles.yaml",
            )


def test_all_original_health_fields_remain() -> None:
    service = make_service()
    health = service.health()
    expected = {
        "max_loaded", "device", "default_profile", "auto_load_default",
        "load_error", "loaded", "registered", "profiles",
    }
    assert expected.issubset(health), f"missing original fields: {expected - set(health)}"


def test_profile_details_include_enabled_and_disabled_yaml_entries() -> None:
    service = make_service()
    health = service.health()
    details = health["profile_details"]

    assert set(details) == set(CONFIG["profiles"]), (
        "profile_details must include every configured entry, including disabled profiles"
    )
    assert details["laya-uk-tech-v1"] == {
        "source": "artifacts/laya-multilingual-uk-tech-v1",
        "role": "scoped_research",
        "description": "Seed-42 head-only fine-tune.",
        "enabled": True,
    }
    assert details["laya-uk-tech-v1-seed43"]["enabled"] is False
    assert details["laya-uk-tech-v1-seed43"]["role"] == "replication_control"


def test_router_still_receives_only_enabled_profiles() -> None:
    service = make_service()
    assert set(service.router.models) == {"multilingual", "laya-uk-tech-v1"}
    assert "laya-uk-tech-v1-seed43" not in service.profile_names


def test_auto_task_detection_is_read_only_and_visible() -> None:
    service = make_service()
    assert service.auto_task_detection is True
    assert service.router.auto_task_detection is True
    assert service.health()["auto_task_detection"] is True


def test_synthetic_load_error_is_returned_by_health() -> None:
    service = make_service()
    with patch.object(service, "_validate_local_checkpoint"):
        try:
            service.load("laya-uk-tech-v1")
        except RuntimeError as exc:
            assert "synthetic load failure" in str(exc)
        else:
            raise AssertionError("FakeRouter.load must fail for this test")
    assert "synthetic load failure" in service.health()["load_error"]


def test_http_counters_and_last_response_time_are_recorded() -> None:
    service = make_service()
    started_at = time.perf_counter() - 0.02
    service.record_http_response(200, started_at)
    health = service.health()
    assert health["requests_total"] == 1
    assert health["requests_failed"] == 0
    assert health["last_response_ms"] > 0

    service.record_http_response(500, time.perf_counter() - 0.01)
    health = service.health()
    assert health["requests_total"] == 2
    assert health["requests_failed"] == 1
    assert health["last_response_ms"] > 0


def test_metadata_does_not_fabricate_missing_yaml_keys() -> None:
    details = serve_profiles.build_profile_details({"partial": {"source": "multilingual"}})
    assert details == {"partial": {"source": "multilingual"}}


def test_predict_records_server_elapsed_time() -> None:
    service = make_service()
    service.router.predict = lambda state, questions, model: {"answers": {}}
    result = service.predict("laya-uk-tech-v1", "incident", {})
    assert result == {"answers": {}}
    assert service.last_response_ms is not None
    assert service.last_response_ms >= 0.0


def test_predict_records_time_when_router_raises() -> None:
    service = make_service()

    def fail(state, questions, model=None):
        raise RuntimeError("synthetic inference failure")

    service.router.predict = fail
    try:
        service.predict("laya-uk-tech-v1", "incident", {})
    except RuntimeError as exc:
        assert "synthetic inference failure" in str(exc)
    else:
        raise AssertionError("synthetic inference failure was not propagated")
    assert service.last_response_ms is not None
    assert service.last_response_ms >= 0.0


def test_server_diagnostics_are_reported() -> None:
    health = make_service().health()
    assert health["server_version"].startswith("LayaProfileServer/")
    assert health["requests_total"] == 0
    assert health["requests_failed"] == 0
    assert health["last_response_ms"] is None
    assert health["config_path"].endswith("profiles.yaml")


def main() -> int:
    tests = [
        value for name, value in sorted(globals().items())
        if name.startswith("test_") and callable(value)
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"\n{len(tests)} tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
