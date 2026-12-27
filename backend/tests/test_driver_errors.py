"""Transport failures must not become successful updates or leak DB details."""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import get_current_user


class DatabaseError(RuntimeError):
    def __init__(self, message, code="P0001"):
        self.message, self.code = message, code
        super().__init__(message)


class DriverFailureTests(unittest.TestCase):
    def setUp(self):
        self.driver, self.ride = str(uuid4()), str(uuid4())
        app.dependency_overrides[get_current_user] = lambda: {
            "user": {"id": self.driver}
        }
        self.addCleanup(app.dependency_overrides.clear)
        self.db = MagicMock()
        patcher = patch(
            "app.services.driver_management.get_supabase", return_value=self.db
        )
        self.get_db = patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(app)

    def cancel(self):
        return self.client.patch(f"/api/rides/{self.ride}/cancel")

    def incoming(self):
        return self.client.get(f"/api/driver/requests?ride_id={self.ride}")

    def test_missing_configuration_and_migration(self):
        self.get_db.return_value = None
        self.assertEqual(self.cancel().status_code, 503)
        self.assertEqual(self.incoming().status_code, 503)
        self.get_db.return_value = self.db
        self.db.rpc.return_value.execute.side_effect = DatabaseError(
            "private function name", "PGRST202"
        )
        response = self.cancel()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)

    def test_database_failures_and_missing_acknowledgement_are_not_success(self):
        self.db.rpc.return_value.execute.side_effect = DatabaseError(
            "private database failure"
        )
        response = self.cancel()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private", response.text)
        self.db.rpc.return_value.execute.side_effect = None
        self.db.rpc.return_value.execute.return_value = SimpleNamespace(data=None)
        self.assertEqual(self.cancel().status_code, 502)

    def test_owner_list_and_lookup_failures_are_sanitized(self):
        self.db.rpc.return_value.execute.side_effect = RuntimeError(
            "private database failure"
        )
        self.db.table.side_effect = RuntimeError("private database failure")
        for response in (self.client.get("/api/driver/rides"), self.incoming()):
            self.assertEqual(response.status_code, 502)
            self.assertNotIn("private", response.text)

    def test_request_list_read_failure_empty_list_and_missing_ride(self):
        lookup, requests = MagicMock(), MagicMock()
        lookup.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
            {"id": self.ride, "driver_id": self.driver}
        ]
        self.db.table.side_effect = [lookup, RuntimeError("private request failure")]
        response = self.incoming()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private", response.text)
        requests.select.return_value.eq.return_value.order.return_value.execute.return_value.data = []
        self.db.table.side_effect = [lookup, requests]
        self.assertEqual(self.incoming().json(), {"items": []})
        lookup.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
        self.db.table.side_effect = [lookup]
        self.assertEqual(self.incoming().status_code, 404)

    def test_action_actor_is_always_derived_from_session(self):
        request_id = str(uuid4())
        self.db.rpc.return_value.execute.return_value = SimpleNamespace(
            data={
                "rejected": {"id": request_id, "status": "rejected", "phone": "private"}
            }
        )
        response = self.client.patch(
            f"/api/ride-requests/{request_id}/reject", json={"driver_id": str(uuid4())}
        )
        self.assertEqual(response.status_code, 200)
        self.db.rpc.assert_called_once_with(
            "driver_reject_request",
            {"p_request_id": request_id, "p_driver_id": self.driver},
        )
        self.assertNotIn("phone", response.json()["rejected"])

    def test_private_request_reads_require_login(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.incoming().status_code, 401)
        self.db.table.assert_not_called()
