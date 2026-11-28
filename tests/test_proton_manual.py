"""Ручной конструктор Proton (как proton-generation.github.io)."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "resources"))

import nova_proton as proton  # noqa: E402

NODE = {"name": "NL-FREE-128", "country": "NL", "city": "Amsterdam",
        "entry_ip": "185.159.158.1", "peer_public_key": "a" * 43 + "="}


class OptionsTests(unittest.TestCase):
    def test_defaults(self):
        opts = proton.normalize_manual_options(None)
        self.assertEqual("awg2", opts["mode"])
        self.assertEqual(51820, opts["port"])
        self.assertEqual(1420, opts["mtu"])
        self.assertEqual({"jc": 3, "jmin": 1, "jmax": 3}, opts["junk"])

    def test_custom_junk_and_clamps(self):
        opts = proton.normalize_manual_options({"mode": "awg31", "junk": "custom",
                                                "jc": 10, "jmin": 5, "jmax": 9,
                                                "port": 0, "mtu": 99999})
        self.assertEqual("awg31", opts["mode"])
        self.assertEqual(1, opts["port"])
        self.assertEqual(1500, opts["mtu"])
        self.assertEqual({"jc": 10, "jmin": 5, "jmax": 9}, opts["junk"])

    def test_junk_max_not_below_min(self):
        opts = proton.normalize_manual_options({"junk": "custom", "jc": 5,
                                                "jmin": 100, "jmax": 10})
        self.assertEqual(100, opts["junk"]["jmax"])


class ConfigTests(unittest.TestCase):
    def test_awg3_fields(self):
        text = proton.build_proton_manual("k" * 44 + "=", NODE, 51820, mode="awg3",
                                          cpa="50", rkat="110", rt="5",
                                          rat="160", kt="10", mha="18")
        self.assertIn("ContentPaddingAddition = 50", text)
        self.assertIn("RekeyAfterTime = 110", text)
        self.assertIn("MaxHandshakeAttempts = 18", text)
        self.assertIn("[Peer]", text)

    def test_awg31_flags(self):
        text = proton.build_proton_manual("k" * 44 + "=", NODE, 51820, mode="awg31",
                                          random_trailers=True, disable_cookies=True)
        self.assertIn("RandomTrailers = on", text)
        self.assertIn("DisableCookies = on", text)

    def test_wiresock_fields(self):
        text = proton.build_proton_manual("k" * 44 + "=", NODE, 51820, mode="wiresock",
                                          ws_id="apteka.ru", ws_ip="quic", ws_ib="curl")
        self.assertIn("Id = apteka.ru", text)
        self.assertIn("Ip = quic", text)
        self.assertIn("Ib = curl", text)

    def test_bad_i1_is_dropped(self):
        text = proton.build_proton_manual("k" * 44 + "=", NODE, 51820, mode="awg2",
                                          i1="мусор!")
        self.assertNotIn("I1 = ", text)

    def test_valid_i1_is_kept(self):
        text = proton.build_proton_manual("k" * 44 + "=", NODE, 51820, mode="awg2",
                                          i1="<b 0xdead>")
        self.assertIn("I1 = <b 0xdead>", text)


if __name__ == "__main__":
    unittest.main()
