import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from test_rides import DRIVER_ID, EVENT_ID, OTHER_EVENT_ID, MemoryDB

from app.main import app
from app.routers.auth import get_current_user

PASSENGER_ID = "44444444-4444-4444-8444-444444444444"


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDB()
        self.db.rows["ride_requests"] = []
        self.user = {"id": DRIVER_ID}
        app.dependency_overrides[get_current_user] = lambda: {"user": self.user}
        self.addCleanup(app.dependency_overrides.clear)
        self.patches = [
            patch("app.routers.rides.get_supabase", return_value=self.db),
            patch("app.routers.ride_requests.get_supabase", return_value=self.db),
        ]
        for patcher in self.patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(app)
        self.ride = self.publish()

    def publish(self, direction="outbound"):
        self.user = {"id": DRIVER_ID}
        response = self.client.post(
            "/api/rides",
            json={
                "event_id": EVENT_ID,
                "origin": "ירושלים",
                "direction": direction,
                "departure_time": "18:30",
                "return_time": "00:30" if direction == "both" else None,
                "seats_outbound": 2 if direction != "return" else 0,
                "seats_return": 3 if direction != "outbound" else 0,
            },
        )
        self.assertEqual(response.status_code, 201)
        self.user = {"id": PASSENGER_ID}
        return response.json()["created"]

    def request(self, **changes):
        payload = {
            "ride_id": self.ride["id"],
            "event_id": EVENT_ID,
            "passenger_id": PASSENGER_ID,
            "direction": "outbound",
            **changes,
        }
        return self.client.post("/api/ride-requests", json=payload)

    def test_request_direction_matches_every_published_ride_type(self):
        for offered in ["outbound", "return", "both"]:
            self.ride = self.publish(offered)
            for requested in ["outbound", "return", "both"]:
                self.db.rows["ride_requests"].clear()
                with self.subTest(offered=offered, requested=requested):
                    response = self.request(direction=requested)
                    allowed = offered == "both" or offered == requested
                    self.assertEqual(response.status_code, 201 if allowed else 400)
                    if allowed:
                        row = response.json()["created"]
                        self.assertEqual(row["direction"], requested)
                        self.assertEqual(row["ride_id"], self.ride["id"])
                        self.assertEqual(row["passenger_id"], PASSENGER_ID)
                        self.assertEqual(row["status"], "pending")
                    else:
                        self.assertEqual(self.db.rows["ride_requests"], [])

    def test_full_outbound_leg_allows_only_a_return_request(self):
        self.ride = self.publish("both")
        self.db.rows["rides"][-1]["seats_outbound"] = 0
        self.assertEqual(self.request(direction="outbound").status_code, 409)
        self.assertEqual(self.request(direction="both").status_code, 409)
        self.assertEqual(self.request(direction="return").status_code, 201)

    def test_full_return_leg_allows_only_an_outbound_request(self):
        self.ride = self.publish("both")
        self.db.rows["rides"][-1]["seats_return"] = 0
        self.assertEqual(self.request(direction="return").status_code, 409)
        self.assertEqual(self.request(direction="both").status_code, 409)
        self.assertEqual(self.request(direction="outbound").status_code, 201)

    def test_both_directions_require_enough_seats_in_each_leg(self):
        self.ride = self.publish("both")
        self.assertEqual(
            self.request(direction="both", seats_requested=3).status_code, 409
        )
        self.assertEqual(
            self.request(direction="both", seats_requested=2).status_code, 201
        )

    def test_pending_request_does_not_reserve_seats(self):
        self.assertEqual(self.request(seats_requested=2).status_code, 201)
        self.assertEqual(self.db.rows["rides"][0]["seats_outbound"], 2)

    def test_request_requires_login(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.request().status_code, 401)
        self.assertEqual(self.db.rows["ride_requests"], [])

    def test_passenger_id_is_taken_from_authenticated_session(self):
        payload = {
            "ride_id": self.ride["id"],
            "event_id": EVENT_ID,
            "direction": "outbound",
        }
        response = self.client.post("/api/ride-requests", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["created"]["passenger_id"], PASSENGER_ID)
        self.assertEqual(self.request(passenger_id=DRIVER_ID).status_code, 403)

    def test_driver_cannot_request_own_ride(self):
        self.user = {"id": DRIVER_ID}
        self.assertEqual(self.request(passenger_id=DRIVER_ID).status_code, 400)

    def test_request_must_match_the_selected_event(self):
        self.assertEqual(self.request(event_id=OTHER_EVENT_ID).status_code, 400)
        self.assertEqual(self.db.rows["ride_requests"], [])

    def test_missing_or_cancelled_ride_is_rejected(self):
        self.assertEqual(self.request(ride_id=str(uuid4())).status_code, 404)
        self.db.rows["rides"][0]["status"] = "cancelled"
        self.assertEqual(self.request().status_code, 409)

    def test_cancelled_or_missing_event_is_rejected(self):
        self.db.rows["events"][0]["status"] = "cancelled"
        self.assertEqual(self.request().status_code, 409)
        self.db.rows["events"].clear()
        self.assertEqual(self.request().status_code, 409)

    def test_invalid_direction_and_seat_counts_are_rejected(self):
        for values in [
            {"direction": "unknown"},
            {"seats_requested": 0},
            {"seats_requested": 9},
        ]:
            with self.subTest(values=values):
                self.assertEqual(self.request(**values).status_code, 422)

    def test_missing_direction_is_rejected_instead_of_defaulting_to_outbound(self):
        response = self.client.post(
            "/api/ride-requests",
            json={"ride_id": self.ride["id"], "event_id": EVENT_ID},
        )
        self.assertEqual(response.status_code, 422)

    def test_unconfigured_database_is_reported(self):
        with patch("app.routers.ride_requests.get_supabase", return_value=None):
            self.assertEqual(self.request().status_code, 503)

    def test_database_failures_are_reported_without_internal_details(self):
        for table in ["rides", "events", "ride_requests"]:
            with self.subTest(table=table):
                self.db.failure = table
                response = self.request()
                self.assertEqual(response.status_code, 502)
                self.assertNotIn("private", response.text)

    def test_empty_insert_does_not_report_success(self):
        self.db.empty_insert = True
        self.assertEqual(self.request().status_code, 502)

    def test_duplicate_request_returns_409(self):
        original = self.db.table

        def duplicate(name):
            if name == "ride_requests":
                raise RuntimeError("23505 duplicate key")
            return original(name)

        with patch.object(self.db, "table", side_effect=duplicate):
            self.assertEqual(self.request().status_code, 409)

    def test_note_is_trimmed(self):
        self.assertEqual(
            self.request(note="  תחנה מרכזית  ").json()["created"]["note"],
            "תחנה מרכזית",
        )
