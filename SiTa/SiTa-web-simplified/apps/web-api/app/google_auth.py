import base64
import hashlib
import secrets
from datetime import datetime, timedelta
from urllib.parse import quote, urlencode

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .google_calendar import decrypt_secret, encrypt_secret, write_google_credential
from .models import GoogleIdentity, GoogleLoginState, LinkOtp, User
from .security import new_token, token_hash
from .services import audit


GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_CALENDAR_SCOPES = (
    "https://www.googleapis.com/auth/calendar.freebusy",
    "https://www.googleapis.com/auth/calendar.events",
)


def require_google_login_configuration() -> None:
    if not settings.allow_google_login:
        raise HTTPException(status_code=503, detail="Login Google dinonaktifkan di backend.")
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(status_code=503, detail="OAuth Google belum dikonfigurasi di backend.")
    if not settings.google_login_redirect_uri:
        raise HTTPException(status_code=503, detail="SITA_GOOGLE_LOGIN_REDIRECT_URI belum dikonfigurasi.")


def safe_return_to(value: str | None) -> str:
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return "/"


def web_redirect(path: str) -> str:
    return f"{settings.public_web_url.rstrip('/')}{path}"


def create_login_authorization(db: Session, return_to: str | None) -> str:
    require_google_login_configuration()
    state = new_token(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    db.add(
        GoogleLoginState(
            state_hash=token_hash(state),
            code_verifier=verifier,
            return_to=safe_return_to(return_to),
            expires_at=datetime.utcnow() + timedelta(minutes=10),
        )
    )
    db.commit()
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_login_redirect_uri,
            "response_type": "code",
            "scope": " ".join([*settings.google_login_scopes.split(), *GOOGLE_CALENDAR_SCOPES]),
            "access_type": "offline",
            "prompt": "select_account",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    return f"{GOOGLE_AUTH_URL}?{query}"


def consume_login_state(db: Session, state: str) -> GoogleLoginState:
    row = db.get(GoogleLoginState, token_hash(state))
    if (
        not row
        or row.used_at is not None
        or row.expires_at <= datetime.utcnow()
    ):
        raise HTTPException(status_code=400, detail="State login Google tidak valid atau kedaluwarsa.")
    return row


def identity_for_sub(db: Session, google_sub: str) -> GoogleIdentity | None:
    return db.scalar(
        select(GoogleIdentity).where(
            GoogleIdentity.google_sub == google_sub,
            GoogleIdentity.revoked_at.is_(None),
        )
    )


def identity_for_user(db: Session, user_id: str) -> GoogleIdentity | None:
    return db.scalar(
        select(GoogleIdentity).where(
            GoogleIdentity.user_id == user_id,
            GoogleIdentity.revoked_at.is_(None),
        )
    )


def user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email.ilike(email.strip()), User.active.is_(True)))


def link_google_identity(db: Session, user: User, google_sub: str, google_email: str) -> GoogleIdentity:
    identity = GoogleIdentity(user_id=user.id, google_sub=google_sub, google_email=google_email)
    db.add(identity)
    audit(db, user.id, "auth.google.linked", "user", user.id, googleEmail=google_email)
    db.commit()
    db.refresh(identity)
    return identity


def _stage_calendar_tokens(login_state: GoogleLoginState, tokens: dict, external_email: str) -> None:
    scopes = tokens.get("scope", "")
    if not settings.fernet_key or not any(scope in scopes for scope in GOOGLE_CALENDAR_SCOPES):
        return
    try:
        login_state.calendar_access_encrypted = encrypt_secret(tokens.get("access_token") or "")
        if tokens.get("refresh_token"):
            login_state.calendar_refresh_encrypted = encrypt_secret(tokens["refresh_token"])
        login_state.calendar_expires_at = datetime.utcnow() + timedelta(seconds=max(60, int(tokens.get("expires_in", 3600))))
        login_state.calendar_scopes = scopes
        login_state.calendar_external_email = external_email
    except HTTPException:
        return  # simpan token kalender gagal; login tidak boleh ikut gagal.


def attach_login_calendar(db: Session, user: User, login_state: GoogleLoginState) -> None:
    if not login_state.calendar_access_encrypted or login_state.calendar_attached_at:
        return
    write_google_credential(
        db,
        user.id,
        access_token=decrypt_secret(login_state.calendar_access_encrypted),
        refresh_token=decrypt_secret(login_state.calendar_refresh_encrypted)
        if login_state.calendar_refresh_encrypted
        else None,
        token_expires_at=login_state.calendar_expires_at,
        scopes=login_state.calendar_scopes or "",
        external_email=login_state.calendar_external_email,
    )
    login_state.calendar_attached_at = datetime.utcnow()
    audit(db, user.id, "calendar.google.auto_connected", "user", user.id, externalEmail=login_state.calendar_external_email)


def attach_pending_calendar(db: Session, user: User, google_sub: str) -> None:
    candidate = db.scalar(
        select(GoogleLoginState)
        .where(
            GoogleLoginState.google_sub == google_sub,
            GoogleLoginState.calendar_access_encrypted.is_not(None),
            GoogleLoginState.calendar_attached_at.is_(None),
            GoogleLoginState.expires_at > datetime.utcnow(),
        )
        .order_by(GoogleLoginState.created_at.desc())
    )
    if candidate:
        attach_login_calendar(db, user, candidate)


async def exchange_login_code(db: Session, state: str, code: str) -> tuple[GoogleLoginState, dict]:
    require_google_login_configuration()
    login_state = consume_login_state(db, state)
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "code": code,
                "code_verifier": login_state.code_verifier,
                "grant_type": "authorization_code",
                "redirect_uri": settings.google_login_redirect_uri,
            },
        )
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail="Google menolak pertukaran authorization code.")
        tokens = response.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise HTTPException(status_code=502, detail="Google tidak mengembalikan access token.")
        profile = await client.get(GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
        if profile.status_code >= 400:
            raise HTTPException(status_code=502, detail="Profil Google tidak dapat dibaca.")
        userinfo = profile.json()
    google_sub = userinfo.get("sub")
    google_email = userinfo.get("email")
    if not google_sub or not google_email:
        raise HTTPException(status_code=502, detail="Profil Google tidak memuat identitas yang cukup.")
    login_state.google_sub = google_sub
    _stage_calendar_tokens(login_state, tokens, google_email)
    db.commit()
    return login_state, {"sub": google_sub, "email": google_email, "name": userinfo.get("name")}


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if not domain:
        return f"{local[:4]}…"
    shown = local[:4] if len(local) > 4 else local
    return f"{shown}…@{domain}"


def find_user_by_code(db: Session, code: str) -> User | None:
    normalized = code.strip().upper()
    if len(normalized) != 3:
        return None
    return db.scalar(
        select(User).where(
            User.lecturer_code == normalized,
            User.role == "lecturer",
            User.active.is_(True),
        )
    )


def send_otp_email(to: str, code: str) -> None:
    if not settings.otp_smtp_host:
        print(f"[OTP] verifikasi di kirim ke {to}: {code}", flush=True)
        return
    import smtplib
    from email.message import EmailMessage

    message = EmailMessage()
    message["From"] = settings.otp_smtp_from
    message["To"] = to
    message["Subject"] = "Kode verifikasi SiTa"
    message.set_content(f"Kode verifikasi penghubungan akun SiTa: {code}\n\nBerlaku 5 menit.")
    with smtplib.SMTP(settings.otp_smtp_host, settings.otp_smtp_port, timeout=20) as server:
        server.starttls()
        if settings.otp_smtp_user:
            server.login(settings.otp_smtp_user, settings.otp_smtp_password)
        server.send_message(message)


def create_link_otp(db: Session, google_sub: str, google_email: str, dosen_code: str) -> LinkOtp:
    user = find_user_by_code(db, dosen_code)
    if not user:
        raise HTTPException(status_code=404, detail="Kode dosen tidak dikenal.")
    if not user.email:
        raise HTTPException(status_code=409, detail="Akun dosen tidak memiliki email untuk verifikasi.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    existing = db.scalar(
        select(LinkOtp).where(
            LinkOtp.google_sub == google_sub,
            LinkOtp.used_at.is_(None),
        )
    )
    if existing:
        existing.google_email = google_email
        existing.dosen_email = user.email
        existing.dosen_code = user.lecturer_code or ""
        existing.otp_hash = token_hash(code)
        existing.attempts = 0
        existing.expires_at = datetime.utcnow() + timedelta(minutes=5)
        existing.created_at = datetime.utcnow()
        row = existing
    else:
        row = LinkOtp(
            google_sub=google_sub,
            google_email=google_email,
            dosen_email=user.email,
            dosen_code=user.lecturer_code or "",
            otp_hash=token_hash(code),
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    send_otp_email(row.dosen_email, code)
    return row


def verify_link_otp(db: Session, google_sub: str, otp: str) -> LinkOtp:
    if not otp.strip().isdigit() or len(otp.strip()) != 6:
        raise HTTPException(status_code=422, detail="Kode verifikasi harus 6 digit angka.")
    row = db.scalar(
        select(LinkOtp)
        .where(
            LinkOtp.google_sub == google_sub,
            LinkOtp.used_at.is_(None),
        )
        .order_by(LinkOtp.created_at.desc())
    )
    if not row or row.expires_at <= datetime.utcnow():
        raise HTTPException(status_code=422, detail="Kode verifikasi kedaluwarsa. Minta kode baru.")
    if row.attempts >= 5:
        raise HTTPException(status_code=422, detail="Terlalu banyak percobaan. Minta kode baru.")
    submitted = otp.strip()
    if not secrets.compare_digest(token_hash(submitted), row.otp_hash):
        row.attempts += 1
        db.commit()
        remaining = 5 - row.attempts
        raise HTTPException(status_code=422, detail=f"Kode verifikasi salah. Sisa {remaining} percobaan.")
    row.used_at = datetime.utcnow()
    db.commit()
    return row
