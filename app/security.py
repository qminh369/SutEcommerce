"""Fake token auth: token = "tok_" + base64(username)."""
import base64
import binascii
import sqlite3

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import fetch_one, get_db

TOKEN_PREFIX = "tok_"

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Token from POST /auth/login. Header: `Authorization: Bearer <token>`.",
)


def create_token(username: str) -> str:
    return TOKEN_PREFIX + base64.urlsafe_b64encode(username.encode("utf-8")).decode("ascii")


def decode_token(token: str) -> str | None:
    if not token.startswith(TOKEN_PREFIX):
        return None
    try:
        return base64.urlsafe_b64decode(token[len(TOKEN_PREFIX):].encode("ascii")).decode("utf-8")
    except (binascii.Error, UnicodeError, ValueError):
        return None


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: sqlite3.Connection = Depends(get_db),
) -> dict:
    if creds is None or creds.scheme.lower() != "bearer":
        raise _unauthorized("Not authenticated")
    username = decode_token(creds.credentials)
    if username is None:
        raise _unauthorized("Invalid token")
    user = fetch_one(db, "SELECT id, username, email, role FROM users WHERE username = ?", (username,))
    if user is None:
        raise _unauthorized("Invalid token")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user
