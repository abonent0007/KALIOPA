"""Личность релея: версия логина берётся из ключа, а не из версии форка.

Релей проверяет `nova-pc-<version>` вместе с `profiles/opera_relay.key`. Ключ
выпускается под конкретную версию, поэтому продуктовый `CURRENT_VERSION` для
логина не годится: после бампа форка релей отвечает 407. Тесты фиксируют, что
`nova.pyw` больше не содержит зашитой версии, а модуль выбирает ту, которую
ключ реально принимает.
"""

import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE_DIR = Path(__file__).resolve().parents[1]
NOVA_PY = (BASE_DIR / "nova.pyw").read_text(encoding="utf-8", errors="ignore")
sys.path.insert(0, str(BASE_DIR / "resources"))

import nova_relay_identity as relay_id  # noqa: E402


class SourceTests(unittest.TestCase):
    def test_login_uses_dynamic_identity(self):
        start = NOVA_PY.find("def api_relay_user(")
        self.assertGreater(start, 0, "api_relay_user не найден")
        body = NOVA_PY[start : start + 1400]
        self.assertIn("nova_relay_identity.current_version", body)
        self.assertNotIn("API_RELAY_KEY_VERSION", body)
        self.assertNotIn('globals().get("CURRENT_VERSION"', body)

    def test_no_pinned_relay_version_left(self):
        self.assertNotRegex(NOVA_PY, r'API_RELAY_KEY_VERSION\s*=\s*"[^"]+"')

    def test_identity_module_is_shipped(self):
        self.assertTrue((BASE_DIR / "resources" / "nova_relay_identity.py").is_file())


class VersionSelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "profiles").mkdir(parents=True, exist_ok=True)
        (self.base / "temp").mkdir(parents=True, exist_ok=True)
        (self.base / "profiles" / "opera_relay.key").write_text("secret-key", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_environment_override_wins(self):
        version = relay_id.current_version(self.base, environ={"NOVA_RELAY_KEY_VERSION": "1.50.0"})
        self.assertEqual("1.50.0", version)

    def test_cache_is_used_only_for_the_same_key(self):
        relay_id.save_cache(self.base, {
            "version": "1.44.1",
            "key_sha256": relay_id.key_fingerprint("secret-key"),
        })
        self.assertEqual("1.44.1", relay_id.current_version(self.base, environ={}))
        relay_id.save_cache(self.base, {
            "version": "1.44.1",
            "key_sha256": relay_id.key_fingerprint("another-key"),
        })
        self.assertEqual(relay_id.DEFAULT_VERSION, relay_id.current_version(self.base, environ={}))

    def test_marker_is_the_next_fallback(self):
        relay_id.write_marker(self.base, "1.43.2")
        self.assertEqual("1.43.2", relay_id.current_version(self.base, environ={}))

    def test_candidates_are_deduplicated_and_ordered(self):
        versions = relay_id.candidate_versions(self.base, "1.44.2", ["1.44.2", "1.44.1"])
        self.assertEqual("1.44.2", versions[0])
        self.assertEqual("1.44.1", versions[1])
        self.assertEqual(len(versions), len(set(versions)))

    def test_marker_is_ignored_after_key_rotation(self):
        relay_id.write_marker(self.base, "1.42.0")
        self.assertEqual("1.42.0", relay_id.current_version(self.base, environ={}))
        (self.base / "profiles" / "opera_relay.key").write_text("new-key", encoding="utf-8")
        self.assertEqual(relay_id.DEFAULT_VERSION, relay_id.current_version(self.base, environ={}))
        self.assertNotIn("1.42.0", relay_id.candidate_versions(self.base))
        relay_id.write_marker(self.base, "1.42.0")
        self.assertEqual("1.42.0", relay_id.current_version(self.base, environ={}))

    def test_plain_marker_stays_readable_for_backward_compatibility(self):
        marker = self.base / "profiles" / "opera_relay.version"
        marker.write_text("1.42.1\n", encoding="utf-8")
        self.assertEqual("1.42.1", relay_id.read_marker(self.base))
        self.assertEqual("1.42.1", relay_id.current_version(self.base, environ={}))

    def test_read_password_env_override_and_new_file(self):
        self.assertEqual("secret-key", relay_id.read_password(self.base, environ={}))
        self.assertEqual("env-key", relay_id.read_password(
            self.base, environ={"NOVA_OPERA_RELAY_PASSWORD": "env-key"}))
        (self.base / "profiles" / "opera_relay.key").unlink()
        self.assertEqual("", relay_id.read_password(self.base, environ={}))
        (self.base / "profiles" / "opera_relay.key").write_text("fresh-key", encoding="utf-8")
        self.assertEqual("fresh-key", relay_id.read_password(self.base, environ={}))


class RefreshAsyncTests(unittest.TestCase):
    def test_worker_logs_resolve_exception(self):
        messages = []
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(relay_id, "_refresh_thread", None), \
             mock.patch.object(relay_id, "resolve", side_effect=RuntimeError("boom")):
            thread = relay_id.refresh_async(
                tmp, log=messages.append, delay=0, attempts=1, pause=0.1)
            thread.join(timeout=2.0)
        self.assertTrue(any("boom" in message for message in messages), messages)


class ProbeSecurityTests(unittest.TestCase):
    def test_probe_context_requires_certificate_verification(self):
        context = relay_id._probe_ssl_context()
        self.assertTrue(context.check_hostname)
        self.assertEqual(ssl.CERT_REQUIRED, context.verify_mode)

    def test_socks_failure_does_not_fall_back_to_direct(self):
        proxy_sock = mock.Mock()
        with mock.patch.object(relay_id.socket, "create_connection",
                               return_value=proxy_sock) as connect, \
             mock.patch.object(relay_id, "_socks_connect", side_effect=OSError("refused")):
            with self.assertRaises(OSError):
                relay_id._connect("relay.example", 8443, ("127.0.0.1", 1370), 2.0)
        connect.assert_called_once_with(("127.0.0.1", 1370), timeout=2.0)
        proxy_sock.close.assert_called_once()

    def test_failed_tls_verification_sends_no_key(self):
        raw = mock.Mock()
        context = mock.Mock()
        context.wrap_socket.side_effect = ssl.SSLCertVerificationError("bad cert")
        with mock.patch.object(relay_id, "_connect", return_value=raw), \
             mock.patch.object(relay_id, "_probe_ssl_context", return_value=context):
            status = relay_id.probe_identity("1.44.1", "secret",
                                             host="relay.example", port=8443)
        self.assertEqual("error", status)
        context.wrap_socket.assert_called_once_with(raw, server_hostname="relay.example")
        raw.sendall.assert_not_called()
        raw.close.assert_called_once()

    def test_fragmented_http_head_is_read_to_completion(self):
        class FakeTls:
            def __init__(self):
                self.chunks = [b"HTTP/1.1 407 Proxy", b" Authentication Required\r\n\r\n"]
                self.recv_calls = 0
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def sendall(self, _data):
                pass
            def recv(self, _size):
                self.recv_calls += 1
                return self.chunks.pop(0) if self.chunks else b""

        tls = FakeTls()
        context = mock.Mock()
        context.wrap_socket.return_value = tls
        with mock.patch.object(relay_id, "_connect", return_value=mock.Mock()), \
             mock.patch.object(relay_id, "_probe_ssl_context", return_value=context):
            status = relay_id.probe_identity("1.44.1", "secret",
                                             host="relay.example", port=8443)
        self.assertEqual("auth", status)
        self.assertEqual(2, tls.recv_calls)


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "profiles").mkdir(parents=True, exist_ok=True)
        (self.base / "profiles" / "opera_relay.key").write_text("secret-key", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def _fetcher(url, timeout=None):
        if "version.json" in url:
            return '{"version": "1.44.2"}'
        return "<entry><title>v1.44.2</title></entry><entry><title>v1.44.1</title></entry>"

    def test_first_accepted_version_is_cached_and_marked(self):
        def prober(version):
            return "ok" if version == "1.44.1" else "auth"

        result = relay_id.resolve(self.base, prober=prober, fetcher=self._fetcher)
        self.assertTrue(result["verified"])
        self.assertEqual("1.44.1", result["version"])
        self.assertEqual("1.44.1", relay_id.read_marker(self.base))
        self.assertEqual("1.44.1", relay_id.current_version(self.base, environ={}))

    def test_unreachable_relay_keeps_the_cached_version(self):
        relay_id.write_marker(self.base, "1.43.2")
        result = relay_id.resolve(self.base, prober=lambda version: "unreachable", fetcher=self._fetcher)
        self.assertFalse(result["verified"])
        self.assertEqual("unreachable", result["reason"])
        self.assertEqual("1.43.2", result["version"])

    def test_missing_key_is_reported_without_probing(self):
        (self.base / "profiles" / "opera_relay.key").unlink()
        result = relay_id.resolve(self.base, prober=mock.Mock(side_effect=AssertionError("probe called")))
        self.assertEqual("no-key", result["reason"])


if __name__ == "__main__":
    unittest.main()
