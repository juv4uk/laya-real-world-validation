"""Offline /health metadata and HTTP diagnostics tests (no model or GPU)."""
from __future__ import annotations

import json
import sys
import threading
import types
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

from serve_profiles import ProfileService, build_profile_details, make_handler  # noqa: E402


SPECS = {
    "multilingual": {
        "source": "multilingual", "role": "general_default",
        "description": "Stock multilingual model", "enabled": True,
    },
    "laya-uk-tech-v1": {
        "source": "artifacts/laya-multilingual-uk-tech-v1",
        "role": "scoped_research", "description": "Seed-42 head-only fine-tune.",
        "enabled": True,
    },
    "laya-uk-tech-v1-seed43": {
        "source": "artifacts/laya-multilingual-uk-tech-v1-seed43",
        "role": "replication_control", "description": "Seed-43 control.",
        "enabled": False,
    },
    "legacy-minimal": {"source": "multilingual"},
}


class FakeRouter:
    def __init__(self, models, device, max_loaded, default, auto_task_detection):
        self.models = dict(models)
        self.device = device
        self.max_loaded = max_loaded
        self.default = default
        self.auto_task_detection = auto_task_detection
        self.loaded = []
        self.registered = sorted(models)

    def load(self, profile):
        self.loaded = [profile]

    def unload(self, profile=None):
        self.loaded = []

    def predict(self, state, questions, model=None):
        return {"model": model, "answers": {}}


def install_fake_laya() -> None:
    laya = types.ModuleType("laya")
    laya.__path__ = []
    router = types.ModuleType("laya.router")
    router.Router = FakeRouter
    laya.router = router
    sys.modules["laya"] = laya
    sys.modules["laya.router"] = router


def make_service() -> ProfileService:
    install_fake_laya()
    config = {
        "router": {
            "max_loaded": 1, "default": "laya-uk-tech-v1",
            "auto_load_default": False, "device": "cpu",
            "auto_task_detection": True,
        },
        "profiles": SPECS,
    }
    return ProfileService(
        config, device_override="cpu", auto_load_default=False,
        config_path="/tmp/laya-test/profiles.yaml",
    )


def test_health_fields_and_disabled_profile_metadata() -> None:
    service = make_service()
    health = service.health()
    original = {
        "max_loaded", "device", "default_profile", "auto_load_default",
        "load_error", "loaded", "registered", "profiles",
    }
    added = {
        "profile_details", "auto_task_detection", "server_version",
        "requests_total", "requests_failed", "last_response_ms", "config_path",
    }
    assert original.issubset(health), sorted(original - set(health))
    assert added.issubset(health), sorted(added - set(health))
    assert health["device"] == "cpu"
    assert health["auto_task_detection"] is True
    assert set(health["profile_details"]) == set(SPECS)
    assert health["profile_details"]["laya-uk-tech-v1"]["source"] == (
        "artifacts/laya-multilingual-uk-tech-v1"
    )
    assert health["profile_details"]["laya-uk-tech-v1-seed43"]["enabled"] is False
    assert health["profile_details"]["legacy-minimal"] == {"source": "multilingual"}


def test_profile_details_copy_only_configured_keys() -> None:
    assert build_profile_details({"partial": {"source": "x"}}) == {
        "partial": {"source": "x"}
    }


def test_real_profile_load_failure_is_visible_in_health() -> None:
    service = make_service()

    def fail_checkpoint(_profile: str) -> None:
        raise RuntimeError("synthetic checkpoint failure")

    service._validate_local_checkpoint = fail_checkpoint
    try:
        service.load("laya-uk-tech-v1")
    except RuntimeError as exc:
        assert str(exc) == "synthetic checkpoint failure"
    else:
        raise AssertionError("ProfileService.load() did not raise")
    assert service.health()["load_error"] == (
        "RuntimeError: synthetic checkpoint failure"
    )


def test_router_receives_unchanged_auto_task_detection() -> None:
    service = make_service()
    assert service.router.auto_task_detection is True
    assert service.health()["auto_task_detection"] is True


def test_http_counters_and_last_response_time_are_live() -> None:
    service = make_service()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(service))
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    url = "http://127.0.0.1:%d" % server.server_port
    try:
        with urllib.request.urlopen(url + "/health", timeout=3) as response:
            first = json.loads(response.read().decode("utf-8"))
        assert first["requests_total"] == 1
        assert first["requests_failed"] == 0
        assert isinstance(first["last_response_ms"], (int, float))
        assert first["last_response_ms"] >= 0

        try:
            urllib.request.urlopen(url + "/missing", timeout=3)
        except urllib.error.HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("unknown route should return 404")

        with urllib.request.urlopen(url + "/health", timeout=3) as response:
            final = json.loads(response.read().decode("utf-8"))
        assert final["requests_total"] == 3
        assert final["requests_failed"] == 1
        assert final["last_response_ms"] is not None
        assert final["config_path"] == "/tmp/laya-test/profiles.yaml"
        assert "laya-uk-tech-v1-seed43" in final["profile_details"]
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)


def test_version_is_a_single_constant() -> None:
    import serve_profiles
    assert serve_profiles.SERVER_VERSION.startswith("LayaProfileServer/")


def main() -> int:
    tests = [value for name, value in sorted(globals().items())
             if name.startswith("test_") and callable(value)]
    for test in tests:
        test()
        print("PASS %s" % test.__name__)
    print("\n%d tests passed" % len(tests))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
