"""Pure unit tests for the read-only /health profile metadata fields.

These tests do not import or initialize Laya, Router, checkpoints, weights or CUDA.
Run with: python scripts/test_profile_health_metadata.py
"""
from __future__ import annotations

import sys
import threading
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

# The health unit tests never call load_yaml. Stub rw_common so this test stays
# stdlib-only on the FPC CI runner, where PyYAML is intentionally not installed.
fake_common = types.ModuleType("rw_common")
fake_common.load_yaml = lambda _path: {}
sys.modules.setdefault("rw_common", fake_common)

from serve_profiles import (  # noqa: E402
    ProfileService,
    _auto_task_detection,
    _profile_details,
)


class RouterStub:
    @property
    def loaded(self):
        return ["laya-uk-tech-v1"]

    @property
    def registered(self):
        return ["multilingual", "laya-uk-tech-v1"]


class ProfileHealthMetadataTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "router": {
                "max_loaded": 1,
                "default": "laya-uk-tech-v1",
                "auto_load_default": True,
                "auto_task_detection": True,
                "device": "cpu",
            },
            "profiles": {
                "multilingual": {
                    "source": "multilingual",
                    "role": "general_default",
                    "description": "Stock checkpoint.",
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
                    "description": "Seed-43 control replication.",
                    "enabled": False,
                },
            },
        }

    def test_profile_metadata_is_copied_verbatim_for_every_configured_profile(self):
        details = _profile_details(self.config)
        self.assertEqual(set(details), set(self.config["profiles"]))
        self.assertEqual(
            details["laya-uk-tech-v1"],
            self.config["profiles"]["laya-uk-tech-v1"],
        )
        self.assertEqual(
            details["laya-uk-tech-v1-seed43"],
            self.config["profiles"]["laya-uk-tech-v1-seed43"],
        )
        self.assertFalse(details["laya-uk-tech-v1-seed43"]["enabled"])

    def test_metadata_does_not_invent_missing_values(self):
        config = {"profiles": {"minimal": {"source": "minimal-checkpoint"}}}
        self.assertEqual(_profile_details(config), {
            "minimal": {"source": "minimal-checkpoint"}
        })

    def test_auto_task_detection_is_reported_from_router_config(self):
        self.assertTrue(_auto_task_detection(self.config))
        self.assertFalse(_auto_task_detection({"router": {}}))
        self.assertFalse(_auto_task_detection({"router": {"auto_task_detection": False}}))

    def test_health_adds_metadata_without_changing_existing_fields(self):
        service = ProfileService.__new__(ProfileService)
        service.lock = threading.Lock()
        service.max_loaded = 1
        service.device = "cpu"
        service.default_profile = "laya-uk-tech-v1"
        service.auto_load_default = True
        service.auto_task_detection = _auto_task_detection(self.config)
        service.profile_details = _profile_details(self.config)
        service.load_error = "FileNotFoundError: synthetic missing checkpoint"
        service.profile_names = ["multilingual", "laya-uk-tech-v1"]
        service.router = RouterStub()

        payload = service.health()
        for key in (
            "max_loaded", "device", "default_profile", "auto_load_default",
            "load_error", "loaded", "registered", "profiles",
        ):
            self.assertIn(key, payload)
        self.assertEqual(payload["load_error"],
                         "FileNotFoundError: synthetic missing checkpoint")
        self.assertEqual(payload["registered"], RouterStub.registered.fget(service.router))
        self.assertEqual(payload["profile_details"], _profile_details(self.config))
        self.assertTrue(payload["auto_task_detection"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
