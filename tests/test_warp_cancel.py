"""Отмена длительных вызовов nova-go в генераторе WARP."""

import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "resources"))

import nova_warp_generator as gen  # noqa: E402


class RunNovaGoCancelTests(unittest.TestCase):
    def test_cancel_kills_child_promptly(self):
        stop = threading.Event()
        timer = threading.Timer(0.15, stop.set)
        timer.start()
        started = time.monotonic()
        try:
            with self.assertRaises(gen.OperationCancelled):
                gen._run_nova_go(
                    [sys.executable, "-c", "import time; time.sleep(30)"],
                    timeout=10, should_stop=stop.is_set)
        finally:
            timer.cancel()
        self.assertLess(time.monotonic() - started, 5.0)

    def test_timeout_with_stop_callback_still_returns_124(self):
        code, stdout, stderr = gen._run_nova_go(
            [sys.executable, "-c", "import time; time.sleep(5)"],
            timeout=0.3, should_stop=lambda: False)
        self.assertEqual(124, code)
        self.assertIn("не ответил", stderr)

    def test_normal_run_with_stop_callback_returns_output(self):
        code, stdout, stderr = gen._run_nova_go(
            [sys.executable, "-c", "print('ok')"],
            timeout=5, should_stop=lambda: False)
        self.assertEqual(0, code)
        self.assertIn("ok", stdout)


class OperationCancelledPropagationTests(unittest.TestCase):
    def test_collect_verified_does_not_start_second_pass_after_cancel(self):
        state = {"stop": False}
        calls = []

        def fake_scan(*args, **kwargs):
            calls.append(args)
            state["stop"] = True
            return [], None

        with mock.patch.object(gen, "_scan", side_effect=fake_scan):
            with self.assertRaises(gen.OperationCancelled):
                gen._collect_verified(
                    "nova-go.exe",
                    {"private_key": "priv", "peer_public_key": "peer"},
                    lambda _m: None,
                    target=1,
                    should_stop=lambda: state["stop"],
                )
        self.assertEqual(1, len(calls))

    def test_register_stops_between_routes(self):
        state = {"stop": False}
        calls = []

        def fake_once(*args, **kwargs):
            calls.append(args)
            state["stop"] = True
            raise RuntimeError("first route failed")

        with mock.patch.object(gen, "_register_once", side_effect=fake_once):
            with self.assertRaises(gen.OperationCancelled):
                gen._register(
                    "nova-go.exe", "public", ["http://route1", "http://route2"],
                    lambda _m: None, should_stop=lambda: state["stop"])
        self.assertEqual(1, len(calls))


if __name__ == "__main__":
    unittest.main()
