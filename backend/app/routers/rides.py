from datetime import time
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.db import get_supabase
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Rides"])

# Explicit projection: contact details are never requested or returned here.
RIDE_FIELDS = (
    "id,event_id,driver_id,origin,direction,departure_time,return_time,pickup_notes,"
    "seats_outbound,seats_return,has_fee,fee_amount,gender_preference,status,created_at"
)


class RideDetails(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    origin: str = Field(min_length=1, max_length=200)
    direction: Literal["outbound", "return", "both"]
    departure_time: time
    return_time: Optional[time] = None
    pickup_notes: Optional[str] = Field(default=None, max_length=500)
    seats_outbound: int = Field(default=0, ge=0, le=8)
    seats_return: int = Field(default=0, ge=0, le=8)
    has_fee: bool = False
    fee_amount: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=8, decimal_places=2
    )
    gender_preference: Literal["any", "male", "female"] = "any"

    @model_validator(mode="after")
    def validate_trip(self):
        if self.direction in ("outbound", "both") and self.seats_outbound < 1:
            raise ValueError("יש להציע לפחות מקום פנוי אחד בהלוך.")
        if self.direction in ("return", "both") and self.seats_return < 1:
            raise ValueError("יש להציע לפחות מקום פנוי אחד בחזור.")
        if self.direction == "outbound" and self.seats_return:
            raise ValueError("נסיעת הלוך בלבד אינה כוללת מקומות בחזור.")
        if self.direction == "return" and self.seats_outbound:
            raise ValueError("נסיעת חזור בלבד אינה כוללת מקומות בהלוך.")
        if self.direction == "both" and self.return_time is None:
            raise ValueError("יש להזין שעת חזרה לנסיעה בשני כיוונים.")
        if self.direction != "both" and self.return_time is not None:
            raise ValueError("בנסיעה בכיוון אחד יש להזין רק את שעת היציאה.")
        if self.departure_time.tzinfo or (self.return_time and self.return_time.tzinfo):
            raise ValueError("יש להזין שעות מקומיות ללא אזור זמן.")
        if self.has_fee and self.fee_amount <= 0:
            raise ValueError("יש להזין סכום חיובי להשתתפות בהוצאות.")
        if not self.has_fee:
            self.fee_amount = Decimal("0")
        return self


class RideCreate(RideDetails):
    event_id: UUID


def _database():
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")
    return sb


def _active_event(sb, event_id: UUID):
    try:
        result = (
            sb.table("events")
            .select("id,status")
            .eq("id", str(event_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="לא ניתן לבדוק את האירוע כרגע."
        ) from exc
    if not result.data:
        raise HTTPException(status_code=404, detail="האירוע לא נמצא.")
    if result.data[0]["status"] != "active":
        raise HTTPException(status_code=409, detail="האירוע בוטל ואינו זמין לנסיעות.")


def _public_ride(row):
    return {key: row.get(key) for key in RIDE_FIELDS.split(",")}


@router.post("/rides", status_code=201)
def publish_ride(payload: RideCreate, session: dict = Depends(get_current_user)):
    """AB#79: publish a ride for the authenticated driver and selected event."""
    sb = _database()
    _active_event(sb, payload.event_id)
    values = payload.model_dump(mode="json")
    values.update(driver_id=session["user"]["id"], status="active")
    try:
        result = sb.table("rides").insert(values).execute()
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="פרסום הנסיעה נכשל. נסו שוב מאוחר יותר."
        ) from exc
    if not result.data:
        raise HTTPException(status_code=502, detail="לא התקבל אישור לשמירת הנסיעה.")
    return {"created": _public_ride(result.data[0])}


@router.get("/events/{event_id}/rides")
def list_event_rides(
    event_id: UUID,
    direction: Optional[Literal["outbound", "return", "both"]] = Query(default=None),
    departure_from: Optional[time] = Query(default=None),
    departure_to: Optional[time] = Query(default=None),
    session: dict = Depends(get_current_user),
):
    """AB#80 + AB#101 + AB#102: list active rides with optional direction & time filters."""
    sb = _database()
    _active_event(sb, event_id)

    if departure_from and departure_to and departure_from > departure_to:
        raise HTTPException(
            status_code=400,
            detail="שעת ההתחלה לא יכולה להיות מאוחרת משעת הסיום.",
        )

    try:
        query = (
            sb.table("rides")
            .select(RIDE_FIELDS)
            .eq("event_id", str(event_id))
            .eq("status", "active")
        )

        # AB#101: סינון לפי כיוון
        if direction == "outbound":
            query = query.in_("direction", ["outbound", "both"])
        elif direction == "return":
            query = query.in_("direction", ["return", "both"])
        elif direction == "both":
            query = query.eq("direction", "both")

        # AB#102: סינון לפי טווח שעת יציאה
        if departure_from is not None:
            query = query.gte("departure_time", departure_from.strftime("%H:%M:%S"))
        if departure_to is not None:
            query = query.lte("departure_time", departure_to.strftime("%H:%M:%S"))

        result = query.order("departure_time", desc=False).execute()
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="לא ניתן לטעון את הנסיעות כרגע."
        ) from exc

    return {"items": [_public_ride(row) for row in result.data]}


# AB#93 - Driver inbox. Contact information belongs to the approved contacts API.
@router.get("/rides/{id}/requests")
def driver_requests(id: UUID, session: dict = Depends(get_current_user)):
    sb = _database()
    try:
        rides = (
            sb.table("rides").select("id,event_id").eq("id", str(id))
            .eq("driver_id", session["user"]["id"]).eq("status", "active")
            .limit(1).execute()
        )
    except Exception as exc:
        raise HTTPException(502, "בדיקת הנסיעה נכשלה.") from exc
    if not rides.data:
        raise HTTPException(404, "הנסיעה אינה זמינה.")
    event_id = rides.data[0]["event_id"]
    _active_event(sb, UUID(str(event_id)))
    fields = ("id", "direction", "seats_requested", "status", "created_at")
    try:
        rows = (
            sb.table("ride_requests")
            .select(",".join(fields) + ",passenger:users!passenger_id(full_name)")
            .eq("ride_id", str(id)).eq("event_id", str(event_id))
            .order("created_at", desc=True).execute()
        )
    except Exception as exc:
        raise HTTPException(502, "לא ניתן לטעון את בקשות ההצטרפות.") from exc
    return {"items": [
        {**{key: row.get(key) for key in fields},
         "passenger_name": (row.get("passenger") or {}).get("full_name")}
        for row in rows.data
    ]}

# ==============================================================================
# AB#118 - המלצות נסיעה חכמות (AI / Scoring engine)
# ==============================================================================

@router.get("/events/{event_id}/rides/recommend")
def recommend_ride(
    event_id: UUID,
    preferred_origin: Optional[str] = Query(default=None, max_length=200),
    direction: Optional[Literal["outbound", "return", "both"]] = Query(default=None),
    preferred_time: Optional[time] = Query(default=None),
    session: dict = Depends(get_current_user),
):
    """החזרת הנסיעה המומלצת ביותר עבור המשתמש המחובר עם ציון התאמה והסבר."""
    sb = _database()
    _active_event(sb, event_id)

    user_id = session["user"]["id"]

    try:
        result = (
            sb.table("rides")
            .select(RIDE_FIELDS)
            .eq("event_id", str(event_id))
            .eq("status", "active")
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="לא ניתן לטעון נסיעות לצורך המלצה."
        ) from exc

    rides = result.data or []
    pref_origin_clean = (preferred_origin or "").strip().lower()
    pref_minutes = (
        preferred_time.hour * 60 + preferred_time.minute
        if preferred_time is not None
        else None
    )

    scored = []
    for row in rides:
        # לא ממליצים על הנסיעה של המשתמש עצמו
        if row.get("driver_id") == user_id:
            continue

        ride_dir = row.get("direction") or "outbound"
        seats_out = int(row.get("seats_outbound") or 0)
        seats_ret = int(row.get("seats_return") or 0)

        # בדיקת התאמת כיוון ומקומות פנויים
        if direction == "outbound" and (ride_dir == "return" or seats_out < 1):
            continue
        if direction == "return" and (ride_dir == "outbound" or seats_ret < 1):
            continue
        if direction == "both" and (ride_dir != "both" or seats_out < 1 or seats_ret < 1):
            continue
        if direction is None and seats_out < 1 and seats_ret < 1:
            continue

        score = 50
        reasons = []

        # 1. התאמת עיר/אזור מוצא
        origin_text = (row.get("origin") or "").strip().lower()
        if pref_origin_clean and origin_text:
            if pref_origin_clean in origin_text or origin_text in pref_origin_clean:
                score += 25
                reasons.append("מוצא תואם להעדפה שלך")
            else:
                pref_words = {w for w in pref_origin_clean.split() if len(w) > 1}
                origin_words = {w for w in origin_text.split() if len(w) > 1}
                if pref_words & origin_words:
                    score += 15
                    reasons.append("אזור מוצא קרוב להעדפה שלך")

        # 2. התאמת כיוון
        if direction and ride_dir == direction:
            score += 10
            reasons.append("מתאים בדיוק לכיוון שבחרת")
        elif direction and ride_dir == "both":
            score += 8
            reasons.append("נסיעה גמישה בשני הכיוונים")

        # 3. קרבה לשעת יציאה מועדפת
        dep_raw = row.get("departure_time")
        if pref_minutes is not None and dep_raw:
            try:
                parts = str(dep_raw).split(":")
                ride_minutes = int(parts[0]) * 60 + int(parts[1])
                diff = abs(ride_minutes - pref_minutes)
                if diff <= 15:
                    score += 20
                    reasons.append("שעת יציאה כמעט זהה לזמן שביקשת")
                elif diff <= 45:
                    score += 12
                    reasons.append("שעת יציאה קרובה לזמן שביקשת")
                elif diff <= 90:
                    score += 5
                    reasons.append("שעת יציאה בטווח סביר מההעדפה שלך")
            except Exception:
                pass

        # 4. זמינות מקומות
        total_seats = seats_out + seats_ret
        if total_seats >= 3:
            score += 8
            reasons.append("זמינות מקומות גבוהה")
        elif total_seats >= 1:
            score += 4

        # 5. ללא תשלום
        if not row.get("has_fee"):
            score += 7
            reasons.append("ללא השתתפות בעלות")

        if not reasons:
            reasons.append("נסיעה פעילה עם מקומות פנויים")

        scored.append(
            {
                **_public_ride(row),
                "match_score": min(100, score),
                "reasons": reasons,
            }
        )

    scored.sort(key=lambda item: item["match_score"], reverse=True)

    return {
        "recommended": scored[0] if scored else None,
        "alternatives": scored[1:3],
    }