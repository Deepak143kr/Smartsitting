from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import HTTPException, Request

from app.config import settings

ACCESS_COOKIE_NAME = "smartsitting_access"
ACCESS_COOKIE_MAX_AGE = 12 * 60 * 60


def configured_secret() -> str | None:
    return settings.APP_PIN or settings.APP_PASSWORD


def _signature(timestamp: str, password: str) -> str:
    payload = f"SmartSitting:{timestamp}".encode()
    return hmac.new(password.encode(), payload, hashlib.sha256).hexdigest()


def create_access_cookie(password: str) -> str:
    timestamp = str(int(time.time()))
    return f"{timestamp}.{_signature(timestamp, password)}"


def has_valid_access_cookie(cookie: str | None) -> bool:
    password = configured_secret()
    if not password:
        return True
    if not cookie:
        return False

    timestamp, separator, supplied_signature = cookie.partition(".")
    if (
        not separator
        or len(timestamp) > 12
        or not timestamp.isascii()
        or not timestamp.isdecimal()
        or len(supplied_signature) != 64
        or not supplied_signature.isascii()
    ):
        return False

    age = int(time.time()) - int(timestamp)
    if age < 0 or age > ACCESS_COOKIE_MAX_AGE:
        return False

    expected_signature = _signature(timestamp, password)
    return hmac.compare_digest(supplied_signature, expected_signature)


def require_auth(request: Request) -> None:
    if not has_valid_access_cookie(request.cookies.get(ACCESS_COOKIE_NAME)):
        raise HTTPException(status_code=401, detail="Enter the site password to continue.")
