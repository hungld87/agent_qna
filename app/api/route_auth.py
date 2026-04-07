from typing import Any

from fastapi import APIRouter, HTTPException
from google.auth.transport import requests as grequests
from google.oauth2 import id_token
from pydantic import BaseModel
import requests

from app.core.config import GOOGLE_CLIENT_ID
from app.db.postgres import upsert_google_user

router = APIRouter()


class GoogleLoginRequest(BaseModel):
    credential: str


def _normalize_credential(raw: str) -> str:
    token = (raw or "").strip().strip('"')
    if token.startswith("Bearer "):
        token = token[len("Bearer ") :].strip()
    return token


def _looks_like_jwt(token: str) -> bool:
    # Google ID token should be JWT with 3 base64url segments.
    return token.count(".") == 2


def _verify_with_tokeninfo(token: str) -> dict[str, Any]:
    resp = requests.get(
        "https://oauth2.googleapis.com/tokeninfo",
        params={"id_token": token},
        timeout=10,
    )
    if not resp.ok:
        raise HTTPException(status_code=401, detail="Invalid Google credential (tokeninfo)")

    data = resp.json()
    aud = data.get("aud")
    if aud != GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=401, detail="Google token audience mismatch")
    return data


@router.post("/google")
def login_with_google(req: GoogleLoginRequest) -> dict[str, Any]:
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=500, detail="GOOGLE_CLIENT_ID is not configured")

    credential = _normalize_credential(req.credential)
    if not credential:
        raise HTTPException(status_code=400, detail="Missing Google credential")
    if not _looks_like_jwt(credential):
        raise HTTPException(
            status_code=400,
            detail=(
                "Google credential is not a valid ID token format. "
                "Expected JWT (header.payload.signature)."
            ),
        )

    info: dict[str, Any]
    try:
        info = id_token.verify_oauth2_token(
            credential,
            grequests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except Exception as exc:
        # Some clients may send a token format that google-auth rejects strictly.
        # Fallback to Google tokeninfo endpoint for compatibility.
        try:
            info = _verify_with_tokeninfo(credential)
        except HTTPException as fallback_exc:
            raise HTTPException(
                status_code=401,
                detail=(
                    "Invalid Google credential. "
                    f"google-auth error: {exc}. "
                    f"tokeninfo error: {fallback_exc.detail}"
                ),
            ) from exc

    email = info.get("email")
    sub = info.get("sub")
    if not email or not sub:
        raise HTTPException(status_code=400, detail="Google token missing required claims")

    saved = upsert_google_user(
        {
            "google_sub": sub,
            "email": email,
            "full_name": info.get("name", ""),
            "given_name": info.get("given_name", ""),
            "family_name": info.get("family_name", ""),
            "picture": info.get("picture", ""),
            "email_verified": bool(info.get("email_verified", False)),
        }
    )

    return {
        "ok": True,
        "user": {
            "id": saved["id"],
            "google_sub": saved["google_sub"],
            "email": saved["email"],
            "name": saved["full_name"],
            "picture": saved["picture"],
            "email_verified": saved["email_verified"],
            "last_login_at": str(saved["last_login_at"]),
        },
    }
