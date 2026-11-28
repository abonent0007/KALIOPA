"""Ручной конструктор Xray (VLESS/VMess/Trojan/SS)."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "resources"))

import nova_vless_constructor as constructor  # noqa: E402


class NormalizeTests(unittest.TestCase):
    def test_defaults(self):
        fields = constructor.normalize(None)
        self.assertEqual("vless", fields["protocol"])
        self.assertEqual(443, fields["port"])
        self.assertEqual("tcp", fields["network"])

    def test_bad_host_dropped_and_port_clamped(self):
        fields = constructor.normalize({"host": "bad host!", "port": 0})
        self.assertEqual("", fields["host"])
        self.assertEqual(1, fields["port"])


class UriTests(unittest.TestCase):
    def test_vless_uri(self):
        uri, error = constructor.build_uri({
            "protocol": "vless", "uuid": "00000000-0000-4000-8000-000000000000",
            "host": "example.com", "port": 443, "network": "ws",
            "security": "reality", "sni": "example.com", "pbk": "PUBKEY",
            "sid": "ab", "path": "/x", "remark": "Test",
        })
        self.assertEqual("", error)
        self.assertTrue(uri.startswith("vless://"))
        self.assertIn("type=ws", uri)
        self.assertIn("security=reality", uri)
        self.assertIn("pbk=PUBKEY", uri)
        self.assertIn("#Test", uri)

    def test_trojan_and_ss(self):
        trojan, error = constructor.build_uri({"protocol": "trojan", "password": "pw",
                                               "host": "example.com", "port": 443})
        self.assertEqual("", error)
        self.assertTrue(trojan.startswith("trojan://pw@example.com:443?"))
        ss, error = constructor.build_uri({"protocol": "ss", "password": "pw",
                                           "method": "aes-128-gcm", "host": "example.com"})
        self.assertEqual("", error)
        self.assertTrue(ss.startswith("ss://"))

    def test_vmess_is_base64_json(self):
        uri, error = constructor.build_uri({"protocol": "vmess", "uuid": "u" * 36,
                                            "host": "example.com", "port": 443})
        self.assertEqual("", error)
        self.assertTrue(uri.startswith("vmess://"))

    def test_missing_credentials(self):
        uri, error = constructor.build_uri({"protocol": "vless", "host": "example.com"})
        self.assertTrue(error)
        self.assertEqual("", uri)


if __name__ == "__main__":
    unittest.main()
