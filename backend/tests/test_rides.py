import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import get_current_user
from app.routers.rides import RIDE_FIELDS

EVENT_ID = "11111111-1111-4111-8111-111111111111"
OTHER_EVENT_ID = "22222222-2222-4222-8222-222222222222"
DRIVER_ID = "33333333-3333-4333-8333-333333333333"


class MemoryQuery:
    def __init__(self, db, table):
        self.db, self.table = db, table
        self.filters, self.values = [], None

    def select(self, fields):
        self.db.projections.append((self.table, fields))
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def limit(self, limit):
        return self

    def order(self, field, desc=False):
        return self

    def insert(self, values):
        self.values = values
        return self

    def execute(self):
        if self.db.failure == self.table:
            raise RuntimeError("private database error")
        rows = self.db.rows[self.table]
        if self.values is not None:
            if self.db.empty_insert:
                return SimpleNamespace(data=[])
            row = {
                "id": str(uuid4()),
                "created_at": "2026-12-21T12:00:00Z",
                **self.values,
            }
            rows.append(row)
            return SimpleNamespace(data=[row])
        return SimpleNamespace(
            data=[row for row in rows if all(row.get(k) == v for k, v in self.filters)]
        )


class MemoryDB:
    def __init__(self):
        self.rows = {"events": [{"id": EVENT_ID, "status": "active"}], "rides": []}
        self.failure, self.empty_insert = None, False
        self.projections = []

    def table(self, name):
        return MemoryQuery(self, name)


class RideTests(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDB()
        self.patcher = patch("app.routers.rides.get_supabase", return_value=self.db)
        self.mock_db = self.patcher.start()
        self.addCleanup(self.patcher.stop)
        app.dependency_overrides[get_current_user] = lambda: {"user": {"id": DRIVER_ID}}
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)

    def payload(self, **changes):
        return {
            "event_id": EVENT_ID,
            "origin": "  ירושלים  ",
            "direction": "outbound",
            "departure_time": "18:00",
            "seats_outbound": 2,
            **changes,
        }

    def publish(self, **changes):
        return self.client.post("/api/rides", json=self.payload(**changes))

    def listing(self, event_id=EVENT_ID):
        return self.client.get(f"/api/events/{event_id}/rides")

    def test_publish_uses_authenticated_driver_and_preserves_event(self):
        response = self.publish(pickup_notes="  תחנה מרכזית  ")
        self.assertEqual(response.status_code, 201)
        ride = response.json()["created"]
        self.assertEqual(ride["event_id"], EVENT_ID)
        self.assertEqual(ride["driver_id"], DRIVER_ID)
        self.assertEqual(ride["origin"], "ירושלים")
        self.assertEqual(ride["pickup_notes"], "תחנה מרכזית")
        self.assertEqual(ride["status"], "active")

    def test_each_direction_can_be_published(self):
        variants = [
            {},
            {"direction": "return", "seats_outbound": 0, "seats_return": 3},
            {"direction": "both", "seats_return": 1, "return_time": "00:30"},
        ]
        for values in variants:
            with self.subTest(values=values):
                self.assertEqual(self.publish(**values).status_code, 201)

    def test_paid_and_free_rides(self):
        paid = self.publish(has_fee=True, fee_amount="12.50")
        self.assertEqual(paid.json()["created"]["fee_amount"], "12.50")
        free = self.publish(has_fee=False, fee_amount="99")
        self.assertEqual(free.json()["created"]["fee_amount"], "0")

    def test_invalid_form_does_not_write_anything(self):
        variants = [
            {"origin": "   "},
            {"departure_time": "25:00"},
            {"event_id": "1"},
            {"seats_outbound": 0},
            {"seats_outbound": -1},
            {"seats_return": 1},
            {"seats_outbound": 9},
            {"direction": "return", "seats_return": 1},
            {"direction": "return", "seats_outbound": 0},
            {"direction": "both", "seats_return": 1},
            {"direction": "both", "return_time": "23:00"},
            {"return_time": "23:00"},
            {"has_fee": True, "fee_amount": "0"},
            {"has_fee": True, "fee_amount": "-5"},
            {"fee_amount": "1.123"},
            {"fee_amount": "NaN"},
            {"direction": "unknown"},
            {"gender_preference": "unknown"},
            {"driver_id": str(uuid4())},
            {"departure_time": "18:00+02:00"},
            {"direction": "both", "seats_return": 1, "return_time": "23:00Z"},
        ]
        for values in variants:
            with self.subTest(values=values):
                self.assertEqual(self.publish(**values).status_code, 422)
        self.assertEqual(self.db.rows["rides"], [])

    def test_requests_require_login(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.publish().status_code, 401)
        self.assertEqual(self.listing().status_code, 401)
        self.mock_db.assert_not_called()

    def test_unknown_event_is_rejected(self):
        self.db.rows["events"] = []
        self.assertEqual(self.publish().status_code, 404)
        self.assertEqual(self.listing().status_code, 404)
        self.assertEqual(self.db.rows["rides"], [])

    def test_cancelled_event_is_rejected(self):
        self.db.rows["events"][0]["status"] = "cancelled"
        self.assertEqual(self.publish().status_code, 409)
        self.assertEqual(self.listing().status_code, 409)
        self.assertEqual(self.db.rows["rides"], [])

    def test_database_must_be_configured(self):
        self.mock_db.return_value = None
        self.assertEqual(self.publish().status_code, 503)
        self.assertEqual(self.listing().status_code, 503)

    def test_event_lookup_failure_is_reported(self):
        self.db.failure = "events"
        self.assertEqual(self.publish().status_code, 502)
        self.assertEqual(self.listing().status_code, 502)

    def test_failed_save_is_not_reported_as_success(self):
        self.db.failure = "rides"
        response = self.publish()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private", response.text)

    def test_empty_insert_response_is_not_reported_as_success(self):
        self.db.empty_insert = True
        self.assertEqual(self.publish().status_code, 502)

    def test_list_contains_only_current_events_active_rides(self):
        self.publish()
        ride = self.db.rows["rides"][0]
        self.db.rows["rides"].extend(
            [
                {**ride, "id": str(uuid4()), "event_id": OTHER_EVENT_ID},
                {**ride, "id": str(uuid4()), "status": "cancelled"},
            ]
        )
        response = self.listing()
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.json()["items"]], [ride["id"]])

    def test_list_does_not_return_or_select_contact_details(self):
        self.publish()
        self.db.rows["rides"][0].update(
            phone="0501234567", email="private@example.com", password_hash="private"
        )
        row = self.listing().json()["items"][0]
        self.assertEqual(set(row), set(RIDE_FIELDS.split(",")))
        self.assertNotIn("private", str(row))
        self.assertIn(("rides", RIDE_FIELDS), self.db.projections)

    def test_empty_event_returns_empty_list(self):
        self.assertEqual(self.listing().json(), {"items": []})

    def test_list_failure_is_reported(self):
        self.db.failure = "rides"
        response = self.listing()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private", response.text)

    def test_invalid_event_id_is_rejected(self):
        self.assertEqual(self.listing("1").status_code, 422)
