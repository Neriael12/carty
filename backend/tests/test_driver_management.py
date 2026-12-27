"""Real PostgreSQL + PostgREST integration tests (opt in with an isolated DB).

Set CARTY_TEST_DATABASE_URL and point SUPABASE_URL at that same test database.
The normal unit suite skips these tests when the test DSN is absent.
"""

import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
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
        self.user_ids = [self.driver, self.passenger, self.other]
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
            (self.user_ids,),
        )

    def new_passenger(self):
        user_id = str(uuid4())
        self.user_ids.append(user_id)
        self.db.execute(
            "insert into users(id,full_name,email,phone,password_hash) values(%s,'נוסע נוסף',%s,%s,'test')",
            (user_id, f"{user_id}@example.test", user_id),
        )
        return user_id

    def fail_request_update(self, target_status):
        """Inject a DB failure to verify that the whole operation rolls back."""
        from psycopg import sql

        name = "test_fail_" + uuid4().hex
        self.db.execute(
            sql.SQL("""create function {}() returns trigger language plpgsql as $$
            begin if new.ride_id = {}::uuid and new.status = {} then
            raise exception 'injected failure'; end if; return new; end; $$""").format(
                sql.Identifier(name), sql.Literal(self.ride), sql.Literal(target_status)
            )
        )
        self.addCleanup(
            lambda: self.db.execute(
                sql.SQL("drop function {}() cascade").format(sql.Identifier(name))
            )
        )
        self.db.execute(
            sql.SQL(
                "create trigger {} before update on ride_requests for each row execute function {}()"
            ).format(sql.Identifier(name), sql.Identifier(name))
        )

    def parallel(self, *statements):
        import psycopg

        barrier = Barrier(len(statements))

        def run(statement):
            with psycopg.connect(TEST_DSN, autocommit=True) as connection:
                barrier.wait(timeout=5)
                try:
                    connection.execute("set statement_timeout = '5s'")
                    return connection.execute(*statement).fetchone()[0]
                except psycopg.Error as exc:
                    return exc.diag.message_primary

        with ThreadPoolExecutor(max_workers=len(statements)) as executor:
            return list(executor.map(run, statements))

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

    def request_status(self, request_id):
        return self.db.execute(
            "select status from ride_requests where id=%s", (request_id,)
        ).fetchone()[0]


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

    def test_owned_list_counts_each_approved_leg_independently(self):
        self.request(direction="outbound", status="approved", seats=2)
        self.request(direction="return", status="approved", passenger=self.other)
        row = self.client.get("/api/driver/rides").json()["items"][0]
        self.assertEqual((row["approved_outbound"], row["approved_return"]), (2, 1))


class DriverCancelTests(DriverDatabaseCase):
    def cancel(self):
        return self.client.patch(f"/api/rides/{self.ride}/cancel")

    def test_cancel_cascades_only_live_requests_and_hides_ride_and_contacts(self):
        for status in ("pending", "approved", "rejected", "cancelled"):
            self.request(status=status, passenger=self.new_passenger())
        self.assertEqual(
            len(
                self.client.get("/api/ride-requests/approved-contacts").json()["items"]
            ),
            1,
        )
        result = self.cancel()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["cancelled_requests"], 2)
        self.assertEqual(self.ride_row()["status"], "cancelled")
        statuses = [
            row[0]
            for row in self.db.execute(
                "select status from ride_requests where ride_id=%s", (self.ride,)
            )
        ]
        self.assertCountEqual(
            statuses, ["cancelled", "cancelled", "rejected", "cancelled"]
        )
        self.assertEqual(
            self.client.get(f"/api/events/{self.event}/rides").json()["items"], []
        )
        self.assertEqual(
            self.client.get("/api/ride-requests/approved-contacts").json()["items"], []
        )

    def test_repeat_cancel_is_safe(self):
        self.request()
        self.assertEqual(self.cancel().json()["cancelled_requests"], 1)
        result = self.cancel()
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["cancelled_requests"], 0)

    def test_cancel_only_owner_and_authentication(self):
        self.actor = self.other
        self.assertEqual(self.cancel().status_code, 403)
        self.assertEqual(self.ride_row()["status"], "active")
        app.dependency_overrides.clear()
        self.assertEqual(self.cancel().status_code, 401)

    def test_cancel_can_clean_up_after_cancelled_event(self):
        self.request()
        self.db.execute(
            "update events set status='cancelled' where id=%s", (self.event,)
        )
        self.assertEqual(self.cancel().status_code, 200)

    def test_cancel_missing_ride(self):
        self.ride = str(uuid4())
        self.assertEqual(self.cancel().status_code, 404)

    def test_cancel_failure_rolls_back_ride_and_requests(self):
        request_id = self.request(status="approved")
        self.fail_request_update("cancelled")
        response = self.cancel()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("injected", response.text)
        self.assertEqual(self.ride_row()["status"], "active")
        self.assertEqual(
            self.db.execute(
                "select status from ride_requests where id=%s", (request_id,)
            ).fetchone()[0],
            "approved",
        )

    def test_concurrent_request_cannot_remain_pending_after_cancel(self):
        results = self.parallel(
            ("select driver_cancel_ride(%s,%s)", (self.ride, self.driver)),
            (
                "insert into ride_requests(ride_id,event_id,passenger_id,direction) values(%s,%s,%s,'both') returning id",
                (self.ride, self.event, self.passenger),
            ),
        )
        self.assertIsInstance(results[0], dict)
        self.assertEqual(self.ride_row()["status"], "cancelled")
        self.assertEqual(
            self.db.execute(
                "select count(*) from ride_requests where ride_id=%s and status in ('pending','approved')",
                (self.ride,),
            ).fetchone()[0],
            0,
        )

    def test_late_request_and_changed_direction_are_rejected_at_database(self):
        self.assertEqual(self.cancel().status_code, 200)
        import psycopg

        with self.assertRaisesRegex(psycopg.Error, "ride_inactive"):
            self.request()
        self.db.execute(
            "update rides set status='active',direction='outbound',seats_return=0 where id=%s",
            (self.ride,),
        )
        with self.assertRaisesRegex(psycopg.Error, "request_direction_unavailable"):
            self.request(direction="both")


class DriverApproveTests(DriverDatabaseCase):
    def approve(self, request_id):
        return self.client.patch(f"/api/ride-requests/{request_id}/approve")

    def test_approval_reserves_exact_requested_directions(self):
        for direction, expected in (
            ("outbound", (1, 3)),
            ("return", (3, 1)),
            ("both", (1, 1)),
        ):
            with self.subTest(direction=direction):
                self.db.execute(
                    "update rides set seats_outbound=3,seats_return=3 where id=%s",
                    (self.ride,),
                )
                request_id = self.request(
                    direction=direction, seats=2, passenger=self.new_passenger()
                )
                response = self.approve(request_id)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["approved"]["status"], "approved")
                row = self.ride_row()
                self.assertEqual((row["seats_outbound"], row["seats_return"]), expected)

    def test_legacy_guard_uses_same_atomic_approval(self):
        request_id = self.request()
        result = self.client.post(f"/api/ride-requests/{request_id}/approve-guarded")
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.ride_row()["seats_outbound"], 2)
        self.assertEqual(self.approve(request_id).status_code, 409)
        self.assertEqual(self.ride_row()["seats_outbound"], 2)

    def test_approval_rechecks_capacity_and_direction(self):
        request_id = self.request(seats=2)
        self.db.execute("update rides set seats_return=1 where id=%s", (self.ride,))
        self.assertEqual(self.approve(request_id).status_code, 409)
        self.assertEqual(self.ride_row()["seats_outbound"], 3)
        self.assertEqual(self.request_status(request_id), "pending")
        self.db.execute(
            "update rides set direction='outbound',seats_return=0 where id=%s",
            (self.ride,),
        )
        self.assertEqual(self.approve(request_id).status_code, 409)

    def test_only_pending_requests_can_be_approved(self):
        for status in ("approved", "rejected", "cancelled"):
            with self.subTest(status=status):
                request_id = self.request(status=status, passenger=self.new_passenger())
                self.assertEqual(self.approve(request_id).status_code, 409)
                self.assertEqual(self.request_status(request_id), status)
        self.assertEqual(self.ride_row()["seats_outbound"], 3)

    def test_approval_owner_authentication_and_missing_request(self):
        request_id = self.request()
        self.actor = self.other
        self.assertEqual(self.approve(request_id).status_code, 403)
        self.assertEqual(self.request_status(request_id), "pending")
        self.actor = self.driver
        self.assertEqual(self.approve(uuid4()).status_code, 404)
        app.dependency_overrides.clear()
        self.assertEqual(self.approve(request_id).status_code, 401)

    def test_approval_checks_event_ride_and_event_binding(self):
        request_id = self.request()
        self.db.execute(
            "update events set status='cancelled' where id=%s", (self.event,)
        )
        self.assertEqual(self.approve(request_id).status_code, 409)
        self.db.execute("update events set status='active' where id=%s", (self.event,))
        self.db.execute("update rides set status='cancelled' where id=%s", (self.ride,))
        self.assertEqual(self.approve(request_id).status_code, 409)
        self.db.execute("update rides set status='active' where id=%s", (self.ride,))
        # A mismatched legacy row must never be approved.
        self.db.execute(
            "insert into events(id,organizer_id,title,location,event_date,start_time,access_code,share_slug) select %s,organizer_id,title,location,event_date,start_time,access_code,%s from events where id=%s",
            (self.other, str(uuid4()), self.event),
        )
        self.db.execute(
            "update ride_requests set event_id=%s where id=%s", (self.other, request_id)
        )
        self.assertEqual(self.approve(request_id).status_code, 400)

    def test_failure_rolls_back_seat_reservation(self):
        request_id = self.request()
        self.fail_request_update("approved")
        response = self.approve(request_id)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("injected", response.text)
        self.assertEqual(self.request_status(request_id), "pending")
        self.assertEqual(self.ride_row()["seats_outbound"], 3)
        self.assertEqual(self.ride_row()["seats_return"], 3)

    def test_concurrent_same_request_only_reserves_once(self):
        request_id = self.request()
        statement = ("select driver_approve_request(%s,%s)", (request_id, self.driver))
        results = self.parallel(statement, statement)
        self.assertEqual(
            sum(isinstance(result, dict) for result in results), 1, results
        )
        self.assertIn("request_not_pending", results)
        self.assertEqual(self.ride_row()["seats_outbound"], 2)
        self.assertEqual(self.ride_row()["seats_return"], 2)

    def test_owned_list_is_consistent_with_a_concurrent_approval(self):
        request_id = self.request()
        results = self.parallel(
            ("select driver_approve_request(%s,%s)", (request_id, self.driver)),
            ("select driver_list_rides(%s,%s)", (self.driver, self.event)),
        )
        self.assertIsInstance(results[0], dict, results)
        row = results[1]["items"][0]
        self.assertEqual(row["seats_outbound"] + row["approved_outbound"], 3)
        self.assertEqual(row["seats_return"] + row["approved_return"], 3)

    def test_competing_approvals_cannot_overbook(self):
        self.db.execute(
            "update rides set seats_outbound=1,seats_return=1 where id=%s", (self.ride,)
        )
        first, second = self.request(), self.request(passenger=self.other)
        results = self.parallel(
            *[
                ("select driver_approve_request(%s,%s)", (request_id, self.driver))
                for request_id in (first, second)
            ]
        )
        self.assertEqual(
            sum(isinstance(result, dict) for result in results), 1, results
        )
        self.assertIn("insufficient_seats", results)
        self.assertEqual(self.ride_row()["seats_outbound"], 0)
        self.assertEqual(self.ride_row()["seats_return"], 0)
        self.assertCountEqual(
            [self.request_status(first), self.request_status(second)],
            ["approved", "pending"],
        )

    def test_concurrent_approval_and_cancellation_leave_no_approved_request(self):
        request_id = self.request()
        results = self.parallel(
            ("select driver_approve_request(%s,%s)", (request_id, self.driver)),
            ("select driver_cancel_ride(%s,%s)", (self.ride, self.driver)),
        )
        self.assertIsInstance(results[1], dict, results)
        self.assertEqual(self.ride_row()["status"], "cancelled")
        self.assertEqual(self.request_status(request_id), "cancelled")

    def test_edit_racing_approval_preserves_total_capacity(self):
        from psycopg.types.json import Jsonb

        request_id = self.request(seats=2)
        results = self.parallel(
            ("select driver_approve_request(%s,%s)", (request_id, self.driver)),
            (
                "select driver_edit_ride(%s,%s,%s)",
                (
                    self.ride,
                    self.driver,
                    Jsonb(
                        self.values(
                            seats_outbound=1,
                            seats_return=1,
                            has_fee=False,
                            fee_amount=0,
                            gender_preference="any",
                        )
                    ),
                ),
            ),
        )
        row = self.ride_row()
        approved = 2 if self.request_status(request_id) == "approved" else 0
        self.assertIn(row["seats_outbound"] + approved, (1, 3), results)
        self.assertEqual(
            sum(isinstance(result, dict) for result in results), 1, results
        )

    def test_incoming_list_is_owner_only_and_has_no_contact_details(self):
        request_id = self.request()
        url = f"/api/driver/requests?ride_id={self.ride}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.text)
        row = response.json()["items"][0]
        self.assertEqual(row["id"], request_id)
        self.assertEqual(row["passenger_name"], "נוסע לבדיקה")
        self.assertFalse({"phone", "email", "password_hash"} & row.keys())
        self.assertEqual(
            self.client.get("/api/ride-requests/approved-contacts").json()["items"], []
        )

        self.actor = self.other
        self.assertEqual(self.client.get(url).status_code, 403)
        self.actor = self.driver
        self.assertEqual(self.approve(request_id).status_code, 200)
        self.assertEqual(
            len(
                self.client.get("/api/ride-requests/approved-contacts").json()["items"]
            ),
            1,
        )
        self.actor = self.passenger
        self.assertEqual(
            len(
                self.client.get("/api/ride-requests/approved-contacts").json()["items"]
            ),
            1,
        )
        self.actor = self.other
        self.assertEqual(
            self.client.get("/api/ride-requests/approved-contacts").json()["items"], []
        )


class DriverRejectTests(DriverDatabaseCase):
    def reject(self, request_id):
        return self.client.patch(f"/api/ride-requests/{request_id}/reject")

    def test_reject_does_not_change_capacity_or_expose_contacts(self):
        request_id = self.request()
        before = self.ride_row()
        response = self.reject(request_id)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["rejected"]["status"], "rejected")
        self.assertEqual(self.ride_row(), before)
        self.assertEqual(
            self.client.get("/api/ride-requests/approved-contacts").json()["items"], []
        )

    def test_reject_owner_authentication_missing_and_terminal_requests(self):
        request_id = self.request()
        self.actor = self.other
        self.assertEqual(self.reject(request_id).status_code, 403)
        self.actor = self.driver
        self.assertEqual(self.reject(uuid4()).status_code, 404)
        for status in ("approved", "rejected", "cancelled"):
            self.db.execute(
                "update ride_requests set status=%s where id=%s", (status, request_id)
            )
            self.assertEqual(self.reject(request_id).status_code, 409)
            self.assertEqual(self.request_status(request_id), status)
        app.dependency_overrides.clear()
        self.assertEqual(self.reject(request_id).status_code, 401)

    def test_reject_inactive_ride_or_event(self):
        request_id = self.request()
        self.db.execute("update rides set status='cancelled' where id=%s", (self.ride,))
        self.assertEqual(self.reject(request_id).status_code, 409)
        self.db.execute("update rides set status='active' where id=%s", (self.ride,))
        self.db.execute(
            "update events set status='cancelled' where id=%s", (self.event,)
        )
        self.assertEqual(self.reject(request_id).status_code, 409)

    def test_rejection_failure_does_not_report_success(self):
        request_id = self.request()
        self.fail_request_update("rejected")
        response = self.reject(request_id)
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("injected", response.text)
        self.assertEqual(self.request_status(request_id), "pending")
        self.assertEqual(self.ride_row()["seats_outbound"], 3)

    def test_simultaneous_rejections_only_one_succeeds(self):
        request_id = self.request()
        statement = ("select driver_reject_request(%s,%s)", (request_id, self.driver))
        results = self.parallel(statement, statement)
        self.assertEqual(
            sum(isinstance(result, dict) for result in results), 1, results
        )
        self.assertIn("request_not_pending", results)
        self.assertEqual(self.request_status(request_id), "rejected")
        self.assertEqual(self.ride_row()["seats_outbound"], 3)

    def test_simultaneous_approval_and_rejection_have_one_final_state(self):
        request_id = self.request()
        results = self.parallel(
            ("select driver_approve_request(%s,%s)", (request_id, self.driver)),
            ("select driver_reject_request(%s,%s)", (request_id, self.driver)),
        )
        self.assertEqual(
            sum(isinstance(result, dict) for result in results), 1, results
        )
        self.assertIn("request_not_pending", results)
        expected_free = 2 if self.request_status(request_id) == "approved" else 3
        self.assertEqual(self.ride_row()["seats_outbound"], expected_free)
        self.assertEqual(self.ride_row()["seats_return"], expected_free)
