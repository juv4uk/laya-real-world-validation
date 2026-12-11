"""Unit tests for the read-only profile metadata surfaced by GET /health."""
from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "serving"))

from serve_profiles import ProfileService, _profile_details  # noqa: E402


class ProfileHealthTests(unittest.TestCase):
    def test_profile_details_preserves_configured_metadata_including_disabled(self):
        details = _profile_details({
            "tech": {
                "source": "artifacts/tech",
                "role": "scoped_research",
                "description": "Technical incidents only.",
                "enabled": True,
            },
            "control": {
                "source": "artifacts/control",
                "role": "replication_control",
                "description": "Seed control.",
                "enabled": False,
            },
        })
        self.assertEqual(details, {
            "tech": {
                "source": "artifacts/tech",
                "role": "scoped_research",
                "description": "Technical incidents only.",
                "enabled": True,
            },
            "control": {
                "source": "artifacts/control",
                "role": "replication_control",
                "description": "Seed control.",
                "enabled": False,
            },
        })

    def test_missing_enabled_defaults_to_true_and_unknown_metadata_is_null(self):
        self.assertEqual(_profile_details({"minimal": {"source": "multilingual"}}), {
            "minimal": {
                "source": "multilingual",
                "role": None,
                "description": None,
                "enabled": True,
            }
        })

    def test_health_keeps_existing_fields_and_adds_config_values(self):
        service = object.__new__(ProfileService)
        service.lock = threading.Lock()
        service.max_loaded = 1
        service.device = "cuda"
        service.default_profile = "tech"
        service.auto_load_default = True
        service.load_error = "FileNotFoundError: synthetic fixture"
        service.profile_names = ["tech"]
        service.profile_details = _profile_details({
            "tech": {
                "source": "artifacts/tech",
                "role": "scoped_research",
                "description": "Technical incidents only.",
                "enabled": True,
            },
            "disabled-control": {
                "source": "artifacts/control",
                "role": "replication_control",
                "description": "Disabled control.",
                "enabled": False,
            },
        })
        service.auto_task_detection = False
        service.router = SimpleNamespace(
            loaded=["tech"],
            registered=["tech", "multilingual"],
        )

        result = service.health()
        for field in (
            "max_loaded", "device", "default_profile", "auto_load_default",
            "load_error", "loaded", "registered", "profiles",
        ):
            self.assertIn(field, result)
        self.assertEqual(result["load_error"], "FileNotFoundError: synthetic fixture")
        self.assertEqual(result["profile_details"], service.profile_details)
        self.assertEqual(result["auto_task_detection"], False)
        self.assertIn("disabled-control", result["profile_details"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
