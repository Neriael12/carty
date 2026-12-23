from fastapi import HTTPException


def validate_and_reserve_seats(ride: dict, direction: str, seats_requested: int) -> dict:
    """אימות זמינות מקומות ומניעת אוברבוקינג בעת אישור בקשת הצטרפות (AB#90)."""
    if ride.get("status") != "active":
        raise HTTPException(status_code=409, detail="לא ניתן לאשר בקשה לנסיעה שאינה פעילה.")

    if seats_requested < 1:
        raise HTTPException(status_code=400, detail="מספר המקומות המבוקש חייב להיות לפחות 1.")

    ride_dir = ride.get("direction")
    seats_out = int(ride.get("seats_outbound") or 0)
    seats_ret = int(ride.get("seats_return") or 0)

    if direction == "outbound":
        if ride_dir not in ("outbound", "both"):
            raise HTTPException(status_code=409, detail="הנסיעה אינה כוללת כיוון הלוך.")
        if seats_out < seats_requested:
            raise HTTPException(status_code=409, detail="אין מספיק מקומות פנויים בכיוון הלוך.")
        return {"seats_outbound": seats_out - seats_requested}

    if direction == "return":
        if ride_dir not in ("return", "both"):
            raise HTTPException(status_code=409, detail="הנסיעה אינה כוללת כיוון חזור.")
        if seats_ret < seats_requested:
            raise HTTPException(status_code=409, detail="אין מספיק מקומות פנויים בכיוון חזור.")
        return {"seats_return": seats_ret - seats_requested}

    if direction == "both":
        if ride_dir != "both":
            raise HTTPException(status_code=409, detail="הנסיעה אינה דו-כיוונית.")
        if seats_out < seats_requested or seats_ret < seats_requested:
            raise HTTPException(status_code=409, detail="אין מספיק מקומות פנויים בשני הכיוונים.")
        return {
            "seats_outbound": seats_out - seats_requested,
            "seats_return": seats_ret - seats_requested,
        }

    raise HTTPException(status_code=400, detail="כיוון בקשה לא תקין.")
