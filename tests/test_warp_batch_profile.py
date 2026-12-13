"""Массовая генерация WARP: профиль конфигурации legacy/awg2/awg3/awg31."""

import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "resources"))

import nova_warp_batch_settings as batch  # noqa: E402
import nova_warp_generator as wg  # noqa: E402

IDENTITY = {
    "private_key": "a" * 44 + "=",
    "public_key": "b" * 44 + "=",
    "peer_public_key": "bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo=",
    "ipv4": "172.16.0.2",
    "ipv6": "2606:4700:110:8ac2:b546:861b:fa33:5ff2",
}


class BatchSettingsTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="nova-batch-")

    def test_defaults_and_roundtrip(self):
        self.assertEqual("awg3", batch.load(self.base)["profile"])
        saved = batch.save(self.base, {"profile": "awg31"})
        self.assertEqual("awg31", saved["profile"])
        self.assertEqual("awg31", batch.load(self.base)["profile"])

    def test_unknown_profile_falls_back(self):
        self.assertEqual("awg3", batch.normalize({"profile": "мусор"})["profile"])


class ProfileTextTests(unittest.TestCase):
    def test_awg3_has_modern_keys(self):
        text = wg._generated_profile_text(
            tempfile.mkdtemp(prefix="nova-prof-"), IDENTITY,
            "162.159.192.1", 2408, "<b 0xdead>", "awg3", (4, 40, 70))
        self.assertIn("ContentPaddingAddition = ", text)
        self.assertIn("RekeyAfterTime = ", text)
        self.assertIn("MaxHandshakeAttempts = ", text)

    def test_awg31_enables_cookies_off(self):
        text = wg._generated_profile_text(
            tempfile.mkdtemp(prefix="nova-prof-"), IDENTITY,
            "162.159.192.1", 2408, "", "awg31", (4, 40, 70))
        self.assertIn("DisableCookies = on", text)

    def test_legacy_keeps_junk(self):
        text = wg._generated_profile_text(
            tempfile.mkdtemp(prefix="nova-prof-"), IDENTITY,
            "162.159.192.1", 2408, "<b 0xdead>", "legacy", (4, 40, 70))
        self.assertIn("Jc = 4", text)
        self.assertNotIn("RekeyAfterTime", text)


if __name__ == "__main__":
    unittest.main()
