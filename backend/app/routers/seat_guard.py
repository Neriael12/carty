from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.routers.auth import get_current_user
from app.services.driver_management import approve_driver_request

router = APIRouter(prefix="/api/ride-requests", tags=["Ride Requests"])


@router.post("/{request_id}/approve-guarded")
def approve_request_with_seat_guard(
    request_id: UUID,
    session: Annotated[dict, Depends(get_current_user)],
):
    """AB#90 / AB#96: keep the legacy URL on the same atomic approval path."""
    return approve_driver_request(request_id, session["user"]["id"])
