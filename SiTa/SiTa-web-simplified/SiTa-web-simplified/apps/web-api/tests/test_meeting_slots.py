import os

os.environ["SITA_DATABASE_URL"] = "sqlite://"
os.environ["SITA_ALLOW_DEMO_LOGIN"] = "true"
os.environ["SITA_TELEGRAM_BOT_TOKEN"] = ""
os.environ["SITA_OTP_SMTP_HOST"] = ""

from fastapi.testclient import TestClient

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CalendarConnection
from app.seed import seed_database


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def login(client: TestClient, email: str = "dosen.demo@telkomuniversity.ac.id") -> None:
    response = client.post("/auth/dev-login", json={"email": email})
    assert response.status_code == 200, response.text


POLL_PAYLOAD = {
    "title": "Review Progres Polling",
    "agenda": "Menyepakati waktu ketersediaan bersama.",
    "dateStart": "2026-08-24",
    "dateEnd": "2026-08-25",
    "slotStartTime": "09:00",
    "slotEndTime": "11:00",
    "timezone": "Asia/Jakarta",
    "location": "Ruang Rapat FIF",
    "date": "2026-08-24",
    "startTime": "09:00",
    "endTime": "10:00",
    "participantEmails": ["dosen02@telkomuniversity.ac.id", "dosen04@telkomuniversity.ac.id"],
}


def test_create_poll_meeting_and_grid() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        created = client.post("/meetings", json=POLL_PAYLOAD)
        assert created.status_code == 201, created.text
        event = created.json()
        assert event["dateStart"] == "2026-08-24"
        assert event["dateEnd"] == "2026-08-25"
        assert event["slotStartTime"] == "09:00"
        assert event["slotEndTime"] == "11:00"
        assert event["date"] == "2026-08-24"
        assert event["startTime"] == "09:00"
        assert event["timezone"] == "Asia/Jakarta"
        assert event["status"] == "open"

        grid = client.get(f"/meetings/{event['id']}/slots")
        assert grid.status_code == 200, grid.text
        payload = grid.json()
        assert payload["stepMinutes"] == 30
        assert payload["slotStartTime"] == "09:00"
        assert payload["slotEndTime"] == "11:00"
        assert len(payload["participants"]) == 3, payload["participants"]
        for voter in payload["participants"]:
            assert voter["marks"] == []
        for key, count in payload["counts"].items():
            assert count == {"available": 0, "of": 3}
        assert "2026-08-24_09:00" in payload["counts"]
        assert "2026-08-24_10:30" in payload["counts"]
        assert "2026-08-25_10:30" in payload["counts"]
        assert "2026-08-24_11:00" not in payload["counts"]
        assert payload["importable"]["connected"] is False


def test_put_me_slots_and_counts() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]

        invalid_time = client.put(
            f"/meetings/{meeting_id}/slots/me",
            json={"marks": ["2026-08-24_11:00"]},
        )
        assert invalid_time.status_code == 422

        invalid_date = client.put(
            f"/meetings/{meeting_id}/slots/me",
            json={"marks": ["2026-08-26_09:00"]},
        )
        assert invalid_date.status_code == 422

        ok = client.put(
            f"/meetings/{meeting_id}/slots/me",
            json={"marks": ["2026-08-24_09:00", "2026-08-24_10:00"]},
        )
        assert ok.status_code == 200, ok.text
        payload = ok.json()
        mine = next(item for item in payload["participants"] if item["userId"] == "demo-lecturer")
        assert mine["marks"] == ["2026-08-24_09:00", "2026-08-24_10:00"]
        assert mine["sources"] == ["manual"]
        assert payload["counts"]["2026-08-24_09:00"] == {"available": 1, "of": 3}

        replaced = client.put(f"/meetings/{meeting_id}/slots/me", json={"marks": []})
        assert replaced.json()["counts"]["2026-08-24_09:00"]["available"] == 0


def test_slots_forbidden_for_outsider() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]
        client.get("/auth/logout")
        login(client, "dosen03@telkomuniversity.ac.id")
        view = client.get(f"/meetings/{meeting_id}/slots")
        assert view.status_code == 403
        mark = client.put(f"/meetings/{meeting_id}/slots/me", json={"marks": ["2026-08-24_09:00"]})
        assert mark.status_code == 403


async def fake_google_free_busy(db, user_id: str, time_min, time_max):
    return [
        {"start": "2026-08-24T10:00:00+07:00", "end": "2026-08-24T11:00:00+07:00"},
        {"start": "2026-08-25T09:00:00Z", "end": "2026-08-25T10:00:00Z"},
    ]


def test_import_calendar_slots(monkeypatch) -> None:
    reset_database()
    with TestClient(app) as client:
        with SessionLocal() as db:
            connection = db.query(CalendarConnection).filter(CalendarConnection.user_id == "demo-lecturer").first()
            connection.provider = "google"
            connection.status = "connected"
            db.commit()
        monkeypatch.setattr("app.google_calendar.google_free_busy", fake_google_free_busy)
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]
        imported = client.post(f"/meetings/{meeting_id}/slots/import-calendar")
        assert imported.status_code == 200, imported.text
        payload = imported.json()
        mine = next(item for item in payload["participants"] if item["userId"] == "demo-lecturer")
        assert min(payload["counts"]["2026-08-24_10:00"]["available"] for _ in [1]) == 0
        assert "2026-08-24_10:00" not in mine["marks"]
        assert "2026-08-24_10:30" not in mine["marks"]
        assert "2026-08-24_09:00" in mine["marks"]
        assert "2026-08-25_10:00" in mine["marks"]
        assert mine["sources"] == ["calendar"]
        assert payload["counts"]["2026-08-24_09:00"]["available"] == 1


def test_import_without_connection_returns_409() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]
        imported = client.post(f"/meetings/{meeting_id}/slots/import-calendar")
        assert imported.status_code == 409
        assert "belum terhubung" in imported.json()["error"]["message"]


def test_legacy_meeting_still_works() -> None:
    reset_database()
    legacy = {
        "title": "Rapat Legacy",
        "agenda": "Tanpa poll, jalur MCP/bot tetap.",
        "date": "2026-08-10",
        "startTime": "09:00",
        "endTime": "10:00",
        "location": "Ruang Rapat",
        "participantEmails": ["dosen02@telkomuniversity.ac.id"],
    }
    with TestClient(app) as client:
        login(client)
        created = client.post("/meetings", json=legacy)
        assert created.status_code == 201, created.text
        event = created.json()
        assert "dateStart" not in event
        assert event["date"] == "2026-08-10"
        assert event["startTime"] == "09:00"

        slots = client.get(f"/meetings/{event['id']}/slots")
        assert slots.status_code == 422


def test_poll_window_validation() -> None:
    reset_database()
    cases = [
        {"dateEnd": "2026-09-30", "detail": "Rentang tanggal maksimal"},
        {"slotStartTime": "09:15", "detail": "kelipatan 30 menit"},
        {"slotStartTime": "09:00", "slotEndTime": "20:00", "detail": "sampai 10 jam"},
        {"timezone": "Mars/Olympus", "detail": "Timezone"},
    ]
    with TestClient(app) as client:
        login(client)
        for override in cases:
            payload = {**POLL_PAYLOAD, **override}
            response = client.post("/meetings", json=payload)
            assert response.status_code == 422, (override, response.text)
            errors = response.json()["error"]["detail"]["errors"]
            messages = " ".join(error.get("msg", "") for error in errors).lower()
            assert override["detail"].lower() in messages, (override, messages)


def test_finalize_locks_event_and_writes_fixed_slot() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]

        finalized = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": ["2026-08-24_10:00", "2026-08-24_10:30"]},
        )
        assert finalized.status_code == 200, finalized.text
        event = finalized.json()
        assert event["status"] == "fixed"
        assert event["date"] == "2026-08-24"
        assert event["startTime"] == "10:00"
        assert event["endTime"] == "11:00"
        assert event["fixedAt"]

        again = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": ["2026-08-24_10:30"]},
        )
        assert again.status_code == 409

        changed = client.put(
            f"/meetings/{meeting_id}/slots/me",
            json={"marks": ["2026-08-24_09:00"]},
        )
        assert changed.status_code == 409
        assert "tidak dapat diubah" in changed.json()["error"]["message"]

        imported = client.post(f"/meetings/{meeting_id}/slots/import-calendar")
        assert imported.status_code == 409


def test_finalize_requires_contiguous_single_day_block() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]

        gapped = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": ["2026-08-24_09:00", "2026-08-24_10:00"]},
        )
        assert gapped.status_code == 422
        assert "berurutan tanpa celah" in gapped.json()["error"]["message"]

        cross_day = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": ["2026-08-24_09:00", "2026-08-25_09:00"]},
        )
        assert cross_day.status_code == 422
        assert "satu tanggal yang sama" in cross_day.json()["error"]["message"]

        empty = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": []},
        )
        assert empty.status_code == 422


def test_finalize_rejects_outside_grid() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]
        for slots in (
            ["2026-08-26_09:00"],
            ["2026-08-24_11:00"],
            ["2026-08-24_10:15"],
        ):
            response = client.post(f"/meetings/{meeting_id}/finalize", json={"slots": slots})
            assert response.status_code == 422, (slots, response.text)


def test_finalize_forbidden_for_non_creator() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        meeting_id = client.post("/meetings", json=POLL_PAYLOAD).json()["id"]
        client.get("/auth/logout")
        login(client, "dosen02@telkomuniversity.ac.id")
        participant = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": ["2026-08-24_10:00"]},
        )
        assert participant.status_code == 403
        login(client, "dosen03@telkomuniversity.ac.id")
        outsider = client.post(
            f"/meetings/{meeting_id}/finalize",
            json={"slots": ["2026-08-24_10:00"]},
        )
        assert outsider.status_code == 403