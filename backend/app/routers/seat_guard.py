from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException

from app.db import get_supabase
from app.routers.auth import get_current_user
from app.services.seat_capacity import validate_and_reserve_seats

router = APIRouter(prefix="/api/ride-requests", tags=["Ride Requests"])


@router.post("/{request_id}/approve-guarded")
def approve_request_with_seat_guard(
    request_id: UUID,
    session: dict = Depends(get_current_user),
):
    """אישור בקשת הצטרפות תוך אכיפת מקומות פנויים ומניעת אוברבוקינג (AB#90)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    req_res = (
        sb.table("ride_requests")
        .select("*")
        .eq("id", str(request_id))
        .limit(1)
        .execute()
    )
    if not req_res.data:
        raise HTTPException(status_code=404, detail="בקשת ההצטרפות לא נמצאה.")

    req_row = req_res.data[0]
    if req_row["status"] != "pending":
        raise HTTPException(status_code=409, detail="ניתן לאשר רק בקשה בסטטוס ממתין (pending).")

    ride_res = (
        sb.table("rides")
        .select("*")
        .eq("id", req_row["ride_id"])
        .limit(1)
        .execute()
    )
    if not ride_res.data:
        raise HTTPException(status_code=404, detail="הנסיעה לא נמצאה.")

    ride = ride_res.data[0]
    if ride["driver_id"] != session["user"]["id"]:
        raise HTTPException(status_code=403, detail="רק הנהג המפרסם רשאי לאשר בקשה זו.")

    seat_updates = validate_and_reserve_seats(
        ride, req_row["direction"], int(req_row["seats_requested"])
    )

    update_query = sb.table("rides").update(seat_updates).eq("id", ride["id"])
    if "seats_outbound" in seat_updates:
        update_query = update_query.eq("seats_outbound", ride["seats_outbound"])
    if "seats_return" in seat_updates:
        update_query = update_query.eq("seats_return", ride["seats_return"])

    ride_update_res = update_query.execute()
    if not ride_update_res.data:
        raise HTTPException(
            status_code=409,
            detail="מצב המקומות השתנה במקביל. אנא נסו שוב.",
        )

    req_update_res = (
        sb.table("ride_requests")
        .update({"status": "approved"})
        .eq("id", str(request_id))
        .eq("status", "pending")
        .execute()
    )
    return {
        "approved": req_update_res.data[0] if req_update_res.data else None,
        "updated_ride": ride_update_res.data[0],
    }
