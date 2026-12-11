"""Model-free contract tests for read-only /health configuration metadata."""
from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

import serve_profiles  # noqa: E402


class FakeRouter:
    def __init__(self, models, device, max_loaded, default, auto_task_detection):
        self.models = models
        self.device = device
        self.max_loaded = max_loaded
        self.default = default
        self.auto_task_detection = auto_task_detection
        self.loaded = []
        self.registered = len(models)

    def load(self, profile):
        raise RuntimeError("synthetic load failure")


def main() -> None:
    config = {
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
                "description": "Ukrainian/English technical incidents.",
                "enabled": True,
            },
            "laya-uk-tech-v1-seed43": {
                "source": "artifacts/laya-multilingual-uk-tech-v1-seed43",
                "role": "replication_control",
                "description": "Control replication.",
                "enabled": False,
            },
        },
    }

    laya_module = types.ModuleType("laya")
    router_module = types.ModuleType("laya.router")
    router_module.Router = FakeRouter
    laya_module.router = router_module
    with patch.dict(sys.modules, {"laya": laya_module, "laya.router": router_module}):
        with patch.object(serve_profiles, "_load_questions", return_value={"domain": {}}):
            service = serve_profiles.ProfileService(config, auto_load_default=False)

    health = service.health()
    assert health["auto_task_detection"] is True
    assert service.router.auto_task_detection is True
    assert health["registered"] == 2
    assert health["profiles"] == ["laya-uk-tech-v1", "multilingual"]

    details = health["profile_details"]
    assert set(details) == {"multilingual", "laya-uk-tech-v1", "laya-uk-tech-v1-seed43"}
    assert details["laya-uk-tech-v1"] == {
        "source": "artifacts/laya-multilingual-uk-tech-v1",
        "role": "scoped_research",
        "description": "Ukrainian/English technical incidents.",
        "enabled": True,
    }
    assert details["laya-uk-tech-v1-seed43"]["enabled"] is False
    assert details["laya-uk-tech-v1-seed43"]["role"] == "replication_control"

    # Exercise the failed-load branch without touching model files or GPU.
    with patch.object(service, "_validate_local_checkpoint"):
        try:
            service.load("laya-uk-tech-v1")
        except RuntimeError as exc:
            assert "synthetic load failure" in str(exc)
        else:
            raise AssertionError("synthetic load failure was not propagated")
    assert "synthetic load failure" in service.health()["load_error"]

    expected_existing = {
        "max_loaded", "device", "default_profile", "auto_load_default",
        "load_error", "loaded", "registered", "profiles",
    }
    assert expected_existing.issubset(health), "existing /health fields must remain intact"
    print("ProfileService /health metadata contract: PASS")


if __name__ == "__main__":
    main()
