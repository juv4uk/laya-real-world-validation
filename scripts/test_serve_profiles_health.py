"""Offline tests for GET /health profile configuration metadata.

Uses a tiny fake Router; it does not import model weights or change inference.
Run: python scripts/test_serve_profiles_health.py
"""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "real_world" / "serving" / "serve_profiles.py"


def load_server_module():
    fake_common = types.ModuleType("rw_common")
    fake_common.load_yaml = lambda _path: {}

    fake_laya = types.ModuleType("laya")
    fake_laya.__path__ = []
    fake_router_module = types.ModuleType("laya.router")

    class FakeRouter:
        def __init__(self, models, device, max_loaded, default, auto_task_detection):
            self.models = dict(models)
            self.device = device
            self.max_loaded = max_loaded
            self.default = default
            self.auto_task_detection = auto_task_detection
            self.loaded = []
            self.registered = list(models)

        def load(self, profile):
            self.loaded = [profile]

        def unload(self, profile):
            self.loaded = []

        def predict(self, state, questions, model=None):
            return {"model": model, "answers": {}}

    fake_router_module.Router = FakeRouter
    fake_laya.router = fake_router_module
    sys.modules["laya"] = fake_laya
    sys.modules["laya.router"] = fake_router_module
    sys.modules["rw_common"] = fake_common

    spec = importlib.util.spec_from_file_location("tested_serve_profiles", SERVER)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load serving module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HealthMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = load_server_module()

    def make_service(self):
        config = {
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
                    "description": "Technical incidents profile",
                    "enabled": True,
                },
                "stock": {
                    "source": "multilingual",
                    "role": "general_default",
                    "description": "Untouched stock profile",
                    "enabled": True,
                },
                "control": {
                    "source": "artifacts/control",
                    "role": "replication_control",
                    "description": "Disabled control profile",
                    "enabled": False,
                },
                "minimal": {
                    "source": "multilingual",
                },
            },
        }
        return self.server.ProfileService(config, device_override="cpu", auto_load_default=False)

    def test_health_exposes_original_fields_and_metadata(self):
        service = self.make_service()
        health = service.health()

        original_fields = {
            "max_loaded", "device", "default_profile", "auto_load_default",
            "load_error", "loaded", "registered", "profiles",
        }
        self.assertTrue(original_fields.issubset(health))
        self.assertEqual(health["max_loaded"], 1)
        self.assertEqual(health["device"], "cpu")
        self.assertEqual(health["default_profile"], "tech")
        self.assertFalse(health["auto_load_default"])
        self.assertEqual(health["loaded"], [])
        self.assertEqual(health["profiles"], ["minimal", "stock", "tech"])
        self.assertEqual(health["auto_task_detection"], True)

        self.assertEqual(
            health["profile_details"]["tech"],
            {
                "source": "artifacts/tech",
                "role": "scoped_research",
                "description": "Technical incidents profile",
                "enabled": True,
            },
        )
        self.assertEqual(
            health["profile_details"]["control"],
            {
                "source": "artifacts/control",
                "role": "replication_control",
                "description": "Disabled control profile",
                "enabled": False,
            },
        )
        self.assertEqual(
            health["profile_details"]["minimal"],
            {"source": "multilingual"},
        )
        self.assertNotIn("enabled", health["profile_details"]["minimal"])

    def test_router_receives_the_same_task_detection_value(self):
        service = self.make_service()
        self.assertTrue(service.router.auto_task_detection)
        self.assertEqual(service.health()["auto_task_detection"], service.router.auto_task_detection)

    def test_synthetic_load_failure_remains_in_health(self):
        service = self.make_service()

        def fail_checkpoint(_profile):
            raise RuntimeError("synthetic checkpoint failure")

        service._validate_local_checkpoint = fail_checkpoint
        with self.assertRaises(RuntimeError):
            service.load("tech")

        self.assertEqual(
            service.health()["load_error"],
            "RuntimeError: synthetic checkpoint failure",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
