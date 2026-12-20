"""Начальные флаги конструктора AWG соответствуют backend-дефолтам."""

import sys
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "resources"))

import nova_awg3 as awg  # noqa: E402
import nova_profiles_ui as ui  # noqa: E402


class AwgConstructorDefaultsTests(unittest.TestCase):
    def test_dialog_defaults_match_backend_defaults(self):
        values = dict(ui.AwgConstructorDialog.DEFAULT_VALUES)
        opts = awg.normalize_options(values)
        self.assertEqual("awg3", opts["mode"])
        self.assertEqual("auto", opts["endpoint_mode"])
        self.assertEqual("auto", opts["cps_protocol"])
        self.assertTrue(opts["ipv6"])
        self.assertTrue(opts["extra_cps"])
        self.assertFalse(opts["disable_cookies"])
        self.assertIs(values["ipv6"], True)
        self.assertIs(values["extra_cps"], True)
        self.assertIs(values["disable_cookies"], False)


class AwgDialogLifecycleTests(unittest.TestCase):
    def _dialog(self):
        dialog = object.__new__(ui.AwgConstructorDialog)
        dialog._generating = False
        dialog._cancel_event = None
        dialog._close_after_cancel = False
        dialog._collect = lambda: {"endpoint_mode": "auto", "endpoint_host": ""}
        dialog.statuses = []
        dialog.set_status = lambda text, tone="muted": dialog.statuses.append((text, tone))
        calls = []
        view = types.SimpleNamespace()
        view.ctx = types.SimpleNamespace(generate_awg3=lambda *a, **k: None)
        view._results = None

        def call_ctx(name, data, done, cancel_event=None, error_prefix=""):
            calls.append((name, data, cancel_event))
            return True

        view._call_ctx = call_ctx
        view._ensure_drain = lambda: None
        view._notice = lambda *a, **k: None
        view.refresh_now = lambda: None
        dialog.view = view
        return dialog, calls

    def test_repeated_generate_is_ignored_while_busy(self):
        dialog, calls = self._dialog()
        dialog._generating = True
        dialog._on_generate()
        self.assertEqual([], calls)
        self.assertIn("Генерация уже идёт", dialog.statuses[-1][0])

    def test_busy_is_set_and_reset_by_done(self):
        dialog, calls = self._dialog()
        dialog._on_generate()
        self.assertTrue(dialog._generating)
        self.assertEqual(1, len(calls))
        self.assertIsInstance(calls[0][2], threading.Event)
        dialog._on_done({"ok": True, "count": 2})
        self.assertFalse(dialog._generating)
        self.assertIsNone(dialog._cancel_event)
        self.assertIn("Готово", dialog.statuses[-1][0])

    def test_close_requests_cancel_and_destroys_after_done(self):
        dialog, _calls = self._dialog()
        dialog._on_generate()
        cancel_event = dialog._cancel_event
        dialog.top = mock.Mock()
        dialog.top.winfo_exists.return_value = True
        dialog.close()
        self.assertTrue(cancel_event.is_set())
        self.assertIn("Отменяем", dialog.statuses[-1][0])
        dialog.top.destroy.assert_not_called()
        dialog._on_done({"ok": False, "cancelled": True, "reason": "Генерация отменена"})
        self.assertFalse(dialog._generating)
        dialog.top.destroy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
