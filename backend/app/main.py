from uuid import UUID
from fastapi import FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends
from app.routers.auth import get_current_user
from pydantic import BaseModel, Field

from app.db import get_supabase, is_supabase_configured
from app.routers.auth import router as auth_router
from app.routers.driver import router as driver_router
from app.routers.contacts import router as contacts_router
from app.routers.seat_guard import router as seat_guard_router
from app.routers.rides import router as rides_router
from app.routers.events import router as events_router
from app.routers.ride_requests import router as ride_requests_router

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
app.include_router(driver_router)
app.include_router(contacts_router)
app.include_router(seat_guard_router)
app.include_router(rides_router)
app.include_router(events_router)
app.include_router(ride_requests_router)


class InfraCheckCreate(BaseModel):
    member_name: str = Field(..., min_length=1, max_length=100, description="שם איש הצוות")
    action_note: str = Field(..., min_length=1, max_length=300, description="תיאור הבדיקה")


class InfraCheckUpdate(BaseModel):
    action_note: str = Field(..., min_length=1, max_length=300, description="תיאור הבדיקה המעודכן")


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
# E2E - יוסף שמידט - עדכון רשומת בדיקה קיימת (שלב ג1)
# ==============================================================================

@app.patch("/api/infra-checks/{check_id}")
def update_infra_check(
    payload: InfraCheckUpdate,
    check_id: int = Path(..., ge=1, description="מזהה רשומת הבדיקה לעדכון"),
):
    """עדכון תיאור הבדיקה (action_note) של רשומה בטבלת infra_checks ב-Supabase."""
    action_note = payload.action_note.strip()
    if not action_note:
        raise HTTPException(status_code=400, detail="יש להזין תיאור בדיקה לא ריק.")

    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )

    try:
        response = (
            sb.table("infra_checks")
            .update({"action_note": action_note})
            .eq("id", check_id)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בעדכון רשומה ב-Supabase: {exc}") from exc

    if not response.data:
        raise HTTPException(status_code=404, detail="רשומת הבדיקה לא נמצאה.")

    return {"updated": response.data[0]}


# ==============================================================================
# מקום לבדיקות E2E נוספות של חברי הצוות (שלב ג1):
# כל חבר צוות פותח Branch נפרד ומוסיף כאן Endpoint + קריאה ממסך הפתיחה ב-Frontend
# ==============================================================================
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

# ==============================================================================
# AB#99 - ביטול בקשת הצטרפות ממתינה מצד טרמפיסט
# ==============================================================================

@app.patch("/api/ride-requests/{request_id}/cancel")
def cancel_pending_ride_request(
    request_id: UUID,
    session: dict = Depends(get_current_user),
):
    """ביטול בקשת הצטרפות בסטטוס pending של המשתמש המחובר."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase לא מוגדר עדיין בקובץ .env (יש להזין SUPABASE_URL ו-SUPABASE_KEY).",
        )

    passenger_id = session["user"]["id"]

    try:
        existing_res = (
            sb.table("ride_requests")
            .select("id,passenger_id,status")
            .eq("id", str(request_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בשליפת הבקשה מ-Supabase: {exc}",
        )

    if not existing_res.data:
        raise HTTPException(status_code=404, detail="בקשת ההצטרפות לא נמצאה.")

    req = existing_res.data[0]

    if req.get("passenger_id") != passenger_id:
        raise HTTPException(status_code=403, detail="אין לך הרשאה לבטל בקשה זו.")

    if req.get("status") != "pending":
        raise HTTPException(
            status_code=409,
            detail="ניתן לבטל כאן רק בקשה שנמצאת בסטטוס ממתינה לאישור (pending).",
        )

    try:
        update_res = (
            sb.table("ride_requests")
            .update({"status": "cancelled"})
            .eq("id", str(request_id))
            .eq("passenger_id", passenger_id)
            .eq("status", "pending")
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בביטול הבקשה ב-Supabase: {exc}",
        )

    return {"updated": update_res.data[0] if update_res.data else None}

# ==============================================================================
# AB#100 - ביטול השתתפות בנסיעה מאושרת והחזרת מקום פנוי לרכב
# ==============================================================================

@app.patch("/api/ride-requests/{request_id}/leave")
def leave_approved_ride(
    request_id: UUID,
    session: dict = Depends(get_current_user),
):
    """ביטול השתתפות בבקשה מאושרת (approved) והחזרת המקומות הפנויים לרכב."""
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
            .select("id,ride_id,passenger_id,direction,seats_requested,status")
            .eq("id", str(request_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בשליפת הבקשה מ-Supabase: {exc}",
        )

    if not req_res.data:
        raise HTTPException(status_code=404, detail="בקשת ההצטרפות לא נמצאה.")

    req = req_res.data[0]

    if req.get("passenger_id") != passenger_id:
        raise HTTPException(status_code=403, detail="אין לך הרשאה לבטל השתתפות בבקשה זו.")

    if req.get("status") != "approved":
        raise HTTPException(
            status_code=409,
            detail="ניתן לבטל השתתפות כאן רק בנסיעה שכבר אושרה (approved).",
        )

    seats_to_restore = int(req.get("seats_requested") or 1)
    direction = req.get("direction") or "outbound"
    ride_id = req.get("ride_id")

    # שליפת פרטי הרכב לעדכון המקומות הפנויים
    try:
        ride_res = (
            sb.table("rides")
            .select("id,seats_outbound,seats_return")
            .eq("id", str(ride_id))
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בשליפת הנסיעה מ-Supabase: {exc}",
        )

    if not ride_res.data:
        raise HTTPException(status_code=404, detail="הנסיעה המקושרת לא נמצאה.")

    ride = ride_res.data[0]
    seat_updates = {}
    if direction in ("outbound", "both"):
        seat_updates["seats_outbound"] = int(ride.get("seats_outbound") or 0) + seats_to_restore
    if direction in ("return", "both"):
        seat_updates["seats_return"] = int(ride.get("seats_return") or 0) + seats_to_restore

    # 1. עדכון סטטוס הבקשה ל-cancelled (מותנה בכך שעדיין approved כדי למנוע ביטול כפול)
    try:
        update_req_res = (
            sb.table("ride_requests")
            .update({"status": "cancelled"})
            .eq("id", str(request_id))
            .eq("passenger_id", passenger_id)
            .eq("status", "approved")
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בביטול ההשתתפות: {exc}",
        )

    if not update_req_res.data:
        raise HTTPException(
            status_code=409,
            detail="ההשתתפות כבר בוטלה או שאינה מאושרת.",
        )

    # 2. החזרת המקומות הפנויים לרכב
    try:
        update_ride_res = (
            sb.table("rides")
            .update(seat_updates)
            .eq("id", str(ride_id))
            .execute()
        )
    except Exception as exc:
        # ניסיון שחזור סטטוס הבקשה אם עדכון המקומות נכשל
        sb.table("ride_requests").update({"status": "approved"}).eq("id", str(request_id)).execute()
        raise HTTPException(
            status_code=502,
            detail=f"שגיאה בהחזרת המקומות הפנויים לרכב: {exc}",
        )

    return {
        "updated_request": update_req_res.data[0],
        "updated_ride": update_ride_res.data[0] if update_ride_res.data else None,
        "restored_seats": seats_to_restore,
    }