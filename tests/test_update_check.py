"""Проверка новой версии KALIOPA в GitHub."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "resources"))

import nova_update_check as uc  # noqa: E402


class VersionTests(unittest.TestCase):
    def test_parse_tag_and_plain(self):
        self.assertEqual((1, 44, 2, 48), uc.parse_version("v1.44.2.48"))
        self.assertEqual((1, 44, 2), uc.parse_version("1.44.2"))
        self.assertEqual((1, 43, 2, 36), uc.parse_version("KALIOPA 1.43.2.36"))

    def test_comparison(self):
        self.assertTrue(uc.is_newer("v1.44.2.49", "1.44.2.48"))
        self.assertFalse(uc.is_newer("v1.44.2.48", "1.44.2.48"))
        self.assertFalse(uc.is_newer("мусор", "1.44.2.48"))

    def test_fetch_never_raises(self):
        result = uc.fetch_latest(timeout=5.0)
        self.assertIsInstance(result, dict)
        self.assertIn("version", result)


if __name__ == "__main__":
    unittest.main()
