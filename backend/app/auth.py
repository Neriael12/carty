import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional

_TOKEN_TTL_SECONDS = 7 * 24 * 60 * 60
_PBKDF2_ITERATIONS = 100_000


def _get_secret() -> bytes:
    secret = os.getenv("JWT_SECRET", "carty-dev-secret-change-in-prod").strip()
    return secret.encode("utf-8")


def hash_password(password: str) -> str:
    """הצפנת סיסמה באמצעות PBKDF2-HMAC-SHA256 עם salt אקראי."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """אימות סיסמה מול hash שמור בצורה חסינה ל-timing attack."""
    try:
        algo, salt, expected_digest = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        actual_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            _PBKDF2_ITERATIONS,
        ).hex()
        return hmac.compare_digest(actual_digest, expected_digest)
    except ValueError:
        return False


def create_access_token(user_id: str, email: str, full_name: str) -> str:
    """יצירת טוקן חתום (HMAC-SHA256) לשמירת סשן משתמש."""
    payload = {
        "sub": str(user_id),
        "email": email,
        "full_name": full_name,
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    payload_b64 = base64.urlsafe_b64encode(
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
    ).decode("ascii").rstrip("=")
    sig = hmac.new(_get_secret(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def verify_access_token(token: str) -> Optional[dict]:
    """פענוח ואימות טוקן סשן; מחזיר None אם הטוקן לא תקין או פג תוקף."""
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            _get_secret(), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_b64):
            return None
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def sanitize_user(row: dict) -> dict:
    """הסרת שדה הסיסמה המוצפנת לפני החזרת פרטי המשתמש ללקוח."""
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "is_phone_verified": row.get("is_phone_verified", False),
        "created_at": row.get("created_at"),
    }
