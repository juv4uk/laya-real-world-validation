"""Regression tests for the read-only /health profile metadata contract.

The Router is replaced with a tiny test double: this verifies the service's
configuration/API projection without loading Laya, checkpoints, or GPU weights.
"""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))

SPEC = importlib.util.spec_from_file_location(
    "laya_profile_server_under_test",
    ROOT / "real_world" / "serving" / "serve_profiles.py",
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot import real_world/serving/serve_profiles.py")
SERVER = importlib.util.module_from_spec(SPEC)
# Keep this contract test independent of PyYAML and the model runtime.
rw_common_stub = types.ModuleType("rw_common")
rw_common_stub.load_yaml = lambda _path: {}
with patch.dict(sys.modules, {"rw_common": rw_common_stub}):
    SPEC.loader.exec_module(SERVER)


class StubRouter:
    def __init__(self, **kwargs):
        self.loaded = []
        self.registered = sorted(kwargs["models"])
        self.kwargs = kwargs


class ProfileHealthMetadataTests(unittest.TestCase):
    def test_health_exposes_all_profile_metadata_without_registering_disabled_profiles(self):
        config = {
            "router": {
                "default": "tech",
                "max_loaded": 1,
                "auto_load_default": False,
                "device": "cpu",
                "auto_task_detection": True,
            },
            "profiles": {
                "tech": {
                    "source": "artifacts/tech",
                    "role": "scoped_research",
                    "description": "Technical fine-tune",
                    "enabled": True,
                },
                "control": {
                    "source": "artifacts/control",
                    "role": "replication_control",
                    "description": "Disabled control profile",
                    "enabled": False,
                },
            },
        }
        laya_module = types.ModuleType("laya")
        laya_module.__path__ = []
        router_module = types.ModuleType("laya.router")
        router_module.Router = StubRouter
        laya_module.router = router_module

        with patch.dict(sys.modules, {"laya": laya_module, "laya.router": router_module}):
            with patch.object(SERVER, "_load_questions", return_value={"domain": {}}):
                service = SERVER.ProfileService(config)

        health = service.health()
        self.assertEqual(health["auto_task_detection"], True)
        self.assertEqual(health["profiles"], ["tech"])
        self.assertEqual(health["registered"], ["tech"])
        self.assertEqual(
            health["profile_details"],
            {
                "tech": {
                    "source": "artifacts/tech",
                    "role": "scoped_research",
                    "description": "Technical fine-tune",
                    "enabled": True,
                },
                "control": {
                    "source": "artifacts/control",
                    "role": "replication_control",
                    "description": "Disabled control profile",
                    "enabled": False,
                },
            },
        )
        self.assertIs(service.router.kwargs["auto_task_detection"], True)

        # A failed load must keep the real exception text available from /health.
        with patch.object(
            service, "_validate_local_checkpoint",
            side_effect=FileNotFoundError("synthetic failure fixture"),
        ):
            with self.assertRaises(FileNotFoundError):
                service.load("tech")
        self.assertIn("synthetic failure fixture", service.health()["load_error"])


if __name__ == "__main__":
    unittest.main()
