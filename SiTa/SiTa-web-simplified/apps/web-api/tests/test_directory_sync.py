from __future__ import annotations

import hashlib
import json

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import (
    AuditLog,
    AvailabilityOverride,
    AvailabilityRule,
    LecturerDirectoryEntry,
    Meeting,
    User,
)
from app.seed import seed_database


SECRET = "rahasia-uji-sita"


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def snapshot(*lecturers: dict) -> dict:
    canonical = json.dumps(
        [
            {
                "active": item["active"],
                "code": item["code"],
                "name": item["name"].strip(),
            }
            for item in sorted(lecturers, key=lambda row: row["code"])
        ],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return {
        "schemaVersion": 1,
        "snapshotId": hashlib.sha256(canonical).hexdigest(),
        "lecturers": list(lecturers),
    }


def sync(client: TestClient, payload: dict, secret: str = SECRET):
    return client.put(
        "/integrations/sita/lecturer-directory",
        json=payload,
        headers={"X-SiTa-Token": secret},
    )


def login(client: TestClient, email: str = "dosen.demo@telkomuniversity.ac.id") -> None:
    response = client.post("/auth/dev-login", json={"email": email})
    assert response.status_code == 200, response.text


def test_directory_sync_fails_closed_without_valid_service_secret() -> None:
    reset_database()
    payload = snapshot({"code": "ZZZ", "name": "Dosen Baru", "active": True})
    with TestClient(app) as client:
        settings.service_token = ""
        unavailable = sync(client, payload)
        assert unavailable.status_code == 503

        settings.service_token = SECRET
        assert sync(client, payload, "").status_code == 403
        assert sync(client, payload, "salah").status_code == 403

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LecturerDirectoryEntry)) == 0


def test_directory_sync_is_idempotent_does_not_provision_or_copy_scheduling_data() -> None:
    reset_database()
    with TestClient(app) as client:
        login(client)
        created_meeting = client.post(
            "/meetings",
            json={
                "title": "Rapat yang Harus Tetap Ada",
                "agenda": "Memastikan sinkronisasi direktori tidak menyentuh jadwal.",
                "date": "2026-09-03",
                "startTime": "09:00",
                "endTime": "10:00",
                "location": "Ruang A",
                "participantEmails": ["dosen02@telkomuniversity.ac.id"],
            },
        )
        assert created_meeting.status_code == 201, created_meeting.text
        meeting_id = created_meeting.json()["id"]

        with SessionLocal() as db:
            users_before = db.scalar(select(func.count()).select_from(User))
            rules_before = db.scalar(select(func.count()).select_from(AvailabilityRule))
            overrides_before = db.scalar(select(func.count()).select_from(AvailabilityOverride))
            meeting_before = db.get(Meeting, meeting_id)
            meeting_state_before = (
                meeting_before.title,
                meeting_before.meeting_date,
                meeting_before.start_time,
                meeting_before.end_time,
                meeting_before.status,
                meeting_before.creator_id,
            )

        payload = snapshot(
            {"code": "DMD", "name": "Nama Dosen Canonical", "active": True},
            {"code": "ZZZ", "name": "Dosen Belum Diprovisikan", "active": True},
        )
        response = sync(client, payload)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "synced"
        assert response.json()["created"] == 2
        assert response.json()["matchedAccounts"] == 1

        directory = client.get("/directory/lecturers")
        assert directory.status_code == 200, directory.text
        assert [(row["code"], row["name"]) for row in directory.json()] == [
            ("DMD", "Nama Dosen Canonical"),
            ("ZZZ", "Dosen Belum Diprovisikan"),
        ]
        for row in directory.json():
            assert set(row) == {"code", "name", "active", "syncedAt"}
            serialized = json.dumps(row).lower()
            assert "availability" not in serialized
            assert "schedule" not in serialized
            assert "meeting" not in serialized
            assert "email" not in serialized

        replay = sync(client, payload)
        assert replay.status_code == 200
        assert replay.json()["status"] == "unchanged"
        assert replay.json()["created"] == 0
        assert replay.json()["updated"] == 0

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User)) == users_before
        assert db.scalar(select(User).where(User.lecturer_code == "ZZZ")) is None
        dmd = db.scalar(select(User).where(User.lecturer_code == "DMD"))
        assert dmd.name == "Nama Dosen Canonical"
        assert dmd.active is True
        assert db.scalar(select(func.count()).select_from(AvailabilityRule)) == rules_before
        assert db.scalar(select(func.count()).select_from(AvailabilityOverride)) == overrides_before
        meeting_after = db.get(Meeting, meeting_id)
        assert (
            meeting_after.title,
            meeting_after.meeting_date,
            meeting_after.start_time,
            meeting_after.end_time,
            meeting_after.status,
            meeting_after.creator_id,
        ) == meeting_state_before
        assert db.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "directory.synced")
        ) == 1


def test_directory_contract_rejects_bad_digest_duplicates_and_extra_domain_fields_atomically() -> None:
    reset_database()
    good = snapshot({"code": "ZZZ", "name": "Dosen Baru", "active": True})
    bad_digest = {**good, "snapshotId": "0" * 64}
    duplicate = snapshot(
        {"code": "ZZZ", "name": "Dosen Satu", "active": True},
        {"code": "ZZZ", "name": "Dosen Dua", "active": False},
    )
    top_level_schedule = {**good, "availability": [{"weekday": 1, "hour": 8}]}
    item_schedule = snapshot(
        {
            "code": "ZZZ",
            "name": "Dosen Baru",
            "active": True,
            "schedule": [{"date": "2026-09-03"}],
        }
    )

    with TestClient(app) as client:
        for payload in (bad_digest, duplicate, top_level_schedule, item_schedule):
            response = sync(client, payload)
            assert response.status_code == 422, response.text

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LecturerDirectoryEntry)) == 0
        assert db.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "directory.synced")
        ) == 0


def test_directory_update_preserves_absent_rows_and_local_account_access_state() -> None:
    reset_database()
    first = snapshot(
        {"code": "DMD", "name": "Nama Awal", "active": True},
        {"code": "ZZZ", "name": "Tetap Tersimpan", "active": True},
    )
    second = snapshot({"code": "DMD", "name": "Nama Baru", "active": False})

    with TestClient(app) as client:
        assert sync(client, first).status_code == 200
        changed = sync(client, second)
        assert changed.status_code == 200, changed.text
        assert changed.json()["updated"] == 1
        assert changed.json()["recordCount"] == 1

        login(client)
        visible = client.get("/directory/lecturers").json()
        assert [row["code"] for row in visible] == ["ZZZ"]

        login(client, "admin.demo@telkomuniversity.ac.id")
        admin_view = client.get("/admin/directory")
        assert admin_view.status_code == 200, admin_view.text
        by_code = {row["code"]: row for row in admin_view.json()["lecturers"]}
        assert by_code["DMD"]["active"] is False
        assert by_code["DMD"]["account"]["active"] is True
        assert by_code["ZZZ"]["active"] is True
        assert by_code["ZZZ"]["account"] is None

    with SessionLocal() as db:
        assert db.get(LecturerDirectoryEntry, "ZZZ") is not None
        dmd = db.scalar(select(User).where(User.lecturer_code == "DMD"))
        assert dmd.name == "Nama Baru"
        assert dmd.active is True
        assert db.scalar(select(User).where(User.lecturer_code == "ZZZ")) is None
