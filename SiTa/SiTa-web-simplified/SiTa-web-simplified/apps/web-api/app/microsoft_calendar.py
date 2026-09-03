import base64
import hashlib
import json
import re
import secrets
from datetime import datetime, timedelta
from html import escape
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .config import settings
from .models import (
    CalendarConnection,
    CalendarCredential,
    CalendarEventSync,
    Meeting,
    MeetingParticipant,
    OAuthAuthorizationState,
    OutboxEvent,
    User,
)
from .security import new_token, token_hash
from .services import audit, get_meeting


MICROSOFT_GRAPH_API = "https://graph.microsoft.com/v1.0"
MICROSOFT_SCOPES = (
    "openid",
    "profile",
    "email",
    "offline_access",
    "User.Read",
    "Calendars.ReadWrite",
)
MICROSOFT_WINDOWS_TIMEZONE = "SE Asia Standard Time"


class MicrosoftCalendarError(RuntimeError):
    pass


def _tenant() -> str:
    tenant = settings.microsoft_tenant_id.strip()
    if not tenant or not re.fullmatch(r"[A-Za-z0-9.-]+", tenant):
        raise HTTPException(status_code=503, detail="SITA_MICROSOFT_TENANT_ID tidak valid.")
    return tenant


def _authorization_url() -> str:
    return f"https://login.microsoftonline.com/{_tenant()}/oauth2/v2.0/authorize"


def _token_url() -> str:
    return f"https://login.microsoftonline.com/{_tenant()}/oauth2/v2.0/token"


def require_microsoft_configuration() -> Fernet:
    _tenant()
    if not settings.microsoft_client_id or not settings.microsoft_client_secret:
        raise HTTPException(status_code=503, detail="OAuth Microsoft Calendar belum dikonfigurasi di backend.")
    if not settings.fernet_key:
        raise HTTPException(status_code=503, detail="SITA_FERNET_KEY belum dikonfigurasi untuk mengenkripsi token kalender.")
    try:
        return Fernet(settings.fernet_key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="SITA_FERNET_KEY tidak valid.") from exc


def encrypt_microsoft_secret(value: str) -> str:
    return require_microsoft_configuration().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_microsoft_secret(value: str) -> str:
    try:
        return require_microsoft_configuration().decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise MicrosoftCalendarError("Token Microsoft Calendar tidak dapat didekripsi.") from exc


def create_microsoft_authorization(db: Session, user: User) -> str:
    require_microsoft_configuration()
    state = new_token(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    db.add(
        OAuthAuthorizationState(
            state_hash=token_hash(state),
            user_id=user.id,
            provider="microsoft",
            code_verifier=verifier,
            expires_at=datetime.utcnow() + timedelta(minutes=10),
        )
    )
    db.commit()
    query = urlencode(
        {
            "client_id": settings.microsoft_client_id,
            "redirect_uri": settings.microsoft_redirect_uri,
            "response_type": "code",
            "response_mode": "query",
            "scope": " ".join(MICROSOFT_SCOPES),
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
            "login_hint": user.email,
        }
    )
    return f"{_authorization_url()}?{query}"


def consume_microsoft_oauth_state(db: Session, user: User, state: str) -> OAuthAuthorizationState:
    row = db.get(OAuthAuthorizationState, token_hash(state))
    if (
        not row
        or row.provider != "microsoft"
        or row.user_id != user.id
        or row.used_at is not None
        or row.expires_at <= datetime.utcnow()
    ):
        raise HTTPException(status_code=400, detail="State OAuth Microsoft tidak valid atau kedaluwarsa.")
    return row


async def exchange_microsoft_code(db: Session, user: User, state: str, code: str) -> CalendarCredential:
    require_microsoft_configuration()
    oauth_state = consume_microsoft_oauth_state(db, user, state)
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            _token_url(),
            data={
                "client_id": settings.microsoft_client_id,
                "client_secret": settings.microsoft_client_secret,
                "code": code,
                "code_verifier": oauth_state.code_verifier,
                "grant_type": "authorization_code",
                "redirect_uri": settings.microsoft_redirect_uri,
                "scope": " ".join(MICROSOFT_SCOPES),
            },
        )
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail="Microsoft menolak pertukaran authorization code.")
        tokens = response.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise HTTPException(status_code=502, detail="Microsoft tidak mengembalikan access token.")
        profile = await client.get(
            f"{MICROSOFT_GRAPH_API}/me",
            params={"$select": "mail,userPrincipalName"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        external_email = None
        if profile.is_success:
            profile_data = profile.json()
            external_email = profile_data.get("mail") or profile_data.get("userPrincipalName")

    existing = db.scalar(
        select(CalendarCredential).where(
            CalendarCredential.user_id == user.id,
            CalendarCredential.provider == "microsoft",
        )
    )
    encrypted_refresh = (
        encrypt_microsoft_secret(tokens["refresh_token"])
        if tokens.get("refresh_token")
        else (existing.refresh_token_encrypted if existing else None)
    )
    expires_at = datetime.utcnow() + timedelta(seconds=max(60, int(tokens.get("expires_in", 3600))))
    if existing:
        credential = existing
        credential.access_token_encrypted = encrypt_microsoft_secret(access_token)
        credential.refresh_token_encrypted = encrypted_refresh
        credential.token_expires_at = expires_at
        credential.scopes = tokens.get("scope", " ".join(MICROSOFT_SCOPES))
        credential.external_email = external_email
        credential.revoked_at = None
        credential.updated_at = datetime.utcnow()
    else:
        credential = CalendarCredential(
            user_id=user.id,
            provider="microsoft",
            access_token_encrypted=encrypt_microsoft_secret(access_token),
            refresh_token_encrypted=encrypted_refresh,
            token_expires_at=expires_at,
            scopes=tokens.get("scope", " ".join(MICROSOFT_SCOPES)),
            external_email=external_email,
        )
        db.add(credential)

    for stale in db.scalars(
        select(CalendarCredential).where(
            CalendarCredential.user_id == user.id,
            CalendarCredential.provider != "microsoft",
        )
    ).all():
        db.delete(stale)

    connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user.id))
    if not connection:
        connection = CalendarConnection(user_id=user.id)
        db.add(connection)
    now = datetime.utcnow()
    connection.provider = "microsoft"
    connection.status = "connected"
    connection.connected_at = now
    connection.last_synced_at = now
    oauth_state.used_at = now
    audit(db, user.id, "calendar.microsoft.connected", "user", user.id, externalEmail=external_email)
    for meeting in db.scalars(
        select(Meeting).where(
            Meeting.cancelled_at.is_(None),
            Meeting.meeting_date >= datetime.utcnow().date(),
            or_(
                Meeting.creator_id == user.id,
                Meeting.participants.any(MeetingParticipant.user_id == user.id),
            ),
        )
    ).all():
        hydrated = get_meeting(db, meeting.id)
        if hydrated.status == "fixed":
            db.add(
                OutboxEvent(
                    kind="calendar.meeting.fixed",
                    aggregate_id=hydrated.id,
                    payload_json=json.dumps({"meetingId": hydrated.id, "reason": "calendar_connected"}),
                )
            )
    db.commit()
    db.refresh(credential)
    return credential


def microsoft_credential(db: Session, user_id: str) -> CalendarCredential | None:
    return db.scalar(
        select(CalendarCredential).where(
            CalendarCredential.user_id == user_id,
            CalendarCredential.provider == "microsoft",
            CalendarCredential.revoked_at.is_(None),
        )
    )


async def valid_microsoft_access_token(db: Session, credential: CalendarCredential) -> str:
    if credential.revoked_at:
        raise MicrosoftCalendarError("Koneksi Microsoft Calendar sudah dicabut.")
    if credential.token_expires_at > datetime.utcnow() + timedelta(seconds=60):
        return decrypt_microsoft_secret(credential.access_token_encrypted)
    if not credential.refresh_token_encrypted:
        raise MicrosoftCalendarError("Refresh token Microsoft tidak tersedia; tautkan ulang kalender.")
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            _token_url(),
            data={
                "client_id": settings.microsoft_client_id,
                "client_secret": settings.microsoft_client_secret,
                "refresh_token": decrypt_microsoft_secret(credential.refresh_token_encrypted),
                "grant_type": "refresh_token",
                "scope": " ".join(MICROSOFT_SCOPES),
            },
        )
    if response.status_code >= 400:
        connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == credential.user_id))
        if connection:
            connection.status = "expired"
        db.commit()
        raise MicrosoftCalendarError("Microsoft Calendar meminta penautan ulang.")
    tokens = response.json()
    access_token = tokens.get("access_token")
    if not access_token:
        raise MicrosoftCalendarError("Microsoft tidak mengembalikan access token baru.")
    credential.access_token_encrypted = encrypt_microsoft_secret(access_token)
    if tokens.get("refresh_token"):
        credential.refresh_token_encrypted = encrypt_microsoft_secret(tokens["refresh_token"])
    credential.token_expires_at = datetime.utcnow() + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    credential.scopes = tokens.get("scope", credential.scopes)
    credential.updated_at = datetime.utcnow()
    db.commit()
    return access_token


def _graph_datetime(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo("Asia/Jakarta"))
    return parsed.isoformat()


async def microsoft_free_busy(db: Session, user_id: str, time_min: datetime, time_max: datetime) -> list[dict]:
    if time_max <= time_min or time_max - time_min > timedelta(days=31):
        raise HTTPException(status_code=422, detail="Rentang free/busy harus lebih dari nol dan maksimal 31 hari.")
    credential = microsoft_credential(db, user_id)
    if not credential:
        raise HTTPException(status_code=409, detail="Microsoft Calendar dosen belum terhubung.")
    token = await valid_microsoft_access_token(db, credential)
    zone = ZoneInfo("Asia/Jakarta")
    start = time_min.astimezone(zone)
    end = time_max.astimezone(zone)
    schedule_email = credential.external_email or db.get(User, user_id).email
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{MICROSOFT_GRAPH_API}/me/calendar/getSchedule",
            headers={
                "Authorization": f"Bearer {token}",
                "Prefer": f'outlook.timezone="{MICROSOFT_WINDOWS_TIMEZONE}"',
            },
            json={
                "schedules": [schedule_email],
                "startTime": {"dateTime": start.replace(tzinfo=None).isoformat(), "timeZone": MICROSOFT_WINDOWS_TIMEZONE},
                "endTime": {"dateTime": end.replace(tzinfo=None).isoformat(), "timeZone": MICROSOFT_WINDOWS_TIMEZONE},
                "availabilityViewInterval": 30,
            },
        )
    if response.status_code >= 400:
        raise MicrosoftCalendarError("Free/busy Microsoft Calendar belum dapat dibaca.")
    values = response.json().get("value", [])
    if not values:
        return []
    return [
        {"start": _graph_datetime(item["start"]["dateTime"]), "end": _graph_datetime(item["end"]["dateTime"])}
        for item in values[0].get("scheduleItems", [])
        if item.get("status") != "free" and item.get("start") and item.get("end")
    ]


async def create_microsoft_event(db: Session, meeting: Meeting, user_id: str) -> CalendarEventSync | None:
    credential = microsoft_credential(db, user_id)
    if not credential:
        return None
    sync = db.scalar(
        select(CalendarEventSync).where(
            CalendarEventSync.meeting_id == meeting.id,
            CalendarEventSync.user_id == user_id,
            CalendarEventSync.provider == "microsoft",
        )
    )
    if sync and sync.status == "synced" and sync.provider_event_id:
        return sync
    if not sync:
        sync = CalendarEventSync(meeting_id=meeting.id, user_id=user_id, provider="microsoft")
        db.add(sync)
        db.flush()

    zone = ZoneInfo(meeting.timezone)
    start = datetime.combine(meeting.meeting_date, meeting.start_time, tzinfo=zone)
    end = datetime.combine(meeting.meeting_date, meeting.end_time, tzinfo=zone)
    token = await valid_microsoft_access_token(db, credential)
    body = {
        "subject": meeting.title,
        "body": {
            "contentType": "HTML",
            "content": f"<p>{escape(meeting.agenda)}</p><p>Dijadwalkan melalui SiTa.</p>",
        },
        "location": {"displayName": meeting.location},
        "start": {"dateTime": start.replace(tzinfo=None).isoformat(), "timeZone": MICROSOFT_WINDOWS_TIMEZONE},
        "end": {"dateTime": end.replace(tzinfo=None).isoformat(), "timeZone": MICROSOFT_WINDOWS_TIMEZONE},
        "allowNewTimeProposals": False,
        "transactionId": f"sita-{meeting.id}-{user_id}",
    }
    if user_id == meeting.creator_id:
        body["isOnlineMeeting"] = True
        body["onlineMeetingProvider"] = "teamsForBusiness"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{MICROSOFT_GRAPH_API}/me/events",
                headers={"Authorization": f"Bearer {token}"},
                json=body,
            )
        if response.status_code >= 400:
            raise MicrosoftCalendarError("Microsoft Graph menolak pembuatan event.")
        payload = response.json()
        sync.provider_event_id = payload.get("id")
        sync.status = "synced"
        sync.last_error = None
        sync.synced_at = datetime.utcnow()
        connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user_id))
        if connection:
            connection.last_synced_at = datetime.utcnow()
            connection.status = "connected"
        db.commit()
        return sync
    except Exception as exc:
        sync.status = "error"
        sync.last_error = str(exc)[:500]
        sync.updated_at = datetime.utcnow()
        db.commit()
        raise


async def revoke_microsoft_calendar(db: Session, user: User) -> None:
    credential = microsoft_credential(db, user.id)
    if credential:
        db.delete(credential)
    connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user.id))
    if connection:
        connection.provider = None
        connection.status = "not_connected"
        connection.connected_at = None
        connection.last_synced_at = None
    audit(db, user.id, "calendar.microsoft.disconnected", "user", user.id)
    db.commit()
