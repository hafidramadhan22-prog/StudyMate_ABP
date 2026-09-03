import os
import re

os.environ["SITA_DATABASE_URL"] = "sqlite://"
os.environ["SITA_ALLOW_DEMO_LOGIN"] = "true"
os.environ["SITA_TELEGRAM_BOT_TOKEN"] = ""
os.environ["SITA_OTP_SMTP_HOST"] = ""
os.environ["SITA_GOOGLE_CLIENT_ID"] = "client-id"
os.environ["SITA_GOOGLE_CLIENT_SECRET"] = "client-secret"
os.environ["SITA_FERNET_KEY"] = "x6-AVZcflx5Y2lXdj9NzVeDNk4drG8X-QzrEFwKj1i0="

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.google_calendar import encrypt_secret
from app.main import app
from app.models import CalendarCredential, GoogleIdentity, GoogleLoginState
from app.security import token_hash
from app.seed import seed_database

SUB = "sub-auto-connect"
EMAIL = "pribadi@gmail.com"

SCOPES = "openid email profile https://www.googleapis.com/auth/calendar.freebusy https://www.googleapis.com/auth/calendar.events"


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def add_state(db, state: str, minutes: int = 30) -> GoogleLoginState:
    row = GoogleLoginState(
        state_hash=token_hash(state),
        code_verifier="verifier",
        return_to="/",
        expires_at=datetime.utcnow() + timedelta(minutes=minutes),
    )
    db.add(row)
    db.commit()
    return row


def stage_calendar_tokens(db, state: str, *, with_calendar: bool = True) -> None:
    row = db.get(GoogleLoginState, token_hash(state))
    row.google_sub = SUB
    if with_calendar:
        row.calendar_access_encrypted = encrypt_secret("access-token")
        row.calendar_refresh_encrypted = encrypt_secret("refresh-token")
        row.calendar_expires_at = datetime.utcnow() + timedelta(hours=1)
        row.calendar_scopes = SCOPES
        row.calendar_external_email = EMAIL
    db.commit()


async def fake_exchange(db, state, code):
    row = db.get(GoogleLoginState, token_hash(state))
    stage_calendar_tokens(db, state)
    return row, {"sub": SUB, "email": EMAIL, "name": "User"}


async def fake_exchange_no_calendar(db, state, code):
    row = db.get(GoogleLoginState, token_hash(state))
    stage_calendar_tokens(db, state, with_calendar=False)
    return row, {"sub": SUB, "email": EMAIL, "name": "User"}


def calendar_status(client: TestClient, lecturer_id: str) -> dict:
    rows = client.get("/integrations/calendar/status").json()
    return next(item for item in rows if item["lecturerId"] == lecturer_id)


def test_google_login_auto_connects_calendar(monkeypatch) -> None:
    reset_database()
    with TestClient(app) as client:
        with SessionLocal() as db:
            db.add(
                GoogleIdentity(
                    user_id="demo-lecturer",
                    google_sub=SUB,
                    google_email=EMAIL,
                )
            )
            db.commit()
        monkeypatch.setattr("app.main.exchange_login_code", fake_exchange)
        add_state(SessionLocal(), "state-auto")

        response = client.get("/auth/google/callback?state=state-auto&code=code", follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"].endswith("/")

    status = calendar_status(client, "demo-lecturer")
    assert status["status"] == "connected"
    assert status["provider"] == "google"

    with SessionLocal() as db:
        credential = db.query(CalendarCredential).filter_by(user_id="demo-lecturer").first()
        assert credential is not None
        assert credential.refresh_token_encrypted is not None


def test_google_login_without_calendar_grant_stays_disconnected(monkeypatch) -> None:
    reset_database()
    with TestClient(app) as client:
        with SessionLocal() as db:
            db.add(
                GoogleIdentity(
                    user_id="demo-lecturer",
                    google_sub=SUB,
                    google_email=EMAIL,
                )
            )
            db.commit()
        monkeypatch.setattr("app.main.exchange_login_code", fake_exchange_no_calendar)
        add_state(SessionLocal(), "state-nocal")

        response = client.get("/auth/google/callback?state=state-nocal&code=code", follow_redirects=False)
        assert response.status_code == 303

    status = calendar_status(client, "demo-lecturer")
    assert status["status"] == "not_connected"


def test_bridge_login_attaches_calendar_after_otp(monkeypatch, capsys) -> None:
    reset_database()
    with TestClient(app) as client:
        monkeypatch.setattr("app.main.exchange_login_code", fake_exchange)
        add_state(SessionLocal(), "state-bridge")

        response = client.get("/auth/google/callback?state=state-bridge&code=code", follow_redirects=False)
        assert response.status_code == 303
        assert "/auth/bridge" in response.headers["location"]

        sent = client.post(
            "/auth/link/send-otp",
            json={"googleSub": SUB, "googleEmail": EMAIL, "dosenCode": "DMD"},
        )
        assert sent.status_code == 200, sent.text
        match = re.search(r"\[OTP\].*?(\d{6})", capsys.readouterr().out)
        assert match
        verified = client.post("/auth/link/verify", json={"googleSub": SUB, "otp": match.group(1)})
        assert verified.status_code == 200, verified.text

    status = calendar_status(client, "demo-lecturer")
    assert status["status"] == "connected"
    assert status["provider"] == "google"


def test_login_url_requests_calendar_scopes_offline() -> None:
    reset_database()
    with TestClient(app) as client:
        redirect = client.get("/auth/google", follow_redirects=False)
        location = redirect.headers["location"]
        assert "access_type=offline" in location
        assert "include_granted_scopes=true" in location
        assert "calendar.freebusy" in location
        assert "calendar.events" in location