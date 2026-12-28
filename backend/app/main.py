from typing import Literal, Optional
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends
from app.routers.auth import get_current_user
from pydantic import BaseModel, Field

from app.db import get_supabase, is_supabase_configured
from app.routers.auth import router as auth_router
from app.routers.contacts import router as contacts_router
from app.routers.seat_guard import router as seat_guard_router
from app.routers.rides import router as rides_router
from app.routers.events import router as events_router

app = FastAPI(
    title="CARTY API",
    description="Backend API for CARTY event carpooling app",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(contacts_router)
app.include_router(seat_guard_router)
app.include_router(rides_router)
app.include_router(events_router)


class InfraCheckCreate(BaseModel):
    member_name: str = Field(..., min_length=1, max_length=100, description="שם איש הצוות")
    action_note: str = Field(..., min_length=1, max_length=300, description="תיאור הבדיקה")


@app.get("/api/health")
def health_check():
    """בדיקת תקינות השרת ומצב הגדרת החיבור ל-Supabase."""
    return {
        "status": "ok",
        "service": "carty-backend",
        "supabase_configured": is_supabase_configured(),
    }


@app.get("/api/infra-checks")
def list_infra_checks():
    """קריאת רשומות בדיקת התשתית מתוך Supabase (פעולת READ מקצה לקצה)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )
    try:
        response = (
            sb.table("infra_checks")
            .select("*")
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        return {"items": response.data}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בקריאה מ-Supabase: {exc}")


@app.post("/api/infra-checks", status_code=201)
def create_infra_check(payload: InfraCheckCreate):
    """כתיבת רשומת בדיקת תשתית אל Supabase (פעולת WRITE מקצה לקצה)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )
    try:
        response = (
            sb.table("infra_checks")
            .insert({
                "member_name": payload.member_name,
                "action_note": payload.action_note,
            })
            .execute()
        )
        return {"created": response.data}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בכתיבה ל-Supabase: {exc}")


@app.get("/api/infra-checks/count")
def get_infra_checks_count():
    """ספירת כמות הרשומות בטבלת infra_checks."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )
    try:
        response = sb.table("infra_checks").select("id", count="exact").execute()
        return {"count": response.count}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בספירת רשומות: {exc}")


# ==============================================================================
# E2E - אייל מרסיאנו - חיפוש רשומות לפי שם חבר צוות
# ==============================================================================

@app.get("/api/infra-checks/stats")
def get_infra_checks_stats(
    member_name: str = Query(..., min_length=1, max_length=100),
):
    """בדיקת E2E של מאיר: סטטיסטיקת בדיקות כללית ולפי חבר צוות."""
    member_name = member_name.strip()
    if not member_name:
        raise HTTPException(status_code=400, detail="יש להזין שם חבר צוות.")
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")
    try:
        total = sb.table("infra_checks").select("id", count="exact").limit(1).execute()
        member = (
            sb.table("infra_checks")
            .select("id", count="exact")
            .eq("member_name", member_name)
            .limit(1)
            .execute()
        )
        return {
            "total_count": total.count,
            "member_count": member.count,
            "member_name": member_name,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail="שגיאה בטעינת סטטיסטיקת הבדיקות.") from exc


@app.get("/api/infra-checks/search")
def search_infra_checks(
    name: str = Query(..., min_length=1, max_length=100)
):
    """חיפוש רשומות לפי שם חבר צוות."""
    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="יש להזין שם לחיפוש",
        )

    sb = get_supabase()

    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase אינו מוגדר",
        )

    try:
        response = (
            sb.table("infra_checks")
            .select("*")
            .ilike("member_name", f"%{name}%")
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        return {"items": response.data}

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="שגיאה בחיפוש רשומות ב-Supabase",
        ) from exc


# ==============================================================================
# מקום לבדיקות E2E נוספות של חברי הצוות (שלב ג1):
# כל חבר צוות פותח Branch נפרד ומוסיף כאן Endpoint + קריאה ממסך הפתיחה ב-Frontend
# ==============================================================================


# ==============================================================================
# AB#83 - שליחת בקשת הצטרפות לטרמפ (שמירה בסטטוס pending)
# ==============================================================================

class RideRequestCreate(BaseModel):
    ride_id: UUID
    event_id: UUID
    passenger_id: UUID
    direction: Literal["outbound", "return", "both"] = "outbound"
    seats_requested: int = Field(default=1, ge=1)
    note: Optional[str] = Field(default=None, max_length=500)


@app.post("/api/ride-requests", status_code=201)
def create_ride_request(payload: RideRequestCreate):
    """שמירת בקשת הצטרפות לנסיעה בטבלת ride_requests בסטטוס pending."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )

    try:
        response = (
            sb.table("ride_requests")
            .insert({
                "ride_id": str(payload.ride_id),
                "event_id": str(payload.event_id),
                "passenger_id": str(payload.passenger_id),
                "direction": payload.direction,
                "seats_requested": payload.seats_requested,
                "note": payload.note.strip() if payload.note else None,
                "status": "pending",
            })
            .execute()
        )
        return {"created": response.data[0] if response.data else None}
    except Exception as exc:
        error_text = str(exc).lower()
        if "duplicate key" in error_text or "23505" in error_text:
            raise HTTPException(
                status_code=409,
                detail="כבר נשלחה בקשת הצטרפות לנסיעה הזו.",
            )
        raise HTTPException(
            status_code=500,
            detail=f"שגיאה בשליחת בקשת ההצטרפות ל-Supabase: {exc}",
        )

# ==============================================================================
# AB#98 - צפייה בסטטוס בקשות ההצטרפות שלי (טרמפיסט)
# ==============================================================================

@app.get("/api/ride-requests/my")
def list_my_ride_requests(session: dict = Depends(get_current_user)):
    """החזרת כל בקשות ההצטרפות של המשתמש המחובר בצירוף פרטי נסיעה ואירוע."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )

    passenger_id = session["user"]["id"]

    try:
        req_res = (
            sb.table("ride_requests")
            .select("*")
            .eq("passenger_id", passenger_id)
            .order("created_at", desc=True)
            .execute()
        )
        requests = req_res.data or []
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בטעינת בקשות ההצטרפות: {exc}",
        )

    if not requests:
        return {"items": []}

    ride_ids = list({r["ride_id"] for r in requests if r.get("ride_id")})
    event_ids = list({r["event_id"] for r in requests if r.get("event_id")})

    rides_by_id = {}
    events_by_id = {}

    try:
        if ride_ids:
            rides_res = (
                sb.table("rides")
                .select("id,origin,direction,departure_time,return_time,status")
                .in_("id", ride_ids)
                .execute()
            )
            rides_by_id = {row["id"]: row for row in (rides_res.data or [])}

        if event_ids:
            events_res = (
                sb.table("events")
                .select("id,title,location,event_date,start_time")
                .in_("id", event_ids)
                .execute()
            )
            events_by_id = {row["id"]: row for row in (events_res.data or [])}
    except Exception:
        # גם אם השלמת הפרטים נכשלה, נחזיר את הבקשות הבסיסיות
        pass

    items = []
    for req in requests:
        items.append({
            **req,
            "ride": rides_by_id.get(req.get("ride_id")),
            "event": events_by_id.get(req.get("event_id")),
        })

    return {"items": items}