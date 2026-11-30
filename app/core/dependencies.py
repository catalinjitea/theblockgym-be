from typing import Optional

from fastapi import Cookie, Depends, HTTPException, Response, status

from app.core.database import get_db
from app.core.security import decode_access_token, issue_access_token, set_auth_cookie, token_needs_refresh
from app.models.user import User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


# ── Dependency: optional user (no error if unauthenticated) ──────────────────
async def get_optional_user(
    response: Response,
    access_token: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    try:
        return await get_current_user(response=response, access_token=access_token, db=db)
    except HTTPException:
        return None


# ── Dependency: get current user from cookie ──────────────────────────────────
async def get_current_user(
    response: Response,
    access_token: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.")

    claims = decode_access_token(access_token)
    user_id = claims.get("sub") if claims else None
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.")

    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")

    # Sliding session: activity pushes the expiry forward. The cookie rides on
    # whatever response the route builds; routes that return a Response object
    # directly drop it, and the next request picks up the refresh instead.
    if token_needs_refresh(claims):
        token, lifetime = issue_access_token(user.id, auth_time=claims.get("auth_time"))
        set_auth_cookie(response, token, lifetime)
    return user


# ── Require authenticated user ────────────────────────────────────────────────
async def require_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user


# ── Require admin ─────────────────────────────────────────────────────────────
async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required."
        )
    return current_user


# ── Require trainer ───────────────────────────────────────────────────────────
async def require_trainer(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_trainer and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Trainer access required."
        )
    return current_user
