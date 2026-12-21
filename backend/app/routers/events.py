from datetime import date, time
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.db import get_supabase
from app.routers.auth import get_current_user


router = APIRouter(prefix="/api/events", tags=["Events"])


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