import unittest
from fastapi import HTTPException

from app.services.seat_capacity import validate_and_reserve_seats


class SeatCapacityTests(unittest.TestCase):
    def test_outbound_ok(self):
        ride = {"status": "active", "direction": "outbound", "seats_outbound": 2, "seats_return": 0}
        self.assertEqual(validate_and_reserve_seats(ride, "outbound", 1), {"seats_outbound": 1})

    def test_outbound_full_raises_409(self):
        ride = {"status": "active", "direction": "outbound", "seats_outbound": 0, "seats_return": 0}
        with self.assertRaises(HTTPException) as ctx:
            validate_and_reserve_seats(ride, "outbound", 1)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_both_requires_both_directions(self):
        ride = {"status": "active", "direction": "both", "seats_outbound": 2, "seats_return": 1}
        self.assertEqual(
            validate_and_reserve_seats(ride, "both", 1),
            {"seats_outbound": 1, "seats_return": 0},
        )
        ride_no_ret = {"status": "active", "direction": "both", "seats_outbound": 2, "seats_return": 0}
        with self.assertRaises(HTTPException) as ctx:
            validate_and_reserve_seats(ride_no_ret, "both", 1)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_inactive_ride_raises_409(self):
        ride = {"status": "cancelled", "direction": "outbound", "seats_outbound": 3, "seats_return": 0}
        with self.assertRaises(HTTPException) as ctx:
            validate_and_reserve_seats(ride, "outbound", 1)
        self.assertEqual(ctx.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
