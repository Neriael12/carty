from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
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
