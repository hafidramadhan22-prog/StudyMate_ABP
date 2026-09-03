import os
import asyncio
from urllib.parse import parse_qs, urlparse

from cryptography.fernet import Fernet

os.environ["SITA_DATABASE_URL"] = "sqlite://"
os.environ["SITA_ALLOW_DEMO_LOGIN"] = "true"
os.environ["SITA_TELEGRAM_BOT_TOKEN"] = ""

from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.seed import seed_database
from app.telegram import confirm_link, create_link_token, link_preview
from app.telegram import handle_update
from app.config import settings
from app.google_calendar import (
    GOOGLE_SCOPES,
    consume_oauth_state,
    create_google_authorization,
    decrypt_secret,
    encrypt_secret,
    google_event_json,
)
from app.microsoft_calendar import (
    MICROSOFT_SCOPES,
    consume_microsoft_oauth_state,
    create_microsoft_authorization,
    decrypt_microsoft_secret,
    encrypt_microsoft_secret,
)
from app.models import User


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def login(client: TestClient, email: str) -> None:
    response = client.post("/auth/dev-login", json={"email": email})
    assert response.status_code == 200, response.text


def test_login_directory_and_availability() -> None:
    reset_database()
    with TestClient(app) as client:
        assert client.get("/me").status_code == 401
        login(client, "dosen.demo@telkomuniversity.ac.id")
        assert client.get("/me").json()["role"] == "lecturer"
        assert len(client.get("/lecturers").json()) == 20
        assert len(client.get("/availability").json()) == 20
        toggled = client.put(
            "/availability/me/slots",
            json={"date": "2026-08-20", "startTime": "09:00", "endTime": "10:00"},
        )
        assert toggled.status_code == 200


def test_meeting_rbac_and_participant_response() -> None:
    reset_database()
    payload = {
        "title": "Rapat Integrasi",
        "agenda": "Menguji website, Telegram, dan MCP.",
        "date": "2026-08-20",
        "startTime": "09:00",
        "endTime": "10:00",
        "location": "Ruang A",
        "participantEmails": ["dosen02@telkomuniversity.ac.id"],
    }
    with TestClient(app) as lecturer:
        login(lecturer, "dosen.demo@telkomuniversity.ac.id")
        created = lecturer.post("/meetings", json=payload)
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]
    with TestClient(app) as invited:
        login(invited, "dosen02@telkomuniversity.ac.id")
        response = invited.post(f"/meetings/{meeting_id}/responses/me", json={"response": "accepted"})
        assert response.status_code == 200
        assert response.json()["status"] == "open"
    with TestClient(app) as admin:
        login(admin, "admin.demo@telkomuniversity.ac.id")
        assert admin.post("/meetings", json=payload).status_code == 403
        assert len(admin.get("/meetings").json()) == 1
        assert len(admin.get("/admin/users").json()) == 21
        assert admin.patch("/admin/users/demo-admin", json={"active": False}).status_code == 409


def test_telegram_link_token_is_one_time_and_conflict_safe() -> None:
    reset_database()
    with SessionLocal() as db:
        raw = create_link_token(db, "998877", "998877", "dosen_uji")
        assert link_preview(db, raw)["tokenStatus"] == "valid"
        account = confirm_link(db, raw, "demo-lecturer")
        assert account.username == "dosen_uji"
        assert link_preview(db, raw)["tokenStatus"] == "used"


def test_telegram_start_creates_web_link_without_real_network() -> None:
    reset_database()

    class FakeTelegram:
        def __init__(self):
            self.messages = []

        async def send_message(self, chat_id, text, reply_markup=None):
            self.messages.append((chat_id, text, reply_markup))

        async def answer_callback(self, callback_id, text):
            raise AssertionError("callback tidak diharapkan")

    fake = FakeTelegram()
    update = {
        "update_id": 123,
        "message": {
            "text": "/start",
            "from": {"id": 998877, "username": "dosen_uji"},
            "chat": {"id": 998877, "type": "private"},
        },
    }
    with SessionLocal() as db:
        asyncio.run(handle_update(db, update, fake))
    assert len(fake.messages) == 1
    assert "/link/telegram?token=" in fake.messages[0][1]


def test_mcp_registers_sita_tools() -> None:
    from app.mcp_server import mcp

    names = {tool.name for tool in asyncio.run(mcp.list_tools())}
    assert names == {
        "cari_dosen",
        "lihat_availability",
        "lihat_meeting_saya",
        "buat_meeting",
        "respons_undangan",
    }


def test_google_oauth_uses_state_pkce_minimum_scopes_and_encryption() -> None:
    reset_database()
    previous = (
        settings.google_client_id,
        settings.google_client_secret,
        settings.fernet_key,
        settings.google_redirect_uri,
    )
    settings.google_client_id = "google-client-test"
    settings.google_client_secret = "google-secret-test"
    settings.fernet_key = Fernet.generate_key().decode("ascii")
    settings.google_redirect_uri = "http://localhost:8000/integrations/calendar/google/callback"
    try:
        with SessionLocal() as db:
            user = db.get(User, "demo-lecturer")
            url = create_google_authorization(db, user)
            query = parse_qs(urlparse(url).query)
            assert query["client_id"] == ["google-client-test"]
            assert query["code_challenge_method"] == ["S256"]
            assert query["access_type"] == ["offline"]
            assert set(query["scope"][0].split(" ")) == set(GOOGLE_SCOPES)
            consume_oauth_state(db, user, query["state"][0])
        encrypted = encrypt_secret("token-rahasia")
        assert "token-rahasia" not in encrypted
        assert decrypt_secret(encrypted) == "token-rahasia"
    finally:
        (
            settings.google_client_id,
            settings.google_client_secret,
            settings.fernet_key,
            settings.google_redirect_uri,
        ) = previous


def test_google_event_detail_is_normalized_to_wib_and_ignores_free_events() -> None:
    event = google_event_json(
        {
            "id": "event-1",
            "summary": "Seminar",
            "description": "Pembahasan integrasi kalender.",
            "location": "Ruang Rapat",
            "start": {"dateTime": "2026-08-18T07:30:00Z"},
            "end": {"dateTime": "2026-08-18T08:30:00Z"},
            "status": "confirmed",
            "transparency": "opaque",
            "htmlLink": "https://calendar.google.com/calendar/event?eid=test",
        }
    )
    assert event is not None
    assert event["title"] == "Seminar"
    assert event["description"] == "Pembahasan integrasi kalender."
    assert event["start"] == "2026-08-18T14:30:00+07:00"
    assert event["end"] == "2026-08-18T15:30:00+07:00"
    assert google_event_json(
        {
            "id": "free-event",
            "start": {"dateTime": "2026-08-18T07:30:00Z"},
            "end": {"dateTime": "2026-08-18T08:30:00Z"},
            "transparency": "transparent",
        }
    ) is None


def test_microsoft_oauth_uses_state_pkce_offline_access_and_encryption() -> None:
    reset_database()
    previous = (
        settings.microsoft_client_id,
        settings.microsoft_client_secret,
        settings.microsoft_tenant_id,
        settings.microsoft_redirect_uri,
        settings.fernet_key,
    )
    settings.microsoft_client_id = "microsoft-client-test"
    settings.microsoft_client_secret = "microsoft-secret-test"
    settings.microsoft_tenant_id = "organizations"
    settings.microsoft_redirect_uri = "http://localhost:8000/integrations/calendar/microsoft/callback"
    settings.fernet_key = Fernet.generate_key().decode("ascii")
    try:
        with SessionLocal() as db:
            user = db.get(User, "demo-lecturer")
            url = create_microsoft_authorization(db, user)
            parsed = urlparse(url)
            query = parse_qs(parsed.query)
            assert parsed.netloc == "login.microsoftonline.com"
            assert parsed.path.startswith("/organizations/")
            assert query["client_id"] == ["microsoft-client-test"]
            assert query["code_challenge_method"] == ["S256"]
            assert set(query["scope"][0].split(" ")) == set(MICROSOFT_SCOPES)
            assert "offline_access" in query["scope"][0]
            consume_microsoft_oauth_state(db, user, query["state"][0])
        encrypted = encrypt_microsoft_secret("token-microsoft-rahasia")
        assert "token-microsoft-rahasia" not in encrypted
        assert decrypt_microsoft_secret(encrypted) == "token-microsoft-rahasia"
    finally:
        (
            settings.microsoft_client_id,
            settings.microsoft_client_secret,
            settings.microsoft_tenant_id,
            settings.microsoft_redirect_uri,
            settings.fernet_key,
        ) = previous
