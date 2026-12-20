"""Настройки маршрутизации: чистый merge правок и проверяемая атомарная запись."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "resources"))

import nova_profiles  # noqa: E402
import nova_route_spec as spec  # noqa: E402


class MergeEditedFieldsTests(unittest.TestCase):
    def test_unchanged_fields_keep_latest_external_values(self):
        latest = {"browser": "auto", "telegram": "warp", "ai_apps": "opera"}
        current = {"browser": "warp", "telegram": "warp", "ai_apps": "opera"}
        merged = spec.merge_edited_fields(latest, current, {"browser"})
        self.assertEqual({"browser": "warp", "telegram": "warp", "ai_apps": "opera"}, merged)

    def test_unmodified_form_keeps_external_changes(self):
        latest = {"browser": "tor", "telegram": "auto", "ai_apps": "opera"}
        current = {"browser": "auto", "telegram": "warp", "ai_apps": "direct"}
        self.assertEqual(latest, spec.merge_edited_fields(latest, current, set()))

    def test_inputs_are_not_mutated(self):
        latest = {"a": 1, "b": 2}
        current = {"a": 3}
        merged = spec.merge_edited_fields(latest, current, {"a"})
        self.assertEqual({"a": 3, "b": 2}, merged)
        self.assertEqual({"a": 1, "b": 2}, latest)
        self.assertEqual({"a": 3}, current)


class WriteJsonAtomicTests(unittest.TestCase):
    def test_success_writes_json_with_requested_indent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            nova_profiles.write_json_atomic(str(path), {"a": 1}, indent=4)
            text = path.read_text(encoding="utf-8")
            self.assertEqual({"a": 1}, json.loads(text))
            self.assertIn('\n    "a": 1', text)

    def test_failure_raises_and_cleans_tmp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            with mock.patch.object(nova_profiles, "_replace_with_retry",
                                   side_effect=PermissionError("busy")):
                with self.assertRaises(PermissionError):
                    nova_profiles.write_json_atomic(str(path), {"a": 1}, indent=4)
            self.assertFalse(path.exists())
            self.assertEqual([], list(Path(tmp).glob("*.tmp")))


class RoutingSettingsWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (BASE / "nova.pyw").read_text(encoding="utf-8", errors="ignore")

    def test_save_routing_settings_uses_checked_atomic_write(self):
        start = self.source.find("def save_routing_settings(data):")
        end = self.source.find("GAME_DVR_REG_PATH", start)
        self.assertGreater(start, 0)
        body = self.source[start:end]
        self.assertIn("nova_profiles.write_json_atomic", body)
        self.assertNotIn("save_json_safe", body)

    def test_apply_routing_settings_is_serialized_and_merges_edits(self):
        self.assertIn("_routing_apply_lock = threading.RLock()", self.source)
        self.assertIn("with _routing_apply_lock:", self.source)
        self.assertIn("merge_edited_fields", self.source)

    def test_failed_routing_save_stops_outer_side_effects(self):
        start = self.source.find("def _apply_autostart_and_routing():")
        end = self.source.find("def _start_apply_thread():", start)
        self.assertGreater(start, 0)
        body = self.source[start:end]
        self.assertIn("return", body)
        self.assertIn("apply_routing_settings_live(payload)", body)

    def test_defaults_match_route_policy(self):
        start = self.source.find("DEFAULT_ROUTING_SETTINGS = {")
        end = self.source.find("    # Releases that still wrote", start)
        self.assertGreater(start, 0)
        block = self.source[start:end]
        self.assertIn('"secondary": {"mode": "opera"}', block)
        self.assertIn('"telegram": "warp"', block)


if __name__ == "__main__":
    unittest.main()
