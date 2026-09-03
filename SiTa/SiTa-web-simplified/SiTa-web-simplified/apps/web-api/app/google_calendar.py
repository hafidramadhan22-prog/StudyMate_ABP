import base64
import hashlib
import json
import secrets
from datetime import datetime, time, timedelta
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


GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_CALENDAR_API = "https://www.googleapis.com/calendar/v3"
GOOGLE_SCOPES = (
    "openid",
    "email",
    "https://www.googleapis.com/auth/calendar.freebusy",
    "https://www.googleapis.com/auth/calendar.events",
)


class GoogleCalendarError(RuntimeError):
    pass


def require_google_configuration() -> Fernet:
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(status_code=503, detail="OAuth Google Calendar belum dikonfigurasi di backend.")
    if not settings.fernet_key:
        raise HTTPException(status_code=503, detail="SITA_FERNET_KEY belum dikonfigurasi untuk mengenkripsi token kalender.")
    try:
        return Fernet(settings.fernet_key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="SITA_FERNET_KEY tidak valid.") from exc


def encrypt_secret(value: str) -> str:
    return require_google_configuration().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str) -> str:
    try:
        return require_google_configuration().decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise GoogleCalendarError("Token Google Calendar tidak dapat didekripsi.") from exc


def write_google_credential(
    db: Session,
    user_id: str,
    *,
    access_token: str,
    refresh_token: str | None,
    token_expires_at: datetime,
    scopes: str,
    external_email: str | None,
) -> CalendarCredential:
    existing = db.scalar(
        select(CalendarCredential).where(
            CalendarCredential.user_id == user_id,
            CalendarCredential.provider == "google",
        )
    )
    encrypted_access = encrypt_secret(access_token)
    encrypted_refresh = encrypt_secret(refresh_token) if refresh_token else None
    if existing:
        credential = existing
        credential.access_token_encrypted = encrypted_access
        credential.refresh_token_encrypted = encrypted_refresh
        credential.token_expires_at = token_expires_at
        credential.scopes = scopes
        credential.external_email = external_email
        credential.revoked_at = None
        credential.updated_at = datetime.utcnow()
    else:
        credential = CalendarCredential(
            user_id=user_id,
            provider="google",
            access_token_encrypted=encrypted_access,
            refresh_token_encrypted=encrypted_refresh,
            token_expires_at=token_expires_at,
            scopes=scopes,
            external_email=external_email,
        )
        db.add(credential)

    for stale in db.scalars(
        select(CalendarCredential).where(
            CalendarCredential.user_id == user_id,
            CalendarCredential.provider != "google",
        )
    ).all():
        db.delete(stale)

    connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user_id))
    if not connection:
        connection = CalendarConnection(user_id=user_id)
        db.add(connection)
    now = datetime.utcnow()
    connection.provider = "google"
    connection.status = "connected"
    connection.connected_at = now
    connection.last_synced_at = now

    for meeting in db.scalars(
        select(Meeting).where(
            Meeting.cancelled_at.is_(None),
            Meeting.meeting_date >= datetime.utcnow().date(),
            or_(
                Meeting.creator_id == user_id,
                Meeting.participants.any(MeetingParticipant.user_id == user_id),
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
    return credential


def create_google_authorization(db: Session, user: User) -> str:
    require_google_configuration()
    state = new_token(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    db.add(
        OAuthAuthorizationState(
            state_hash=token_hash(state),
            user_id=user.id,
            provider="google",
            code_verifier=verifier,
            expires_at=datetime.utcnow() + timedelta(minutes=10),
        )
    )
    db.commit()
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": " ".join(GOOGLE_SCOPES),
            "access_type": "offline",
            "include_granted_scopes": "true",
            "prompt": "consent select_account",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    return f"{GOOGLE_AUTH_URL}?{query}"


def consume_oauth_state(db: Session, user: User, state: str) -> OAuthAuthorizationState:
    row = db.get(OAuthAuthorizationState, token_hash(state))
    if (
        not row
        or row.provider != "google"
        or row.user_id != user.id
        or row.used_at is not None
        or row.expires_at <= datetime.utcnow()
    ):
        raise HTTPException(status_code=400, detail="State OAuth tidak valid atau kedaluwarsa.")
    return row


async def exchange_google_code(db: Session, user: User, state: str, code: str) -> CalendarCredential:
    require_google_configuration()
    oauth_state = consume_oauth_state(db, user, state)
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "code": code,
                "code_verifier": oauth_state.code_verifier,
                "grant_type": "authorization_code",
                "redirect_uri": settings.google_redirect_uri,
            },
        )
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail="Google menolak pertukaran authorization code.")
        tokens = response.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise HTTPException(status_code=502, detail="Google tidak mengembalikan access token.")

        external_email = None
        profile = await client.get(GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
        if profile.is_success:
            external_email = profile.json().get("email")

    credential = write_google_credential(
        db,
        user.id,
        access_token=access_token,
        refresh_token=tokens.get("refresh_token"),
        token_expires_at=datetime.utcnow() + timedelta(seconds=max(60, int(tokens.get("expires_in", 3600)))),
        scopes=tokens.get("scope", " ".join(GOOGLE_SCOPES)),
        external_email=external_email,
    )
    oauth_state.used_at = datetime.utcnow()
    audit(db, user.id, "calendar.google.connected", "user", user.id, externalEmail=external_email)
    db.commit()
    db.refresh(credential)
    return credential


async def valid_access_token(db: Session, credential: CalendarCredential) -> str:
    if credential.revoked_at:
        raise GoogleCalendarError("Koneksi Google Calendar sudah dicabut.")
    if credential.token_expires_at > datetime.utcnow() + timedelta(seconds=60):
        return decrypt_secret(credential.access_token_encrypted)
    if not credential.refresh_token_encrypted:
        raise GoogleCalendarError("Refresh token Google tidak tersedia; tautkan ulang kalender.")
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": decrypt_secret(credential.refresh_token_encrypted),
                "grant_type": "refresh_token",
            },
        )
    if response.status_code >= 400:
        connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == credential.user_id))
        if connection:
            connection.status = "expired"
        db.commit()
        raise GoogleCalendarError("Google Calendar meminta penautan ulang.")
    tokens = response.json()
    access_token = tokens["access_token"]
    credential.access_token_encrypted = encrypt_secret(access_token)
    credential.token_expires_at = datetime.utcnow() + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    credential.updated_at = datetime.utcnow()
    db.commit()
    return access_token


def google_credential(db: Session, user_id: str) -> CalendarCredential | None:
    return db.scalar(
        select(CalendarCredential).where(
            CalendarCredential.user_id == user_id,
            CalendarCredential.provider == "google",
            CalendarCredential.revoked_at.is_(None),
        )
    )


async def google_free_busy(db: Session, user_id: str, time_min: datetime, time_max: datetime) -> list[dict]:
    if time_max <= time_min or time_max - time_min > timedelta(days=31):
        raise HTTPException(status_code=422, detail="Rentang free/busy harus lebih dari nol dan maksimal 31 hari.")
    credential = google_credential(db, user_id)
    if not credential:
        raise HTTPException(status_code=409, detail="Google Calendar dosen belum terhubung.")
    token = await valid_access_token(db, credential)
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{GOOGLE_CALENDAR_API}/freeBusy",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "timeMin": time_min.isoformat(),
                "timeMax": time_max.isoformat(),
                "timeZone": "Asia/Jakarta",
                "items": [{"id": "primary"}],
            },
        )
    if response.status_code >= 400:
        raise GoogleCalendarError("Free/busy Google Calendar belum dapat dibaca.")
    return response.json().get("calendars", {}).get("primary", {}).get("busy", [])


def _google_event_time(value: dict, zone: ZoneInfo) -> tuple[str, bool]:
    if value.get("dateTime"):
        parsed = datetime.fromisoformat(value["dateTime"].replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=zone)
        return parsed.astimezone(zone).isoformat(), False
    if value.get("date"):
        parsed = datetime.combine(
            datetime.fromisoformat(value["date"]).date(),
            time.min,
            tzinfo=zone,
        )
        return parsed.isoformat(), True
    raise GoogleCalendarError("Waktu agenda Google Calendar tidak lengkap.")


def google_event_json(item: dict) -> dict | None:
    if item.get("status") == "cancelled" or item.get("transparency") == "transparent":
        return None
    start_value = item.get("start") or {}
    end_value = item.get("end") or {}
    if not start_value or not end_value:
        return None
    zone = ZoneInfo("Asia/Jakarta")
    start, start_all_day = _google_event_time(start_value, zone)
    end, end_all_day = _google_event_time(end_value, zone)
    return {
        "id": item.get("id") or "",
        "title": (item.get("summary") or "(Tanpa judul)")[:200],
        "description": (item.get("description") or "")[:4000],
        "location": (item.get("location") or "")[:500],
        "start": start,
        "end": end,
        "allDay": start_all_day and end_all_day,
        "htmlLink": item.get("htmlLink"),
    }


async def google_calendar_events(
    db: Session,
    user_id: str,
    time_min: datetime,
    time_max: datetime,
) -> list[dict]:
    if time_max <= time_min or time_max - time_min > timedelta(days=31):
        raise HTTPException(status_code=422, detail="Rentang agenda kalender harus lebih dari nol dan maksimal 31 hari.")
    credential = google_credential(db, user_id)
    if not credential:
        raise HTTPException(status_code=409, detail="Google Calendar dosen belum terhubung.")
    token = await valid_access_token(db, credential)
    events: list[dict] = []
    page_token: str | None = None

    async with httpx.AsyncClient(timeout=20) as client:
        while True:
            params = {
                "timeMin": time_min.isoformat(),
                "timeMax": time_max.isoformat(),
                "timeZone": "Asia/Jakarta",
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 2500,
                "fields": "nextPageToken,items(id,summary,description,location,start,end,status,transparency,htmlLink)",
            }
            if page_token:
                params["pageToken"] = page_token
            response = await client.get(
                f"{GOOGLE_CALENDAR_API}/calendars/primary/events",
                headers={"Authorization": f"Bearer {token}"},
                params=params,
            )
            if response.status_code >= 400:
                raise GoogleCalendarError("Detail agenda Google Calendar belum dapat dibaca.")
            payload = response.json()
            events.extend(
                normalized
                for item in payload.get("items", [])
                if (normalized := google_event_json(item)) is not None
            )
            page_token = payload.get("nextPageToken")
            if not page_token:
                break
    return events


async def create_google_event(db: Session, meeting: Meeting, user_id: str) -> CalendarEventSync | None:
    credential = google_credential(db, user_id)
    if not credential:
        return None
    sync = db.scalar(
        select(CalendarEventSync).where(
            CalendarEventSync.meeting_id == meeting.id,
            CalendarEventSync.user_id == user_id,
            CalendarEventSync.provider == "google",
        )
    )
    if sync and sync.status == "synced" and sync.provider_event_id:
        return sync
    if not sync:
        sync = CalendarEventSync(meeting_id=meeting.id, user_id=user_id, provider="google")
        db.add(sync)
        db.flush()

    zone = ZoneInfo(meeting.timezone)
    start = datetime.combine(meeting.meeting_date, meeting.start_time, tzinfo=zone)
    end = datetime.combine(meeting.meeting_date, meeting.end_time, tzinfo=zone)
    token = await valid_access_token(db, credential)
    body = {
        "summary": meeting.title,
        "description": f"{meeting.agenda}\n\nDijadwalkan melalui SiTa.",
        "location": meeting.location,
        "start": {"dateTime": start.isoformat(), "timeZone": meeting.timezone},
        "end": {"dateTime": end.isoformat(), "timeZone": meeting.timezone},
        "extendedProperties": {"private": {"sitaMeetingId": meeting.id}},
    }
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{GOOGLE_CALENDAR_API}/calendars/primary/events",
                params={"sendUpdates": "none"},
                headers={"Authorization": f"Bearer {token}"},
                json=body,
            )
        if response.status_code >= 400:
            raise GoogleCalendarError("Google menolak pembuatan event.")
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


async def sync_fixed_meeting(db: Session, meeting_id: str) -> None:
    meeting = get_meeting(db, meeting_id)
    if meeting.cancelled_at or meeting.status != "fixed":
        return
    user_ids = {meeting.creator_id, *(item.user_id for item in meeting.participants)}
    failures = []
    for user_id in user_ids:
        connection = db.scalar(
            select(CalendarConnection).where(
                CalendarConnection.user_id == user_id,
                CalendarConnection.status == "connected",
            )
        )
        if not connection or not connection.provider:
            continue
        try:
            if connection.provider == "google":
                await create_google_event(db, meeting, user_id)
            elif connection.provider == "microsoft":
                from .microsoft_calendar import create_microsoft_event

                await create_microsoft_event(db, meeting, user_id)
        except Exception as exc:
            failures.append(str(exc))
    if failures:
        raise GoogleCalendarError("; ".join(failures))


async def process_calendar_outbox_once(db: Session) -> int:
    events = list(
        db.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.kind.in_(("calendar.meeting.confirmed", "calendar.meeting.fixed")),
                OutboxEvent.processed_at.is_(None),
                OutboxEvent.attempts < 5,
            )
            .order_by(OutboxEvent.created_at)
            .limit(20)
        ).all()
    )
    processed = 0
    for event in events:
        try:
            await sync_fixed_meeting(db, event.aggregate_id)
            event.processed_at = datetime.utcnow()
            processed += 1
        except Exception:
            event.attempts += 1
        db.commit()
    return processed


async def revoke_google_calendar(db: Session, user: User) -> None:
    credential = google_credential(db, user.id)
    if credential:
        token = (
            decrypt_secret(credential.refresh_token_encrypted)
            if credential.refresh_token_encrypted
            else decrypt_secret(credential.access_token_encrypted)
        )
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                await client.post(GOOGLE_REVOKE_URL, data={"token": token})
        except httpx.HTTPError:
            pass
        db.delete(credential)
    connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user.id))
    if connection:
        connection.provider = None
        connection.status = "not_connected"
        connection.connected_at = None
        connection.last_synced_at = None
    audit(db, user.id, "calendar.google.revoked", "user", user.id)
    db.commit()
