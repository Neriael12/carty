import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import get_current_user


class DriverInboxTests(unittest.TestCase):
    def setUp(self):
        self.driver, self.ride, self.event = (str(uuid4()) for _ in range(3))
        self.path = f"/api/rides/{self.ride}/requests"
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.tables = {}
        for name in ("rides", "events", "ride_requests"):
            q = self.tables[name] = MagicMock()
            for method in ("eq", "select", "limit", "order"):
                getattr(q, method).return_value = q
        self.tables["rides"].execute.return_value.data = [{"event_id": self.event}]
        self.tables["events"].execute.return_value.data = [{"status": "active"}]
        db = patch("app.routers.rides.get_supabase")
        db.start().return_value.table.side_effect = self.tables.__getitem__
        self.addCleanup(db.stop)
        app.dependency_overrides[get_current_user] = lambda: {"user": {"id": self.driver}}
        self.addCleanup(app.dependency_overrides.pop, get_current_user, None)

    def test_owner_and_privacy(self):
        requests = self.tables["ride_requests"]
        requests.execute.return_value.data = [
            dict(id="request", passenger={"full_name": "Test", "phone": "secret"},
                 note="secret", status="pending")
        ]
        response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("secret", response.text)
        self.assertEqual(response.json()["items"][0]["passenger_name"], "Test")
        self.tables["rides"].eq.assert_any_call("driver_id", self.driver)
        requests.eq.assert_any_call("ride_id", self.ride)
        requests.eq.assert_any_call("event_id", self.event)
        requests.execute.return_value.data = []
        self.assertEqual(self.client.get(self.path).json(), {"items": []})

    def test_no_matching_ride(self):
        self.tables["rides"].execute.return_value.data = []
        self.assertEqual(self.client.get(self.path).status_code, 404)
        self.tables["ride_requests"].execute.assert_not_called()
