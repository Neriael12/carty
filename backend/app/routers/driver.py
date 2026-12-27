from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.routers.auth import get_current_user
from app.routers.rides import RIDE_FIELDS, RideDetails
from app.services.driver_management import (
    database,
    execute_operation,
    public_driver_ride,
)

router = APIRouter(prefix="/api", tags=["Driver management"])
DriverSession = Annotated[dict, Depends(get_current_user)]


@router.get("/driver/rides")
def my_rides(session: DriverSession, event_id: UUID | None = None):
    """AB#94: owner-only rides with approved seats separated from free seats."""
    sb = database()
    try:
        query = (
            sb.table("rides").select(RIDE_FIELDS).eq("driver_id", session["user"]["id"])
        )
        if event_id:
            query = query.eq("event_id", str(event_id))
        rides = query.order("created_at", desc=True).execute().data or []
        if not rides:
            return {"items": []}
        approved = (
            sb.table("ride_requests")
            .select("ride_id,direction,seats_requested")
            .in_("ride_id", [r["id"] for r in rides])
            .eq("status", "approved")
            .execute()
            .data
            or []
        )
    except Exception as exc:
        raise HTTPException(502, "לא ניתן לטעון את הנסיעות שלך כרגע.") from exc
    counts = {r["id"]: {"outbound": 0, "return": 0} for r in rides}
    for request in approved:
        for direction in ("outbound", "return"):
            if request["direction"] in (direction, "both"):
                counts[request["ride_id"]][direction] += request["seats_requested"]
    return {
        "items": [
            public_driver_ride(
                r, counts[r["id"]]["outbound"], counts[r["id"]]["return"]
            )
            for r in rides
        ]
    }


@router.put("/rides/{ride_id}")
def edit_ride(ride_id: UUID, payload: RideDetails, session: DriverSession):
    """AB#94: submitted seat counts are totals, including approved passengers."""
    row = execute_operation(
        "driver_edit_ride",
        {
            "p_ride_id": str(ride_id),
            "p_driver_id": session["user"]["id"],
            "p_values": payload.model_dump(mode="json"),
        },
    )
    return {"updated": public_driver_ride(row)}


@router.patch("/rides/{ride_id}/cancel")
def cancel_ride(ride_id: UUID, session: DriverSession):
    """AB#95: cancel the ride and pending/approved requests atomically."""
    result = execute_operation(
        "driver_cancel_ride",
        {"p_ride_id": str(ride_id), "p_driver_id": session["user"]["id"]},
    )
    return {
        "updated": public_driver_ride(result["updated"]),
        "cancelled_requests": result["cancelled_requests"],
    }
