import re
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.auth import (
    create_access_token,
    hash_password,
    sanitize_user,
    verify_access_token,
    verify_password,
)
from app.db import get_supabase

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100, description="שם מלא")
    email: str = Field(..., min_length=5, max_length=150, description="כתובת אימייל")
    phone: str = Field(..., min_length=9, max_length=20, description="מספר טלפון")
    password: str = Field(..., min_length=6, max_length=100, description="סיסמה (לפחות 6 תווים)")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("יש להזין שם מלא (לפחות 2 תווים)")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned):
            raise ValueError("כתובת אימייל אינה תקינה")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = re.sub(r"[\s\-()]", "", v.strip())
        if not re.match(r"^\+?\d{9,15}$", digits):
            raise ValueError("מספר טלפון אינו תקין")
        return digits


@router.post("/register", status_code=201)
def register_user(payload: RegisterRequest):
    """רישום משתמש חדש בטבלת users והחזרת טוקן סשן (AB#72)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    existing_email = (
        sb.table("users").select("id").eq("email", payload.email).limit(1).execute()
    )
    if existing_email.data:
        raise HTTPException(status_code=409, detail="כתובת האימייל כבר רשומה במערכת.")

    existing_phone = (
        sb.table("users").select("id").eq("phone", payload.phone).limit(1).execute()
    )
    if existing_phone.data:
        raise HTTPException(status_code=409, detail="מספר הטלפון כבר רשום במערכת.")

    try:
        res = (
            sb.table("users")
            .insert({
                "full_name": payload.full_name,
                "email": payload.email,
                "phone": payload.phone,
                "password_hash": hash_password(payload.password),
            })
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בשמירת המשתמש: {exc}") from exc

    if not res.data:
        raise HTTPException(status_code=500, detail="לא התקבלה רשומה מ-Supabase.")

    user = sanitize_user(res.data[0])
    token = create_access_token(user["id"], user["email"], user["full_name"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150, description="כתובת אימייל")
    password: str = Field(..., min_length=1, max_length=100, description="סיסמה")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


@router.post("/login")
def login_user(payload: LoginRequest):
    """התחברות למשתמש קיים ויצירת טוקן סשן (AB#73)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    res = (
        sb.table("users")
        .select("*")
        .eq("email", payload.email)
        .limit(1)
        .execute()
    )
    if not res.data or not verify_password(payload.password, res.data[0]["password_hash"]):
        raise HTTPException(status_code=401, detail="אימייל או סיסמה שגויים.")

    user = sanitize_user(res.data[0])
    token = create_access_token(user["id"], user["email"], user["full_name"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me")
def get_current_user(authorization: str = Header(default="")):
    """אימות טוקן סשן והחזרת פרטי המשתמש המחובר (AB#73)."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="חסר טוקן הזדהות.")

    token = authorization.removeprefix("Bearer ").strip()
    payload = verify_access_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="טוקן לא תקין או פג תוקף.")

    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    res = sb.table("users").select("*").eq("id", payload["sub"]).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=401, detail="משתמש לא נמצא.")

    return {"user": sanitize_user(res.data[0])}


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100, description="שם מלא")
    phone: str = Field(..., min_length=9, max_length=20, description="מספר טלפון")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("יש להזין שם מלא (לפחות 2 תווים)")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = re.sub(r"[\s\-()]", "", v.strip())
        if not re.match(r"^\+?\d{9,15}$", digits):
            raise ValueError("מספר טלפון אינו תקין")
        return digits


@router.put("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    session: dict = Depends(get_current_user),
):
    """עדכון פרטי פרופיל אישי של המשתמש המחובר (AB#88)."""
    sb = get_supabase()
    if sb is None:
        raise HTTPException(status_code=503, detail="חיבור Supabase אינו מוגדר.")

    user_id = session["user"]["id"]
    existing_phone = (
        sb.table("users")
        .select("id")
        .eq("phone", payload.phone)
        .neq("id", user_id)
        .limit(1)
        .execute()
    )
    if existing_phone.data:
        raise HTTPException(status_code=409, detail="מספר הטלפון כבר משויך למשתמש אחר.")

    try:
        res = (
            sb.table("users")
            .update({
                "full_name": payload.full_name,
                "phone": payload.phone,
            })
            .eq("id", user_id)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"שגיאה בעדכון הפרופיל: {exc}") from exc

    if not res.data:
        raise HTTPException(status_code=404, detail="משתמש לא נמצא.")

    user = sanitize_user(res.data[0])
    token = create_access_token(user["id"], user["email"], user["full_name"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }
