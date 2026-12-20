"""Реестр подписок: сохранение правок владельца и лимит профилей."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "resources"))

import nova_profiles_ui as ui  # noqa: E402
import nova_subscriptions as subs  # noqa: E402


def _record(**overrides):
    data = {
        "url": "https://example.com/sub",
        "name": "Provider",
        "kind": subs.KIND_VLESS,
        "shape": subs._SHAPE,
        "interval_hours": 12,
        "keep": 5,
        "enabled": True,
    }
    data.update(overrides)
    return subs.normalize_record(data)


class MergeSavedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "profiles").mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_owner_fields_survive_a_stale_update(self):
        saved = subs.save(str(self.base), [_record()])
        record_id = saved[0]["id"]
        stale = dict(saved[0])
        subs.set_interval(str(self.base), record_id, 24)
        subs.set_enabled(str(self.base), record_id, False)
        records = subs.load(str(self.base))
        records[0]["name"] = "Edited by owner"
        subs.save(str(self.base), records)

        subs.merge_saved(str(self.base), [stale])

        current = subs.load(str(self.base))[0]
        self.assertEqual(24, current["interval_hours"])
        self.assertFalse(current["enabled"])
        self.assertEqual("Edited by owner", current["name"])
        self.assertEqual(5, current["keep"])

    def test_refresh_fields_are_applied_without_touching_owner_fields(self):
        saved = subs.save(str(self.base), [_record()])
        record_id = saved[0]["id"]
        subs.set_interval(str(self.base), record_id, 24)
        current = subs.load(str(self.base))[0]
        fresh = dict(current, etag='"v2"', last_modified="Mon, 01 Jan 2026 00:00:00 GMT",
                     last_checked_at=1000.0, last_ok_at=1001.0, last_status="обновлено",
                     fail_streak=0, node_count=7,
                     provider={"title": "Panel", "userinfo": {"total": 100}},
                     last_stats={"vless": 3}, identities=["node-a", "node-b"])

        subs.merge_saved(str(self.base), [fresh])

        merged = subs.load(str(self.base))[0]
        self.assertEqual(24, merged["interval_hours"])
        self.assertEqual("Provider", merged["name"])
        self.assertEqual('"v2"', merged["etag"])
        self.assertEqual("Mon, 01 Jan 2026 00:00:00 GMT", merged["last_modified"])
        self.assertEqual(1001.0, merged["last_ok_at"])
        self.assertEqual("обновлено", merged["last_status"])
        self.assertEqual(7, merged["node_count"])
        self.assertEqual("Panel", merged["provider"]["title"])
        self.assertEqual(["node-a", "node-b"], merged["identities"])

    def test_removed_row_is_not_resurrected(self):
        saved = subs.save(str(self.base), [
            _record(url="https://example.com/one", name="One"),
            _record(url="https://example.com/two", name="Two"),
        ])
        stale = [dict(row) for row in saved]
        subs.remove(str(self.base), saved[0]["id"])

        subs.merge_saved(str(self.base), stale)

        current = subs.load(str(self.base))
        self.assertEqual([saved[1]["id"]], [row["id"] for row in current])

    def test_row_added_during_refresh_is_kept(self):
        saved = subs.save(str(self.base), [_record(url="https://example.com/one", name="One")])
        stale = dict(saved[0])
        added, _records = subs.add(str(self.base), "https://example.com/two", name="Two")
        self.assertIsNotNone(added)

        subs.merge_saved(str(self.base), [stale])

        ids = {row["id"] for row in subs.load(str(self.base))}
        self.assertEqual({saved[0]["id"], added["id"]}, ids)


class PlanSyncQuotaTests(unittest.TestCase):
    def test_zero_keep_adds_nothing(self):
        plan = subs.plan_sync([], ["node-a", "node-b"], [], keep=0)
        self.assertEqual([], plan["add"])
        self.assertEqual(0, plan["keep"])

    def test_positive_keep_still_adds_up_to_limit(self):
        plan = subs.plan_sync([], ["node-a", "node-b"], [], keep=2)
        self.assertEqual(["node-a", "node-b"], plan["add"])


class SubscriptionRefreshIndicatorTests(unittest.TestCase):
    def test_only_current_row_is_marked_refreshing(self):
        job = {"running": True, "current_id": "a"}
        self.assertTrue(ui.subscription_row_refreshing({"id": "a", "enabled": True}, job))
        self.assertFalse(ui.subscription_row_refreshing({"id": "b", "enabled": True}, job))

    def test_old_job_without_current_id_falls_back_to_enabled(self):
        job = {"running": True}
        self.assertTrue(ui.subscription_row_refreshing({"id": "a", "enabled": True}, job))
        self.assertFalse(ui.subscription_row_refreshing({"id": "b", "enabled": False}, job))

    def test_not_running_never_marks_rows(self):
        self.assertFalse(ui.subscription_row_refreshing(
            {"id": "a", "enabled": True}, {"running": False, "current_id": "a"}))

    def test_worker_marks_current_id_and_queues_pending_refresh(self):
        source = (Path(__file__).resolve().parents[1] / "nova.pyw").read_text(
            encoding="utf-8", errors="ignore")
        self.assertIn('self._set("subs", message=', source)
        self.assertIn("current_id=record_id", source)
        self.assertIn("_schedule_pending_subscriptions", source)
        self.assertIn("_drain_pending_subscriptions", source)


class _Node:
    def __init__(self, identity):
        self.identity = identity


class ApplyVlessOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "profiles").mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _record(self, identities=()):
        return subs.normalize_record({
            "url": "https://example.com/sub", "name": "Provider", "kind": subs.KIND_VLESS,
            "shape": subs._SHAPE, "interval_hours": 12, "keep": 5,
            "identities": list(identities),
        })

    def test_only_imported_identities_become_owned(self):
        record = self._record()
        nodes = [_Node("node-a"), _Node("node-b")]
        results = [{"status": "imported"}, {"status": "invalid"}]
        with mock.patch.object(subs, "_probed_add_identities",
                               side_effect=lambda ids, *a, **k: list(ids)), \
             mock.patch.object(subs.nova_profiles, "list_profiles", return_value=[]), \
             mock.patch.object(subs.nova_vless, "safe_profile_name",
                               side_effect=lambda node: node.identity), \
             mock.patch.object(subs.nova_profiles, "vless_profile_payload", return_value=b"{}"), \
             mock.patch.object(subs.nova_profiles, "import_candidates", return_value=results):
            outcome = subs._apply_vless(str(self.base), record, nodes, lambda _m: None, "test")
        self.assertEqual("updated", outcome)
        self.assertEqual(["node-a"], record["identities"])
        self.assertEqual(1, record["node_count"])

    def test_failed_delete_keeps_ownership(self):
        record = self._record(identities=["node-a", "node-b"])
        listed = [{"id": "VLESS/node-a", "kind": "vless", "fingerprint": "node-a", "valid": True}]
        nodes = [_Node("node-b")]
        with mock.patch.object(subs, "_probed_add_identities",
                               side_effect=lambda ids, *a, **k: list(ids)), \
             mock.patch.object(subs.nova_profiles, "list_profiles", return_value=listed), \
             mock.patch.object(subs.nova_profiles, "delete_profile",
                               side_effect=OSError("busy")), \
             mock.patch.object(subs.nova_vless, "safe_profile_name",
                               side_effect=lambda node: node.identity), \
             mock.patch.object(subs.nova_profiles, "vless_profile_payload", return_value=b"{}"), \
             mock.patch.object(subs.nova_profiles, "import_candidates",
                               return_value=[{"status": "imported"}]), \
             mock.patch.object(subs.nova_profiles, "rename_profile") as rename:
            subs._apply_vless(str(self.base), record, nodes, lambda _m: None, "test")
        self.assertIn("node-a", record["identities"])
        self.assertIn("node-b", record["identities"])
        self.assertEqual(2, record["node_count"])
        rename.assert_not_called()

    def test_import_runs_before_delete(self):
        order = []
        record = self._record(identities=["node-a", "node-b"])
        listed = [{"id": "VLESS/node-a", "kind": "vless", "fingerprint": "node-a", "valid": True}]
        with mock.patch.object(subs, "_probed_add_identities",
                               side_effect=lambda ids, *a, **k: list(ids)), \
             mock.patch.object(subs.nova_profiles, "list_profiles", return_value=listed), \
             mock.patch.object(subs.nova_vless, "safe_profile_name",
                               side_effect=lambda node: node.identity), \
             mock.patch.object(subs.nova_profiles, "vless_profile_payload", return_value=b"{}"), \
             mock.patch.object(subs.nova_profiles, "import_candidates",
                               side_effect=lambda *a, **k: order.append("import") or [
                                   {"status": "imported", "name": "node-b", "id": "VLESS/node-b"}]), \
             mock.patch.object(subs.nova_profiles, "delete_profile",
                               side_effect=lambda *a, **k: order.append("delete")):
            subs._apply_vless(str(self.base), record, [_Node("node-b")],
                              lambda _m: None, "test")
        self.assertEqual(["import", "delete"], order)

    def test_partial_import_failure_keeps_old_profiles(self):
        record = self._record(identities=["node-a", "node-b"])
        listed = [{"id": "VLESS/node-a", "kind": "vless", "fingerprint": "node-a", "valid": True}]
        with mock.patch.object(subs, "_probed_add_identities",
                               side_effect=lambda ids, *a, **k: list(ids)), \
             mock.patch.object(subs.nova_profiles, "list_profiles", return_value=listed), \
             mock.patch.object(subs.nova_vless, "safe_profile_name",
                               side_effect=lambda node: node.identity), \
             mock.patch.object(subs.nova_profiles, "vless_profile_payload", return_value=b"{}"), \
             mock.patch.object(subs.nova_profiles, "import_candidates",
                               return_value=[{"status": "invalid"}]), \
             mock.patch.object(subs.nova_profiles, "delete_profile") as delete:
            subs._apply_vless(str(self.base), record, [_Node("node-b")],
                              lambda _m: None, "test")
        delete.assert_not_called()
        self.assertIn("node-a", record["identities"])
        self.assertEqual(["node-a"], record["identities"])

    def test_import_failure_exception_keeps_old_profiles(self):
        record = self._record(identities=["node-a", "node-b"])
        listed = [{"id": "VLESS/node-a", "kind": "vless", "fingerprint": "node-a", "valid": True}]
        with mock.patch.object(subs, "_probed_add_identities",
                               side_effect=lambda ids, *a, **k: list(ids)), \
             mock.patch.object(subs.nova_profiles, "list_profiles", return_value=listed), \
             mock.patch.object(subs.nova_vless, "safe_profile_name",
                               side_effect=lambda node: node.identity), \
             mock.patch.object(subs.nova_profiles, "vless_profile_payload", return_value=b"{}"), \
             mock.patch.object(subs.nova_profiles, "import_candidates",
                               side_effect=OSError("disk full")), \
             mock.patch.object(subs.nova_profiles, "delete_profile") as delete:
            with self.assertRaises(OSError):
                subs._apply_vless(str(self.base), record, [_Node("node-b")],
                                  lambda _m: None, "test")
        delete.assert_not_called()

    def test_suffixed_import_restores_display_name_after_old_delete(self):
        record = self._record(identities=["node-a"])
        listed = [{"id": "VLESS/node-a", "kind": "vless", "fingerprint": "node-a", "valid": True}]
        calls = []
        def fake_import(*args, **kwargs):
            calls.append(("import", args[1][0]["name"]))
            return [{"status": "imported", "name": "node-b (2)", "id": "VLESS/node-b (2)"}]
        def fake_delete(*args, **kwargs):
            calls.append(("delete", args[1]))
        def fake_rename(base, profile_id, new_name):
            calls.append(("rename", profile_id, new_name))
            return "VLESS/" + new_name
        with mock.patch.object(subs, "_probed_add_identities",
                               side_effect=lambda ids, *a, **k: list(ids)), \
             mock.patch.object(subs.nova_profiles, "list_profiles", return_value=listed), \
             mock.patch.object(subs.nova_vless, "safe_profile_name",
                               side_effect=lambda node: node.identity), \
             mock.patch.object(subs.nova_profiles, "vless_profile_payload", return_value=b"{}"), \
             mock.patch.object(subs.nova_profiles, "import_candidates", side_effect=fake_import), \
             mock.patch.object(subs.nova_profiles, "delete_profile", side_effect=fake_delete), \
             mock.patch.object(subs.nova_profiles, "rename_profile", side_effect=fake_rename):
            subs._apply_vless(str(self.base), record, [_Node("node-b")],
                              lambda _m: None, "test")
        self.assertEqual([("import", "node-b"), ("delete", "VLESS/node-a"),
                          ("rename", "VLESS/node-b (2)", "node-b")], calls)
        self.assertEqual(["node-b"], record["identities"])


if __name__ == "__main__":
    unittest.main()
