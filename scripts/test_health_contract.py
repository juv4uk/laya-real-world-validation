"""Contract test for the /health payload the TUI depends on.

The serving module imports the real `laya` package, which needs model weights.
The health payload does not: it only reflects configuration. So this test
installs a stub `laya` module before importing the server and then checks the
payload shape against the actual profiles.yaml.

Run: python scripts/test_health_contract.py
"""
from __future__ import annotations

try:  # the serving module imports rw_common, which imports PyYAML
    import yaml  # noqa: F401
except ImportError:  # pragma: no cover - environment guard
    raise SystemExit(
        "PyYAML is required by real_world/serving/rw_common.py.\n"
        "Install it first: python -m pip install pyyaml"
    )

import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVING = ROOT / "real_world" / "serving"
CONFIG = SERVING / "profiles.yaml"


class _StubRouter:
    """Minimal stand-in for laya.router.Router.

    It records the arguments it was given so the test can prove the server
    still passes the router settings through unchanged.
    """

    last_kwargs: dict = {}

    def __init__(self, **kwargs):
        _StubRouter.last_kwargs = dict(kwargs)
        self._loaded: list = []
        self._registered = list(kwargs.get("models", {}))
        self._default = kwargs.get("default")
        self._auto_task_detection = kwargs.get("auto_task_detection", False)

    @property
    def loaded(self):
        return self._loaded

    @property
    def registered(self):
        return self._registered

    def load(self, name):
        self._loaded = [name]
        return {"loaded": name}

    def unload(self, name=None):
        self._loaded = []
        return {"unloaded": name}

    def predict(self, state, questions, model=None):
        return {"answers": {}}


def _install_stub() -> None:
    laya = types.ModuleType("laya")
    router = types.ModuleType("laya.router")
    router.Router = _StubRouter
    laya.router = router
    sys.modules["laya"] = laya
    sys.modules["laya.router"] = router


def _load_service():
    _install_stub()
    sys.path.insert(0, str(SERVING))
    try:
        import serve_profiles  # noqa: WPS433 (import after stub install)
    finally:
        sys.path.pop(0)
    config = serve_profiles.load_yaml(CONFIG)
    service = serve_profiles.ProfileService(
        config, device_override=None, auto_load_default=False,
        config_path=str(CONFIG),
    )
    return serve_profiles, service


def test_original_fields_present() -> None:
    _, service = _load_service()
    payload = service.health()
    original = {
        "max_loaded", "device", "default_profile", "auto_load_default",
        "load_error", "loaded", "registered", "profiles",
    }
    missing = original - set(payload)
    assert not missing, f"/health lost original fields: {sorted(missing)}"
    assert payload["max_loaded"] == 1, payload["max_loaded"]
    assert isinstance(payload["profiles"], list) and payload["profiles"]


def test_new_fields_present() -> None:
    _, service = _load_service()
    payload = service.health()
    for field in ("profile_details", "auto_task_detection", "server_version",
                  "profiles_config_path"):
        assert field in payload, f"/health must expose {field}"
    assert isinstance(payload["auto_task_detection"], bool)
    assert payload["server_version"].startswith("LayaProfileServer/")
    assert payload["profiles_config_path"].endswith("profiles.yaml")


def test_profile_details_match_yaml() -> None:
    serve_profiles, service = _load_service()
    payload = service.health()
    details = payload["profile_details"]

    assert set(details) == set(payload["profiles"]), (
        "profile_details must cover exactly the enabled profiles"
    )

    raw = serve_profiles.load_yaml(CONFIG)["profiles"]
    for name, entry in details.items():
        for field in serve_profiles.PROFILE_DETAIL_FIELDS:
            assert field in entry, f"{name}: missing {field}"
        spec = raw[name]
        # Values must come from the YAML, not from a default invented here.
        assert entry["role"] == str(spec.get("role", "")), name
        assert entry["description"] == str(spec.get("description", "")), name
        assert entry["enabled"] is bool(spec.get("enabled", True)), name
        assert entry["source"] == str(spec.get("source", "")), name


def test_profile_details_do_not_invent_values() -> None:
    """A profile without metadata reports empty strings, never a guess."""
    _install_stub()
    sys.path.insert(0, str(SERVING))
    try:
        import serve_profiles
    finally:
        sys.path.pop(0)

    config = {
        "router": {"max_loaded": 1, "default": "bare"},
        "profiles": {"bare": {"source": "bare", "enabled": True}},
    }
    service = serve_profiles.ProfileService(config, auto_load_default=False)
    entry = service.health()["profile_details"]["bare"]
    assert entry["role"] == "", entry
    assert entry["description"] == "", entry
    assert entry["source"] == "bare", entry
    assert entry["enabled"] is True, entry


def test_router_still_receives_auto_task_detection() -> None:
    """Adding the field to /health must not change what Router is given."""
    _install_stub()
    sys.path.insert(0, str(SERVING))
    try:
        import serve_profiles
    finally:
        sys.path.pop(0)

    config = serve_profiles.load_yaml(CONFIG)
    serve_profiles.ProfileService(config, auto_load_default=False)
    assert _StubRouter.last_kwargs.get("auto_task_detection") is False
    assert _StubRouter.last_kwargs.get("max_loaded") == 1
    assert _StubRouter.last_kwargs.get("device")


def test_health_is_json_serialisable() -> None:
    _, service = _load_service()
    text = json.dumps(service.health(), ensure_ascii=False)
    assert "profile_details" in text
    assert json.loads(text)["max_loaded"] == 1


def main() -> int:
    tests = [value for name, value in sorted(globals().items())
             if name.startswith("test_") and callable(value)]
    failures = 0
    for test in tests:
        try:
            test()
            print(f"PASS {test.__name__}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {test.__name__}: {exc}")
    print(f"\n{len(tests) - failures}/{len(tests)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
