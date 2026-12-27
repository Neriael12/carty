"""Real PostgreSQL + PostgREST integration tests (opt in with an isolated DB).

Set CARTY_TEST_DATABASE_URL and point SUPABASE_URL at that same test database.
The normal unit suite skips these tests when the test DSN is absent.
"""

import os
import unittest
from urllib.parse import urlparse
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import get_current_user

TEST_DSN = os.getenv("CARTY_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_DSN, "requires isolated PostgreSQL and PostgREST")
class DriverDatabaseCase(unittest.TestCase):
    def setUp(self):
        import psycopg

        if not urlparse(TEST_DSN).path.endswith(("_test", "_check")):
            raise RuntimeError("Use a dedicated database ending in _test or _check")
        self.db = psycopg.connect(TEST_DSN, autocommit=True)
        self.addCleanup(self.db.close)
        self.driver, self.passenger, self.other = [str(uuid4()) for _ in range(3)]
        self.event, self.ride = str(uuid4()), str(uuid4())
        for user_id in (self.driver, self.passenger, self.other):
            self.db.execute(
                "insert into users(id,full_name,email,phone,password_hash) values(%s,%s,%s,%s,'test')",
                (user_id, "נוסע לבדיקה", f"{user_id}@example.test", user_id),
            )
        self.addCleanup(self.cleanup_rows)
        self.db.execute(
            """insert into events(id,organizer_id,title,location,event_date,start_time,access_code,share_slug)
               values(%s,%s,'בדיקת ספרינט','ירושלים','2027-01-01','18:00','1234',%s)""",
            (self.event, self.driver, str(uuid4())),
        )
        self.db.execute(
            """insert into rides(id,event_id,driver_id,origin,direction,departure_time,return_time,seats_outbound,seats_return)
               values(%s,%s,%s,'ירושלים','both','18:00','23:00',3,3)""",
            (self.ride, self.event, self.driver),
        )
        self.actor = self.driver
        app.dependency_overrides[get_current_user] = lambda: {
            "user": {"id": self.actor}
        }
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)

    def cleanup_rows(self):
        self.db.execute(
            "delete from users where id = any(%s::uuid[])",
            ([self.driver, self.passenger, self.other],),
        )

    def request(self, direction="both", status="pending", seats=1, passenger=None):
        request_id = str(uuid4())
        self.db.execute(
            """insert into ride_requests(id,ride_id,event_id,passenger_id,direction,status,seats_requested)
               values(%s,%s,%s,%s,%s,%s,%s)""",
            (
                request_id,
                self.ride,
                self.event,
                passenger or self.passenger,
                direction,
                status,
                seats,
            ),
        )
        return request_id

    def values(self, **changes):
        return {
            "origin": " תל אביב ",
            "direction": "both",
            "departure_time": "17:00",
            "return_time": "23:30",
            "seats_outbound": 3,
            "seats_return": 3,
            **changes,
        }

    def edit(self, **changes):
        return self.client.put(f"/api/rides/{self.ride}", json=self.values(**changes))

    def ride_row(self):
        from psycopg.rows import dict_row

        with self.db.cursor(row_factory=dict_row) as cursor:
            return cursor.execute(
                "select * from rides where id=%s", (self.ride,)
            ).fetchone()


class DriverEditTests(DriverDatabaseCase):
    def test_edit_all_directions_and_normalize_values(self):
        for direction in ("outbound", "return", "both"):
            with self.subTest(direction=direction):
                response = self.edit(
                    direction=direction,
                    seats_outbound=0 if direction == "return" else 3,
                    seats_return=0 if direction == "outbound" else 2,
                    return_time="23:30" if direction == "both" else None,
                )
                self.assertEqual(response.status_code, 200, response.text)
                row = response.json()["updated"]
                self.assertEqual(row["direction"], direction)
                self.assertEqual(row["origin"], "תל אביב")
                self.assertEqual(row["driver_id"], self.driver)
                self.assertEqual(row["event_id"], self.event)

    def test_edit_capacity_is_total_including_approved(self):
        self.request(status="approved", seats=2)
        response = self.edit(seats_outbound=3, seats_return=2)
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["updated"]
        self.assertEqual((row["seats_outbound"], row["seats_return"]), (1, 0))
        self.assertEqual((row["approved_outbound"], row["approved_return"]), (2, 2))

    def test_cannot_reduce_capacity_or_remove_approved_direction(self):
        self.request(status="approved", seats=2)
        before = self.ride_row()
        self.assertEqual(self.edit(seats_outbound=1).status_code, 409)
        self.assertEqual(
            self.edit(
                direction="outbound", seats_return=0, return_time=None
            ).status_code,
            409,
        )
        self.assertEqual(self.ride_row(), before)

    def test_only_owner_can_edit(self):
        self.actor = self.other
        before = self.ride_row()
        self.assertEqual(self.edit().status_code, 403)
        self.assertEqual(self.ride_row(), before)

    def test_inactive_ride_or_event_cannot_be_edited(self):
        self.db.execute("update rides set status='cancelled' where id=%s", (self.ride,))
        self.assertEqual(self.edit().status_code, 409)
        self.db.execute("update rides set status='active' where id=%s", (self.ride,))
        self.db.execute(
            "update events set status='cancelled' where id=%s", (self.event,)
        )
        self.assertEqual(self.edit().status_code, 409)

    def test_missing_ride_and_invalid_edit(self):
        self.assertEqual(self.edit(driver_id=self.other).status_code, 422)
        self.assertEqual(self.edit(event_id=self.event).status_code, 422)
        self.assertEqual(self.edit(seats_outbound=-1).status_code, 422)
        self.ride = str(uuid4())
        self.assertEqual(self.edit().status_code, 404)

    def test_owned_list_counts_approved_separately_and_filters_owner_event(self):
        self.request(status="approved", seats=2)
        self.request(status="pending", passenger=self.other)
        response = self.client.get(f"/api/driver/rides?event_id={self.event}")
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["items"][0]
        self.assertEqual(row["approved_outbound"], 2)
        self.assertEqual(row["approved_return"], 2)
        self.assertNotIn("phone", row)
        self.assertEqual(
            self.client.get(f"/api/driver/rides?event_id={uuid4()}").json()["items"], []
        )
        self.actor = self.other
        self.assertEqual(self.client.get("/api/driver/rides").json()["items"], [])

    def test_management_requires_authentication(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.edit().status_code, 401)
        self.assertEqual(self.client.get("/api/driver/rides").status_code, 401)
