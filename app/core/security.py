import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Response
from jose import JWTError, jwt
from passlib.context import CryptContext

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-this-in-production")
ALGORITHM = "HS256"

# Sessions slide: authenticated requests reissue the token (at most once per
# TOKEN_REFRESH_AFTER), so users and admins alike are logged out only after
# ACCESS_TOKEN_EXPIRE_MINUTES without using the site. SESSION_MAX_DAYS after
# logging in the session ends regardless, so a stolen cookie can't be kept
# alive forever.
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", str(7 * 24 * 60)))
SESSION_MAX_DAYS = int(os.getenv("SESSION_MAX_DAYS", "30"))
TOKEN_REFRESH_AFTER = timedelta(days=1)

IS_PRODUCTION = os.getenv("ENVIRONMENT", "development") == "production"
COOKIE_NAME = "access_token"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Password ──────────────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

# ── JWT ───────────────────────────────────────────────────────────────────────
def _now_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())

def issue_access_token(user_id: int | str, auth_time: Optional[int] = None) -> tuple[str, int]:
    """Create a session token; returns it with its lifetime in seconds.

    auth_time is when the session began (unix seconds). Omit it at login;
    a refresh passes the original through so the SESSION_MAX_DAYS cap holds.
    """
    now = _now_ts()
    if auth_time is None:
        auth_time = now
    expires_at = min(
        now + ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        auth_time + SESSION_MAX_DAYS * 24 * 60 * 60,
    )
    claims = {"sub": str(user_id), "iat": now, "auth_time": auth_time, "exp": expires_at}
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM), expires_at - now

def decode_access_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

def token_needs_refresh(claims: dict) -> bool:
    # Tokens from before sliding sessions have no iat; refresh them right away.
    issued_at = claims.get("iat")
    if not isinstance(issued_at, int):
        return True
    return _now_ts() - issued_at >= TOKEN_REFRESH_AFTER.total_seconds()

def set_auth_cookie(response: Response, token: str, max_age_seconds: int) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="none" if IS_PRODUCTION else "lax",
        max_age=max_age_seconds,
        path="/",
    )

def create_unsubscribe_token(user_id: int) -> str:
    return jwt.encode({"sub": str(user_id), "purpose": "unsubscribe"}, SECRET_KEY, algorithm=ALGORITHM)

def decode_unsubscribe_token(token: str) -> Optional[int]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"verify_exp": False})
        if payload.get("purpose") != "unsubscribe":
            return None
        sub = payload.get("sub")
        return int(sub) if sub else None
    except (JWTError, ValueError):
        return None
