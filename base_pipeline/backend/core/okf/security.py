import hmac
from typing import Optional

from fastapi import Header, HTTPException

from config import OKF_ADMIN_TOKEN, OKF_READ_TOKEN


def extract_bearer_token(authorization: Optional[str]) -> str:
    if not authorization:
        return ""
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return ""


def is_admin_authorized(authorization: Optional[str]) -> bool:
    configured = (OKF_ADMIN_TOKEN or "").strip()
    if not configured:
        return False
    token = extract_bearer_token(authorization)
    if not token:
        return False
    return hmac.compare_digest(token, configured)


def is_read_authorized(authorization: Optional[str]) -> bool:
    if is_admin_authorized(authorization):
        return True
    configured = (OKF_READ_TOKEN or "").strip()
    if not configured:
        return False
    token = extract_bearer_token(authorization)
    if not token:
        return False
    return hmac.compare_digest(token, configured)


def require_admin_bearer(authorization: Optional[str] = Header(default=None)) -> str:
    if not (OKF_ADMIN_TOKEN or "").strip():
        raise HTTPException(status_code=503, detail="OKF_ADMIN_TOKEN is not configured on the server.")
    if not is_admin_authorized(authorization):
        raise HTTPException(status_code=401, detail="Invalid or missing OKF admin Bearer token.")
    return "owner"
