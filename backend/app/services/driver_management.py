from fastapi import HTTPException

from app.db import get_supabase
from app.routers.rides import RIDE_FIELDS

ERRORS = {
    "ride_not_found": (404, "הנסיעה לא נמצאה."),
    "not_driver": (403, "רק הנהג שפרסם את הנסיעה רשאי לנהל אותה."),
    "ride_inactive": (409, "הנסיעה כבר אינה פעילה."),
    "event_inactive": (409, "האירוע כבר אינו פעיל."),
    "capacity_below_approved": (
        409,
        "מספר המקומות הכולל אינו יכול להיות קטן ממספר הנוסעים שכבר אושרו.",
    ),
    "approved_direction_conflict": (409, "לא ניתן להסיר כיוון שכבר אושרו אליו נוסעים."),
    "invalid_ride": (422, "פרטי הנסיעה אינם תקינים."),
    "request_event_mismatch": (400, "הבקשה אינה שייכת לאירוע של הנסיעה."),
    "self_request": (400, "אין צורך לבקש להצטרף לנסיעה שפרסמת בעצמך."),
    "request_direction_unavailable": (409, "כיוון הבקשה כבר אינו מוצע בנסיעה."),
    "insufficient_seats": (409, "אין מספיק מקומות פנויים בכיוון המבוקש."),
}


def raise_operation_error(exc):
    message = getattr(exc, "message", str(exc))
    if message in ERRORS:
        status, detail = ERRORS[message]
        raise HTTPException(status, detail) from exc


def database():
    sb = get_supabase()
    if sb is None:
        raise HTTPException(503, "חיבור Supabase אינו מוגדר.")
    return sb


def public_driver_ride(row, approved_outbound=0, approved_return=0):
    return {
        **{field: row.get(field) for field in RIDE_FIELDS.split(",")},
        "approved_outbound": row.get("approved_outbound", approved_outbound),
        "approved_return": row.get("approved_return", approved_return),
    }


def execute_operation(name, arguments):
    try:
        result = database().rpc(name, arguments).execute()
    except HTTPException:
        raise
    except Exception as exc:
        raise_operation_error(exc)
        if getattr(exc, "code", "") == "PGRST202":
            raise HTTPException(503, "ניהול הנסיעות אינו זמין כרגע.") from exc
        raise HTTPException(
            502, "עדכון הנסיעה נכשל. יש לרענן את הרשימה לפני ניסיון נוסף."
        ) from exc
    if not isinstance(result.data, dict):
        raise HTTPException(502, "לא התקבל אישור לעדכון הנסיעה.")
    return result.data
