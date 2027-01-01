from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.db import get_supabase
from app.routers.auth import get_current_user
from app.services.driver_management import raise_operation_error

router = APIRouter(prefix="/api/ride-requests", tags=["Ride requests"])


class RideRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ride_id: UUID
    event_id: UUID
    passenger_id: Optional[UUID] = None
    direction: Literal["outbound", "return", "both"]
    seats_requested: int = Field(default=1, ge=1, le=8)
    note: Optional[str] = Field(default=None, max_length=500)


@router.post("", status_code=201)
def create_ride_request(
    payload: RideRequestCreate, session: dict = Depends(get_current_user)
):
    """AB#82, AB#83: request only directions and seats offered by this ride."""
    passenger_id = session["user"]["id"]
    if payload.passenger_id is not None and str(payload.passenger_id) != passenger_id:
        raise HTTPException(
            status_code=403, detail="בקשת ההצטרפות חייבת להיות עבור המשתמש המחובר."
        )
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    try:
        result = (
            sb.table("rides")
            .select(
                "id,event_id,driver_id,direction,seats_outbound,seats_return,status"
            )
            .eq("id", str(payload.ride_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="לא ניתן לבדוק את הנסיעה כרגע."
        ) from exc
    if not result.data:
        raise HTTPException(status_code=404, detail="הנסיעה לא נמצאה.")
    ride = result.data[0]
    if ride["event_id"] != str(payload.event_id):
        raise HTTPException(status_code=400, detail="הנסיעה אינה שייכת לאירוע שנבחר.")
    if ride["status"] != "active":
        raise HTTPException(status_code=409, detail="הנסיעה אינה פעילה.")
    if ride["driver_id"] == passenger_id:
        raise HTTPException(
            status_code=400, detail="אין צורך לבקש להצטרף לנסיעה שפרסמת בעצמך."
        )

    requested = (
        {"outbound", "return"} if payload.direction == "both" else {payload.direction}
    )
    offered = (
        {"outbound", "return"} if ride["direction"] == "both" else {ride["direction"]}
    )
    if not requested.issubset(offered):
        raise HTTPException(
            status_code=400, detail="כיוון הבקשה אינו מוצע בנסיעה שנבחרה."
        )
    for direction in requested:
        if ride[f"seats_{direction}"] < payload.seats_requested:
            raise HTTPException(
                status_code=409, detail="אין מספיק מקומות פנויים בכיוון שבחרת."
            )

    try:
        event = (
            sb.table("events")
            .select("status")
            .eq("id", str(payload.event_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="לא ניתן לבדוק את האירוע כרגע."
        ) from exc
    if not event.data or event.data[0]["status"] != "active":
        raise HTTPException(status_code=409, detail="האירוע אינו פעיל.")

        # AB#117: מניעת כפילות לאותה נסיעה (אך מותר לשלוח בקשות לנהגים אחרים באותו אירוע)
        try:
            existing_res = (
                sb.table("ride_requests")
                .select("id,status")
                .eq("ride_id", str(payload.ride_id))
                .eq("passenger_id", passenger_id)
                .in_("status", ["pending", "approved"])
                .limit(1)
                .execute()
            )
        except Exception as exc:
            raise HTTPException(
                status_code=502, detail="לא ניתן לבדוק בקשות קיימות כרגע."
            ) from exc

        if existing_res.data:
            existing_status = existing_res.data[0].get("status")
            detail = (
                "כבר אושרה לך השתתפות בנסיעה הזו."
                if existing_status == "approved"
                else "כבר נשלחה בקשת הצטרפות ממתינה לנסיעה הזו."
            )
            raise HTTPException(status_code=409, detail=detail)
    try:
        result = (
            sb.table("ride_requests")
            .insert(
                {
                    "ride_id": str(payload.ride_id),
                    "event_id": str(payload.event_id),
                    "passenger_id": passenger_id,
                    "direction": payload.direction,
                    "seats_requested": payload.seats_requested,
                    "note": payload.note.strip() if payload.note else None,
                    "status": "pending",
                }
            )
            .execute()
        )
    except Exception as exc:
        raise_operation_error(exc)
        if (
            getattr(exc, "code", None) == "23505"
            or "23505" in str(exc)
            or "duplicate key" in str(exc).lower()
        ):
            raise HTTPException(
                status_code=409, detail="כבר נשלחה בקשת הצטרפות לנסיעה הזו."
            ) from exc
        raise HTTPException(
            status_code=502, detail="לא ניתן לשלוח את בקשת ההצטרפות כרגע."
        ) from exc
    if not result.data:
        raise HTTPException(status_code=502, detail="לא התקבל אישור לשמירת הבקשה.")
    return {"created": result.data[0]}
