import asyncio
import secrets
from contextlib import asynccontextmanager, suppress
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, _tambal_kolom, _tambal_status, engine, get_db
from .models import CalendarConnection, CalendarCredential, SessionToken, TelegramAccount, User
from .schemas import AdminAvailabilityReplace, AdminLogin, AdminMeetingWrite, AvailabilityToggle, DemoLogin, DosenCodeLink, LecturerDirectorySnapshot, MeetingCreate, MeetingFinalize, MeetingResponse, MeetingSlotsMark, OtpSend, OtpVerify, SitaLoginComplete, TelegramConfirm, UserCreate, UserUpdate
from .security import create_session, current_user, current_user_optional, require_admin, token_hash
from .seed import seed_database
from .serializers import calendar_json, managed_user_json, meeting_json, user_json
from .directory_sync import apply_snapshot, directory_rows, directory_status
from .admin_services import (
    archive_user,
    audit_log_rows,
    clear_availability,
    create_meeting_as_admin,
    create_user,
    replace_availability,
    restore_user,
    revoke_integration,
    update_meeting_as_admin,
    update_user,
)
from .sita_login import challenge_status, consume_challenge, create_challenge, verify_login
from .google_auth import (
    attach_login_calendar,
    attach_pending_calendar,
    create_link_otp,
    create_login_authorization,
    exchange_login_code,
    find_user_by_code,
    identity_for_sub,
    identity_for_user,
    link_google_identity,
    mask_email,
    user_by_email,
    verify_link_otp,
    web_redirect,
)
from .services import (
    availability_rows,
    cancel_meeting,
    can_mark_slots,
    can_read_meeting,
    create_meeting,
    finalize_meeting,
    get_meeting,
    get_meeting_slots,
    import_calendar_slots,
    lecturer_query,
    list_meetings,
    put_meeting_slots,
    respond_meeting,
    telegram_account_for_user,
    toggle_availability,
)
from .telegram import TelegramClient, confirm_link, handle_update, link_preview, process_outbox_once
from .google_calendar import (
    GoogleCalendarError,
    consume_oauth_state,
    create_google_authorization,
    exchange_google_code,
    google_calendar_events,
    google_free_busy,
    process_calendar_outbox_once,
    revoke_google_calendar,
)
from .microsoft_calendar import (
    MicrosoftCalendarError,
    consume_microsoft_oauth_state,
    create_microsoft_authorization,
    exchange_microsoft_code,
    microsoft_free_busy,
    revoke_microsoft_calendar,
)


async def outbox_worker() -> None:
    while True:
        await asyncio.sleep(3)
        with SessionLocal() as db:
            await process_calendar_outbox_once(db)
        if settings.telegram_bot_token:
            with SessionLocal() as db:
                await process_outbox_once(db, TelegramClient())


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    _tambal_kolom()
    _tambal_status()
    with SessionLocal() as db:
        seed_database(db)
    task = asyncio.create_task(outbox_worker())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id(request: Request, call_next):
    value = request.headers.get("x-request-id") or str(uuid4())
    response = await call_next(request)
    response.headers["x-request-id"] = value
    return response


@app.exception_handler(HTTPException)
async def http_error(_: Request, exception: HTTPException):
    return JSONResponse(
        status_code=exception.status_code,
        content={"error": {"code": f"HTTP_{exception.status_code}", "message": str(exception.detail), "detail": {}}},
    )


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exception: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=jsonable_encoder({"error": {"code": "VALIDATION_ERROR", "message": "Data yang dikirim belum valid.", "detail": {"errors": exception.errors()}}}),
    )


@app.exception_handler(GoogleCalendarError)
async def google_calendar_error(_: Request, exception: GoogleCalendarError):
    return JSONResponse(
        status_code=502,
        content={"error": {"code": "GOOGLE_CALENDAR_ERROR", "message": str(exception), "detail": {}}},
    )


@app.exception_handler(MicrosoftCalendarError)
async def microsoft_calendar_error(_: Request, exception: MicrosoftCalendarError):
    return JSONResponse(
        status_code=502,
        content={"error": {"code": "MICROSOFT_CALENDAR_ERROR", "message": str(exception), "detail": {}}},
    )


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.scalar(select(func.count()).select_from(User))
    return {"status": "ok", "service": "sita-api", "telegramConfigured": bool(settings.telegram_bot_token), "mcpEnabled": True}


@app.post("/auth/dev-login")
def demo_login(value: DemoLogin, response: Response, db: Session = Depends(get_db)):
    if not settings.allow_demo_login:
        raise HTTPException(status_code=404, detail="Login demo dinonaktifkan.")
    user = db.scalar(select(User).where(func.lower(User.email) == value.email.strip().lower(), User.active.is_(True)))
    if not user:
        raise HTTPException(status_code=401, detail="Email tidak terdaftar.")
    raw = create_session(db, user)
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return user_json(user)


@app.post("/auth/logout", status_code=204)
def logout(
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    # current_user already validates the cookie; revoke every active session for this user.
    for session in db.scalars(select(SessionToken).where(SessionToken.user_id == user.id, SessionToken.revoked_at.is_(None))).all():
        session.revoked_at = datetime.utcnow()
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")


@app.get("/auth/google")
def google_login_start(
    return_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return RedirectResponse(create_login_authorization(db, return_to))


@app.get("/auth/google/callback")
async def google_login_callback(
    state: str,
    code: str | None = None,
    error: str | None = None,
    return_to: str | None = None,
    db: Session = Depends(get_db),
):
    if error:
        return RedirectResponse(web_redirect("/login?error=access_denied"), status_code=303)
    if not code:
        return RedirectResponse(web_redirect("/login?error=missing_code"), status_code=303)
    login_state, userinfo = await exchange_login_code(db, state, code)
    google_sub, google_email = userinfo["sub"], userinfo["email"]
    identity = identity_for_sub(db, google_sub)
    if identity:
        user = db.get(User, identity.user_id)
        if not user or not user.active:
            return RedirectResponse(web_redirect("/login?error=inactive"), status_code=303)
        raw = create_session(db, user)
        attach_login_calendar(db, user, login_state)  # ikut menyambungkan kalender sekali persetujuan
        destination = login_state.return_to
    else:
        destination = f"/auth/bridge?googleEmail={quote(google_email)}&googleSub={quote(google_sub)}&returnTo={quote(login_state.return_to)}"
        return RedirectResponse(web_redirect(destination), status_code=303)
    login_state.used_at = datetime.utcnow()
    db.commit()
    response = RedirectResponse(web_redirect(destination), status_code=303)
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return response


@app.post("/auth/link/start")
def google_link_start(value: DosenCodeLink, db: Session = Depends(get_db)):
    google_sub = value.google_sub.strip()
    if identity_for_sub(db, google_sub):
        raise HTTPException(status_code=409, detail="Akun Google sudah terhubung ke akun SiTa.")
    user = find_user_by_code(db, value.dosen_code)
    if not user:
        raise HTTPException(status_code=404, detail="Kode dosen tidak dikenal.")
    return {"name": user.name, "maskedEmail": mask_email(user.email)}


@app.post("/auth/link/send-otp")
def google_link_send_otp(value: OtpSend, db: Session = Depends(get_db)):
    google_sub = value.google_sub.strip()
    if identity_for_sub(db, google_sub):
        raise HTTPException(status_code=409, detail="Akun Google sudah terhubung ke akun SiTa.")
    row = create_link_otp(db, google_sub, value.google_email.strip(), value.dosen_code)
    return {"maskedEmail": mask_email(row.dosen_email), "expiresIn": 300}


@app.post("/auth/link/verify")
def google_link_verify(value: OtpVerify, response: Response, db: Session = Depends(get_db)):
    row = verify_link_otp(db, value.google_sub.strip(), value.otp)
    user = user_by_email(db, row.dosen_email)
    if not user:
        raise HTTPException(status_code=404, detail="Akun dosen tidak ditemukan.")
    if identity_for_sub(db, row.google_sub):
        raise HTTPException(status_code=409, detail="Akun Google sudah terhubung ke akun SiTa.")
    link_google_identity(db, user, row.google_sub, row.google_email)
    attach_pending_calendar(db, user, row.google_sub)  # token kalender dari consent login
    raw = create_session(db, user)
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return user_json(user)


@app.post("/auth/login")
def admin_login(value: AdminLogin, response: Response, db: Session = Depends(get_db)):
    if not settings.admin_password:
        raise HTTPException(status_code=503, detail="Login admin belum dikonfigurasi di backend.")
    user = db.scalar(
        select(User).where(
            func.lower(User.email) == value.email.strip().lower(),
            User.active.is_(True),
        )
    )
    if not user or user.role != "admin":
        raise HTTPException(status_code=401, detail="Akun admin tidak ditemukan.")
    if not secrets.compare_digest(value.password, settings.admin_password):
        raise HTTPException(status_code=401, detail="Kata sandi salah.")
    raw = create_session(db, user)
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return user_json(user)


@app.get("/auth/google/link-status")
def google_link_status(
    google_sub: str = Query(default=""),
    db: Session = Depends(get_db),
):
    if not google_sub:
        return {"status": "none"}
    identity = identity_for_sub(db, google_sub)
    if identity:
        return {"status": "linked", "googleEmail": identity.google_email}
    return {"status": "none"}


@app.post("/auth/sita/challenges")
def sita_challenge_start(
    user: User | None = Depends(current_user_optional),
    db: Session = Depends(get_db),
):
    """Mulai masuk (atau menaut, kalau sudah login) lewat SiTa Bot Telegram.

    Kalau pemanggil sudah login sebagai dosen, challenge terbinding ke akunnya:
    verify nanti menautkan Telegram langsung ke akun itu tanpa membuat session baru.
    """
    if user and user.role != "lecturer":
        raise HTTPException(status_code=403, detail="Hanya akun dosen yang bisa memakai SiTa Bot Telegram.")
    return create_challenge(db, user)


@app.get("/auth/sita/challenges/status")
def sita_challenge_poll(
    browserToken: str = Query(default=""),
    db: Session = Depends(get_db),
):
    data = challenge_status(db, browserToken)
    if data is None:
        raise HTTPException(status_code=404, detail="Permintaan masuk tidak dikenal.")
    return data


@app.post("/auth/sita/challenges/complete")
def sita_challenge_finish(
    value: SitaLoginComplete,
    response: Response,
    db: Session = Depends(get_db),
):
    try:
        _, target = consume_challenge(db, value.browser_token)
    except LookupError as caught:
        raise HTTPException(status_code=404, detail=str(caught))
    except TimeoutError as caught:
        raise HTTPException(status_code=410, detail=str(caught))
    except PermissionError as caught:
        raise HTTPException(status_code=409, detail=str(caught))
    raw = create_session(db, target)
    response.set_cookie(
        settings.session_cookie_name,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_hours * 3600,
        path="/",
    )
    return user_json(target)


@app.post("/integrations/sita/telegram-login/verify")
async def sita_telegram_login_verify(request: Request, db: Session = Depends(get_db)):
    # Jalur bot -> web dari apps/api/app/login_web.py. Galat di sini SENGAJA tidak
    # lewat handler HTTPException global: pembacanya mencari kunci "detail" di
    # level atas untuk diteruskan apa adanya ke dosen yang sedang menunggu.
    provided = request.headers.get("X-SiTa-Token", "")
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    code, body = verify_login(db, payload if isinstance(payload, dict) else {}, provided)
    return JSONResponse(status_code=code, content=body)


@app.put("/integrations/sita/lecturer-directory")
def sita_lecturer_directory_sync(
    value: LecturerDirectorySnapshot,
    x_sita_token: str = Header(default=""),
    db: Session = Depends(get_db),
):
    if not settings.service_token:
        raise HTTPException(status_code=503, detail="Sinkronisasi direktori SiTa belum dikonfigurasi.")
    if not secrets.compare_digest(x_sita_token, settings.service_token):
        raise HTTPException(status_code=403, detail="Service token tidak valid.")
    return apply_snapshot(db, value)


@app.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    identity = identity_for_user(db, user.id)
    payload = user_json(user)
    if identity:
        payload["googleEmail"] = identity.google_email
    return payload


@app.get("/lecturers")
def lecturers(query: str = Query(default="", max_length=100), db: Session = Depends(get_db), _: User = Depends(current_user)):
    links = {item.user_id for item in db.scalars(select(TelegramAccount).where(TelegramAccount.revoked_at.is_(None))).all()}
    return [managed_user_json(user, user.id in links) for user in lecturer_query(db, query)]


@app.get("/directory/lecturers")
def lecturer_directory(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return directory_rows(db)


@app.get("/availability")
def availability(query: str = Query(default="", max_length=100), db: Session = Depends(get_db), _: User = Depends(current_user)):
    return availability_rows(db, query)


@app.put("/availability/me/slots")
def availability_toggle(value: AvailabilityToggle, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role != "lecturer":
        raise HTTPException(status_code=403, detail="Hanya dosen yang dapat mengubah availability.")
    return toggle_availability(db, user, value)


@app.get("/meetings")
def meetings(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return list_meetings(db, user)


@app.post("/meetings", status_code=201)
def meeting_create(value: MeetingCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return create_meeting(db, user, value)


@app.get("/meetings/{meeting_id}")
def meeting_detail(meeting_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    meeting = get_meeting(db, meeting_id)
    if not can_read_meeting(user, meeting):
        raise HTTPException(status_code=403, detail="Event tidak tersedia untuk akun Anda.")
    return meeting_json(meeting)


@app.post("/meetings/{meeting_id}/responses/me")
def meeting_respond(meeting_id: str, value: MeetingResponse, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return respond_meeting(db, user, meeting_id, value.response)


@app.get("/meetings/{meeting_id}/slots")
def meeting_slots(meeting_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    meeting = get_meeting(db, meeting_id)
    if not can_read_meeting(user, meeting):
        raise HTTPException(status_code=403, detail="Event tidak tersedia untuk akun Anda.")
    return get_meeting_slots(db, meeting, user)


@app.put("/meetings/{meeting_id}/slots/me")
def meeting_slots_put(meeting_id: str, value: MeetingSlotsMark, db: Session = Depends(get_db), user: User = Depends(current_user)):
    meeting = get_meeting(db, meeting_id)
    can_mark_slots(user, meeting)
    return put_meeting_slots(db, meeting, user, value.marks)


@app.post("/meetings/{meeting_id}/slots/import-calendar")
async def meeting_slots_import(meeting_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    meeting = get_meeting(db, meeting_id)
    can_mark_slots(user, meeting)
    return await import_calendar_slots(db, meeting, user)


@app.post("/meetings/{meeting_id}/finalize")
def meeting_finalize(meeting_id: str, value: MeetingFinalize, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return finalize_meeting(db, user, meeting_id, value.slots)


@app.post("/meetings/{meeting_id}/cancel")
def meeting_cancel(meeting_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return cancel_meeting(db, user, meeting_id)


@app.get("/integrations/telegram/link/inspect")
def telegram_link_inspect(token: str, db: Session = Depends(get_db)):
    return link_preview(db, token)


@app.post("/integrations/telegram/link/confirm")
def telegram_link_confirm(value: TelegramConfirm, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role != "lecturer":
        raise HTTPException(status_code=403, detail="Tautan Telegram hanya untuk akun dosen.")
    account = confirm_link(db, value.token, user.id)
    return {"status": "linked", "telegramUsername": account.username, "linkedAt": account.linked_at.isoformat()}


@app.get("/integrations/telegram/status")
def telegram_status(db: Session = Depends(get_db), user: User = Depends(current_user)):
    account = telegram_account_for_user(db, user.id)
    if not account:
        return {"status": "not_linked"}
    return {"status": "linked", "telegramUsername": account.username, "linkedAt": account.linked_at.isoformat()}


@app.post("/integrations/telegram/revoke")
def telegram_revoke(db: Session = Depends(get_db), user: User = Depends(current_user)):
    account = telegram_account_for_user(db, user.id)
    if account:
        account.revoked_at = datetime.utcnow()
        db.commit()
    return {"status": "revoked"}


@app.post("/telegram/webhook")
async def telegram_webhook(
    update: dict,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    if not settings.telegram_bot_token or not settings.telegram_webhook_secret:
        raise HTTPException(status_code=503, detail="Telegram belum dikonfigurasi.")
    if x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
        raise HTTPException(status_code=401, detail="Webhook secret tidak valid.")
    await handle_update(db, update, TelegramClient())
    return {"ok": True}


@app.get("/integrations/calendar/status")
def calendar_status(db: Session = Depends(get_db), _: User = Depends(current_user)):
    lecturers = lecturer_query(db)
    connections = {item.user_id: item for item in db.scalars(select(CalendarConnection)).all()}
    external = {
        item.user_id: item.external_email
        for item in db.scalars(select(CalendarCredential).where(CalendarCredential.revoked_at.is_(None))).all()
        if item.external_email
    }
    return [calendar_json(connections.get(user.id), user.id, external.get(user.id)) for user in lecturers]


@app.post("/integrations/calendar/{provider}/authorize")
def calendar_authorize(provider: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if provider not in {"google", "microsoft"}:
        raise HTTPException(status_code=404, detail="Provider kalender tidak dikenal.")
    configured = (
        bool(settings.google_client_id and settings.google_client_secret and settings.fernet_key)
        if provider == "google"
        else bool(settings.microsoft_client_id and settings.microsoft_client_secret and settings.fernet_key)
    )
    if not configured:
        raise HTTPException(status_code=503, detail=f"OAuth {provider.title()} Calendar belum dikonfigurasi di backend.")
    if provider == "google":
        return {"authorizationUrl": create_google_authorization(db, user)}
    return {"authorizationUrl": create_microsoft_authorization(db, user)}


@app.get("/integrations/calendar/google/callback")
async def google_calendar_callback(
    state: str,
    code: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if error:
        oauth_state = consume_oauth_state(db, user, state)
        oauth_state.used_at = datetime.utcnow()
        db.commit()
        return RedirectResponse(f"{settings.public_web_url.rstrip('/')}/lecturer/profile?calendar=denied", status_code=303)
    if not code:
        raise HTTPException(status_code=400, detail="Authorization code Google tidak tersedia.")
    await exchange_google_code(db, user, state, code)
    return RedirectResponse(f"{settings.public_web_url.rstrip('/')}/lecturer/profile?calendar=connected", status_code=303)


@app.get("/integrations/calendar/microsoft/callback")
async def microsoft_calendar_callback(
    state: str,
    code: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if error:
        oauth_state = consume_microsoft_oauth_state(db, user, state)
        oauth_state.used_at = datetime.utcnow()
        db.commit()
        return RedirectResponse(f"{settings.public_web_url.rstrip('/')}/lecturer/profile?calendar=microsoft-denied", status_code=303)
    if not code:
        raise HTTPException(status_code=400, detail="Authorization code Microsoft tidak tersedia.")
    await exchange_microsoft_code(db, user, state, code)
    return RedirectResponse(f"{settings.public_web_url.rstrip('/')}/lecturer/profile?calendar=microsoft-connected", status_code=303)


@app.get("/integrations/calendar/free-busy")
async def calendar_free_busy(
    time_from: datetime = Query(alias="from"),
    time_to: datetime = Query(alias="to"),
    lecturer_id: str | None = Query(default=None, alias="lecturerId"),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    target_id = lecturer_id or user.id
    target = db.get(User, target_id)
    if not target or target.role != "lecturer":
        raise HTTPException(status_code=404, detail="Dosen tidak ditemukan.")
    zone = ZoneInfo("Asia/Jakarta")
    if time_from.tzinfo is None:
        time_from = time_from.replace(tzinfo=zone)
    if time_to.tzinfo is None:
        time_to = time_to.replace(tzinfo=zone)
    connection = db.scalar(
        select(CalendarConnection).where(
            CalendarConnection.user_id == target_id,
            CalendarConnection.status == "connected",
        )
    )
    if not connection or not connection.provider:
        raise HTTPException(status_code=409, detail="Kalender dosen belum terhubung.")
    if connection.provider == "google":
        busy = await google_free_busy(db, target_id, time_from, time_to)
    elif connection.provider == "microsoft":
        busy = await microsoft_free_busy(db, target_id, time_from, time_to)
    else:
        raise HTTPException(status_code=409, detail="Provider kalender dosen tidak didukung.")
    return {"lecturerId": target_id, "from": time_from.isoformat(), "to": time_to.isoformat(), "busy": busy}


@app.get("/integrations/calendar/events")
async def calendar_events(
    time_from: datetime = Query(alias="from"),
    time_to: datetime = Query(alias="to"),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if user.role != "lecturer":
        raise HTTPException(status_code=403, detail="Detail agenda hanya dapat dibaca oleh pemilik kalender.")
    zone = ZoneInfo("Asia/Jakarta")
    if time_from.tzinfo is None:
        time_from = time_from.replace(tzinfo=zone)
    if time_to.tzinfo is None:
        time_to = time_to.replace(tzinfo=zone)
    connection = db.scalar(
        select(CalendarConnection).where(
            CalendarConnection.user_id == user.id,
            CalendarConnection.status == "connected",
        )
    )
    if not connection or not connection.provider:
        raise HTTPException(status_code=409, detail="Kalender Anda belum terhubung.")
    if connection.provider != "google":
        raise HTTPException(status_code=409, detail="Detail agenda saat ini tersedia untuk Google Calendar.")
    events = await google_calendar_events(db, user.id, time_from, time_to)
    return {
        "lecturerId": user.id,
        "from": time_from.isoformat(),
        "to": time_to.isoformat(),
        "timezone": "Asia/Jakarta",
        "events": events,
    }


@app.delete("/integrations/calendar")
async def calendar_revoke(db: Session = Depends(get_db), user: User = Depends(current_user)):
    connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user.id))
    if connection and connection.provider == "google":
        await revoke_google_calendar(db, user)
        return Response(status_code=204)
    if connection and connection.provider == "microsoft":
        await revoke_microsoft_calendar(db, user)
        return Response(status_code=204)
    if connection:
        connection.provider = None
        connection.status = "not_connected"
        connection.connected_at = None
        connection.last_synced_at = None
        db.commit()
    return Response(status_code=204)


@app.get("/admin/integrations")
def admin_integrations(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return {
        "telegram": {"configured": bool(settings.telegram_bot_token), "linkedAccounts": db.scalar(select(func.count()).select_from(TelegramAccount).where(TelegramAccount.revoked_at.is_(None))) or 0},
        "calendar": {
            "googleConfigured": bool(settings.google_client_id and settings.google_client_secret and settings.fernet_key),
            "microsoftConfigured": bool(settings.microsoft_client_id and settings.microsoft_client_secret and settings.fernet_key),
            "linkedAccounts": db.scalar(
                select(func.count())
                .select_from(CalendarConnection)
                .where(CalendarConnection.status == "connected")
            ) or 0,
        },
        "mcp": {"enabled": True, "transport": settings.mcp_transport},
        "directory": directory_status(db),
    }


@app.get("/admin/users")
def admin_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    links = {item.user_id for item in db.scalars(select(TelegramAccount).where(TelegramAccount.revoked_at.is_(None))).all()}
    return [managed_user_json(user, user.id in links) for user in db.scalars(select(User).order_by(User.role, User.name)).all()]


@app.get("/admin/users/{user_id}")
def admin_user_detail(user_id: str, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    return managed_user_json(user, telegram_account_for_user(db, user.id) is not None)


@app.post("/admin/users", status_code=201)
def admin_user_create(value: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return create_user(db, admin, value)


@app.patch("/admin/users/{user_id}")
def admin_user_update(user_id: str, value: UserUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return update_user(db, admin, user_id, value)


@app.delete("/admin/users/{user_id}", status_code=204)
def admin_user_archive(user_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    archive_user(db, admin, user_id)
    return Response(status_code=204)


@app.post("/admin/users/{user_id}/restore")
def admin_user_restore(user_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return restore_user(db, admin, user_id)


@app.put("/admin/users/{user_id}/availability")
def admin_user_availability_replace(
    user_id: str,
    value: AdminAvailabilityReplace,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return replace_availability(db, admin, user_id, value)


@app.delete("/admin/users/{user_id}/availability", status_code=204)
def admin_user_availability_clear(user_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    clear_availability(db, admin, user_id)
    return Response(status_code=204)


@app.delete("/admin/users/{user_id}/integrations/{integration}", status_code=204)
def admin_user_integration_revoke(
    user_id: str,
    integration: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    revoke_integration(db, admin, user_id, integration)
    return Response(status_code=204)


@app.get("/admin/directory")
def admin_directory(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return {"sync": directory_status(db), "lecturers": directory_rows(db, include_inactive=True, include_accounts=True)}


@app.post("/admin/meetings", status_code=201)
def admin_meeting_create(value: AdminMeetingWrite, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return create_meeting_as_admin(db, admin, value)


@app.put("/admin/meetings/{meeting_id}")
def admin_meeting_update(
    meeting_id: str,
    value: AdminMeetingWrite,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return update_meeting_as_admin(db, admin, meeting_id, value)


@app.delete("/admin/meetings/{meeting_id}", status_code=204)
def admin_meeting_delete(meeting_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    cancel_meeting(db, admin, meeting_id)
    return Response(status_code=204)


@app.get("/admin/audit-logs")
def admin_audit_logs(
    limit: int = Query(default=100, ge=1, le=250),
    query: str = Query(default="", max_length=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return audit_log_rows(db, limit, query)
