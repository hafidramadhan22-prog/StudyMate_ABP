import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import SessionToken, User


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token(byte_count: int = 32) -> str:
    return secrets.token_urlsafe(byte_count)


def create_session(db: Session, user: User) -> str:
    raw = new_token()
    db.add(
        SessionToken(
            token_hash=token_hash(raw),
            user_id=user.id,
            expires_at=datetime.utcnow() + timedelta(hours=settings.session_hours),
        )
    )
    db.commit()
    return raw


def current_user(
    db: Session = Depends(get_db),
    cookie: str | None = Cookie(default=None, alias=settings.session_cookie_name),
    authorization: str | None = Header(default=None),
) -> User:
    raw = cookie
    if not raw and authorization and authorization.lower().startswith("bearer "):
        raw = authorization[7:].strip()
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesi diperlukan.")
    session = db.scalar(
        select(SessionToken).where(
            SessionToken.token_hash == token_hash(raw),
            SessionToken.revoked_at.is_(None),
            SessionToken.expires_at > datetime.utcnow(),
        )
    )
    if not session or not session.user.active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesi tidak valid atau berakhir.")
    return session.user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Akses hanya untuk admin.")
    return user


def current_user_optional(
    db: Session = Depends(get_db),
    cookie: str | None = Cookie(default=None, alias=settings.session_cookie_name),
    authorization: str | None = Header(default=None),
) -> User | None:
    """Versi current_user yang tidak menolak tamu: dipakai endpoint yang artinya
    berubah kalau pemanggil sudah login (challenge SiTa terbinding ke akun)."""
    try:
        return current_user(db=db, cookie=cookie, authorization=authorization)
    except HTTPException:
        return None
