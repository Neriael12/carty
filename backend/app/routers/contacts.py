from fastapi import APIRouter, Depends, HTTPException

from app.db import get_supabase
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api/ride-requests", tags=["Ride Requests"])


@router.get("/approved-contacts")
def list_approved_contacts(session: dict = Depends(get_current_user)):
    """חשיפת פרטי קשר מאובטחת רק עבור בקשות הצטרפות שאושרו (AB#89)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    user_id = session["user"]["id"]

    try:
        approved_reqs = (
            sb.table("ride_requests")
            .select("id,ride_id,event_id,passenger_id,direction,seats_requested,status")
            .eq("status", "approved")
            .execute()
        ).data or []
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בטעינת בקשות מאושרות: {exc}") from exc

    if not approved_reqs:
        return {"items": []}

    ride_ids = list({r["ride_id"] for r in approved_reqs})
    rides_res = (
        sb.table("rides")
        .select("id,driver_id,origin,direction,departure_time,return_time,status")
        .in_("id", ride_ids)
        .execute()
    ).data or []
    rides_by_id = {r["id"]: r for r in rides_res}

    relevant = []
    other_user_ids = set()
    for req in approved_reqs:
        ride = rides_by_id.get(req["ride_id"])
        if not ride:
            continue
        if req["passenger_id"] == user_id:
            other_user_ids.add(ride["driver_id"])
            relevant.append((req, ride, ride["driver_id"], "driver"))
        elif ride["driver_id"] == user_id:
            other_user_ids.add(req["passenger_id"])
            relevant.append((req, ride, req["passenger_id"], "passenger"))

    if not relevant:
        return {"items": []}

    users_res = (
        sb.table("users")
        .select("id,full_name,phone,email")
        .in_("id", list(other_user_ids))
        .execute()
    ).data or []
    users_by_id = {u["id"]: u for u in users_res}

    items = []
    for req, ride, contact_id, contact_role in relevant:
        contact = users_by_id.get(contact_id)
        if not contact:
            continue
        items.append({
            "request_id": req["id"],
            "ride_id": ride["id"],
            "event_id": req["event_id"],
            "contact_role": contact_role,
            "full_name": contact["full_name"],
            "phone": contact["phone"],
            "email": contact["email"],
            "origin": ride["origin"],
            "direction": req["direction"],
            "departure_time": ride["departure_time"],
        })

    return {"items": items}
