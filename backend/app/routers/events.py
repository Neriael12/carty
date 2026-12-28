from uuid import UUID
import re
from hmac import compare_digest
from datetime import date, time
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.db import get_supabase
from app.routers.auth import get_current_user


router = APIRouter(prefix="/api/events", tags=["Events"])


# AB#76 - Accept public invitation slugs and legacy event UUIDs.
class EventJoin(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    invitation: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,128}$")
    access_code: str = Field(min_length=1)


@router.post("/join")
def join_event(payload: EventJoin):
    """Validate an invitation without exposing the stored code."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(503, "חיבור Supabase אינו מוגדר.")

    key = payload.invitation
    column = "id" if re.fullmatch(
        r"[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}", key
    ) else "share_slug"
    try:
        result = (
            sb.table("events")
            .select("id,title,location,event_date,start_time,end_time,access_code")
            .eq(column, key)
            .eq("status", "active")
            .limit(1)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(503, "לא ניתן לאמת את הקוד כרגע. נסו שוב.") from exc

    event = result.data[0] if result.data else None
    if not event or not compare_digest(
        event["access_code"].encode(), payload.access_code.encode()
    ):
        raise HTTPException(403, "הקישור או קוד הכניסה אינם תקינים, או שהאירוע אינו פעיל.")

    return {"event": {k: v for k, v in event.items() if k != "access_code"}}


# AB#74 - Request model for creating a new event
class EventCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    title: str = Field(min_length=1)
    location: str = Field(min_length=1)
    event_date: date
    start_time: time
    access_code: str = Field(min_length=1)


# AB#74 - Create a new event and save it to the database
@router.post("", status_code=201)
def create_event(
    payload: EventCreate,
    session: dict = Depends(get_current_user)
):
    """Create a new event for the authenticated organizer."""

    sb = get_supabase()

    if sb is None:
        raise HTTPException(
            status_code=503,
            detail="חיבור Supabase אינו מוגדר."
        )

    # Prepare event data
    event = payload.model_dump(mode="json")

    # Get the organizer ID from the authenticated user
    event["organizer_id"] = session["user"]["id"]

    # Generate a unique identifier for the sharing link
    event["share_slug"] = token_urlsafe(16)

    # Save the event to the database
    try:
        result = (
            sb.table("events")
            .insert(event)
            .execute()
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="שמירת האירוע נכשלה."
        ) from exc

    if not result.data:
        raise HTTPException(
            status_code=500,
            detail="לא התקבל אישור לשמירת האירוע."
        )

    saved = result.data[0]

    return {
        "created": {
            "id": saved["id"],
            "share_slug": saved["share_slug"]
        }
    }


# AB#91 - Only organizers can read and change their own active events.
EVENT_FIELDS = ("id", "title", "location", "event_date", "start_time", "end_time", "share_slug")


class EventEdit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1)
    location: str = Field(min_length=1)
    event_date: date
    start_time: time
    end_time: time | None = None
    access_code: str | None = Field(default=None, min_length=1)


def _event_db():
    sb = get_supabase()
    if sb is None:
        raise HTTPException(503, "חיבור Supabase אינו מוגדר.")
    return sb


@router.get("/mine")
def my_events(session: dict = Depends(get_current_user)):
    sb = _event_db()
    try:
        rows = (
            sb.table("events").select(",".join(EVENT_FIELDS))
            .eq("organizer_id", session["user"]["id"]).eq("status", "active")
            .order("event_date").order("start_time").execute()
        )
    except Exception as exc:
        raise HTTPException(502, "טעינת האירועים נכשלה.") from exc
    return {"items": [{key: row.get(key) for key in EVENT_FIELDS} for row in rows.data]}


def _update_owned_event(event_id: UUID, session: dict, changes: dict):
    sb = _event_db()
    try:
        result = (
            sb.table("events").update(changes)
            .eq("id", str(event_id)).eq("organizer_id", session["user"]["id"])
            .eq("status", "active").execute()
        )
    except Exception as exc:
        raise HTTPException(502, "לא התקבל אישור לעדכון האירוע. בדקו את רשימת האירועים.") from exc
    if not result.data:
        raise HTTPException(404, "האירוע אינו זמין לעדכון.")
    return result.data[0]


@router.put("/{id}")
def edit_event(id: UUID, payload: EventEdit, session: dict = Depends(get_current_user)):
    changes = payload.model_dump(mode="json", exclude_unset=True)
    if changes.get("access_code") is None:
        changes.pop("access_code", None)
    row = _update_owned_event(id, session, changes)
    return {"event": {key: row.get(key) for key in EVENT_FIELDS}}


# AB#92 - Keep the event record and invalidate its invitation.
@router.patch("/{id}/cancel")
def cancel_event(id: UUID, session: dict = Depends(get_current_user)):
    row = _update_owned_event(id, session, {"status": "cancelled"})
    return {"event": {"id": row["id"], "status": row["status"]}}
