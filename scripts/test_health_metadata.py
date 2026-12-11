"""Unit checks for metadata added to the read-only /health response."""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "real_world" / "serving" / "serve_profiles.py"
SPEC = importlib.util.spec_from_file_location("laya_serve_profiles_test", SERVER)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
# The test targets ProfileService.health(), not YAML parsing or external Laya.
# Stub rw_common and the Router dependency so CI needs no model/runtime packages.
rw_common_stub = types.ModuleType("rw_common")
rw_common_stub.load_yaml = lambda path: {}
with patch.dict(sys.modules, {"rw_common": rw_common_stub}):
    SPEC.loader.exec_module(MODULE)


class FakeRouter:
    def __init__(self, models, device, max_loaded, default, auto_task_detection):
        self.loaded = []
        self.registered = sorted(models)
        self.auto_task_detection = auto_task_detection

    def load(self, profile):
        self.loaded = [profile]

    def unload(self, profile=None):
        self.loaded = []


class HealthMetadataTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "router": {
                "max_loaded": 1,
                "default": "tech",
                "auto_load_default": False,
                "device": "cpu",
                "auto_task_detection": True,
            },
            "profiles": {
                "tech": {
                    "source": "artifacts/tech",
                    "role": "scoped_research",
                    "description": "Technical incidents profile.",
                    "enabled": True,
                },
                "control": {
                    "source": "artifacts/control",
                    "role": "replication_control",
                    "description": "Disabled control profile.",
                    "enabled": False,
                },
            },
        }

    def _service(self):
        laya_module = types.ModuleType("laya")
        router_module = types.ModuleType("laya.router")
        router_module.Router = FakeRouter
        with patch.dict(sys.modules, {"laya": laya_module, "laya.router": router_module}):
            return MODULE.ProfileService(self.config, auto_load_default=False)

    def test_health_exposes_all_configured_profile_metadata(self):
        service = self._service()
        health = service.health()

        self.assertEqual(health["profiles"], ["tech"])
        self.assertEqual(health["profile_details"]["tech"], {
            "source": "artifacts/tech",
            "role": "scoped_research",
            "description": "Technical incidents profile.",
            "enabled": True,
        })
        self.assertEqual(health["profile_details"]["control"], {
            "source": "artifacts/control",
            "role": "replication_control",
            "description": "Disabled control profile.",
            "enabled": False,
        })
        self.assertIs(health["auto_task_detection"], True)

    def test_health_preserves_synthetic_load_error(self):
        service = self._service()
        service.load_error = "FileNotFoundError: synthetic checkpoint failure"
        health = service.health()

        self.assertEqual(
            health["load_error"],
            "FileNotFoundError: synthetic checkpoint failure",
        )
        self.assertEqual(health["device"], "cpu")
        self.assertEqual(health["max_loaded"], 1)
        self.assertEqual(health["loaded"], [])
        self.assertEqual(health["default_profile"], "tech")
        self.assertIs(health["auto_load_default"], False)
        self.assertEqual(health["registered"], ["tech"])
        self.assertEqual(health["profiles"], ["tech"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
