import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import get_current_user


class EventManagementTests(unittest.TestCase):
    def setUp(self):
        self.owner = str(uuid4())
        self.path = "/api/events/" + str(uuid4())
        self.values = dict(title="Meet", location="City", event_date="2027-02-01", start_time="17:00")
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.db = MagicMock()
        self.q = self.db.table.return_value
        for method in ("select", "eq", "order", "update"):
            getattr(self.q, method).return_value = self.q
        self.q.execute.return_value.data = [dict(self.values, access_code="0123", share_slug="abc")]
        mock_db = patch("app.routers.events.get_supabase", return_value=self.db)
        mock_db.start()
        self.addCleanup(mock_db.stop)
        app.dependency_overrides[get_current_user] = lambda: {"user": {"id": self.owner}}
        self.addCleanup(app.dependency_overrides.pop, get_current_user, None)

    def test_list_is_private(self):
        response = self.client.get("/api/events/mine")
        self.assertEqual(response.status_code, 200)
        self.q.eq.assert_any_call("organizer_id", self.owner)
        self.q.eq.assert_any_call("status", "active")
        self.assertNotIn("access_code", response.text)

    def test_edit_keeps_code_and_slug(self):
        response = self.client.put(self.path, json=self.values)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(self.q.update.call_args.args[0]), set(self.values))
        self.q.eq.assert_any_call("id", self.path.split("/")[-1])
        self.q.eq.assert_any_call("organizer_id", self.owner)
        self.q.eq.assert_any_call("status", "active")
        self.assertNotIn("access_code", response.text)

    def test_reject_owner_change_and_missing_match(self):
        bad = dict(self.values, organizer_id=str(uuid4()))
        self.assertEqual(self.client.put(self.path, json=bad).status_code, 422)
        self.q.update.assert_not_called()
        self.q.execute.return_value.data = []
        self.assertEqual(self.client.put(self.path, json=self.values).status_code, 404)

    def test_cancel_only_changes_status_for_owner(self):
        self.q.execute.return_value.data = [{"id": "event", "status": "cancelled"}]
        response = self.client.patch(self.path + "/cancel")
        self.assertEqual(response.json()["event"]["status"], "cancelled")
        self.q.update.assert_called_once_with({"status": "cancelled"})
        self.q.eq.assert_any_call("organizer_id", self.owner)
        self.q.eq.assert_any_call("status", "active")
        self.q.eq.assert_any_call("id", self.path.split("/")[-1])
        self.q.execute.return_value.data = []
        self.assertEqual(self.client.patch(self.path + "/cancel").status_code, 404)
