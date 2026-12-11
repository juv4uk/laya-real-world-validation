"""Pure contract tests for the extra read-only /health metadata."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER_PATH = ROOT / "real_world" / "serving" / "serve_profiles.py"
SPEC = importlib.util.spec_from_file_location("laya_profile_server_test", SERVER_PATH)
assert SPEC is not None and SPEC.loader is not None
SERVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SERVER)


def test_profile_details_expose_yaml_fields_for_enabled_and_disabled_profiles():
    config = {
        "alpha": {
            "source": "artifacts/alpha",
            "role": "scoped_research",
            "description": "Alpha checkpoint",
            "enabled": True,
        },
        "replication": {
            "source": "artifacts/replication",
            "role": "replication_control",
            "description": "Disabled control",
            "enabled": False,
        },
    }
    result = SERVER._profile_details(config)
    assert result == config
    assert result["replication"]["enabled"] is False


def test_profile_details_do_not_invent_missing_source_metadata():
    result = SERVER._profile_details({"minimal": {"source": "multilingual"}})
    assert result == {"minimal": {"source": "multilingual"}}
    assert "enabled" not in result["minimal"], "missing YAML keys must not be fabricated"


def test_auto_task_detection_is_read_from_router_config():
    assert SERVER._auto_task_detection({"auto_task_detection": True}) is True
    assert SERVER._auto_task_detection({"auto_task_detection": False}) is False
    assert SERVER._auto_task_detection({}) is False


def test_current_profiles_yaml_is_fully_represented():
    from rw_common import load_yaml

    config = load_yaml(str(ROOT / "real_world" / "serving" / "profiles.yaml"))
    details = SERVER._profile_details(config["profiles"])
    assert set(details) == set(config["profiles"])
    for name, raw in config["profiles"].items():
        assert details[name]["source"] == raw["source"]
        assert details[name]["role"] == raw["role"]
        assert details[name]["description"] == raw["description"]
        assert details[name]["enabled"] is raw["enabled"]
    assert SERVER._auto_task_detection(config["router"]) is config["router"]["auto_task_detection"]


if __name__ == "__main__":
    test_profile_details_expose_yaml_fields_for_enabled_and_disabled_profiles()
    test_profile_details_do_not_invent_missing_source_metadata()
    test_auto_task_detection_is_read_from_router_config()
    test_current_profiles_yaml_is_fully_represented()
    print("Profile /health metadata contract: PASS")
