import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


class InfraStatsTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.patcher = patch("app.main.get_supabase")
        self.get_supabase = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_counts_all_records_and_exact_member_matches(self):
        sb = MagicMock()
        total, member = MagicMock(), MagicMock()
        sb.table.return_value.select.side_effect = [total, member]
        total.limit.return_value.execute.return_value = SimpleNamespace(count=35)
        member.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(count=0)
        self.get_supabase.return_value = sb

        res = self.client.get("/api/infra-checks/stats", params={"member_name": "  מאיר פיינטוך  "})

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"total_count": 35, "member_count": 0, "member_name": "מאיר פיינטוך"})
        member.eq.assert_called_once_with("member_name", "מאיר פיינטוך")
        total.limit.assert_called_once_with(1)

    def test_empty_member_name_is_rejected_before_query(self):
        for params, status in [({}, 422), ({"member_name": "   "}, 400)]:
            with self.subTest(params=params):
                self.assertEqual(self.client.get("/api/infra-checks/stats", params=params).status_code, status)
        self.get_supabase.assert_not_called()

    def test_unconfigured_database_returns_503(self):
        self.get_supabase.return_value = None
        self.assertEqual(self.client.get("/api/infra-checks/stats?member_name=Meir").status_code, 503)

    def test_database_errors_do_not_expose_internal_details(self):
        self.get_supabase.return_value.table.side_effect = RuntimeError("private database details")
        res = self.client.get("/api/infra-checks/stats?member_name=Meir")
        self.assertEqual(res.status_code, 500)
        self.assertNotIn("private", res.text)
