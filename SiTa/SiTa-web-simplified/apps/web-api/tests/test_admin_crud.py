from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import (
    AuditLog,
    AvailabilityOverride,
    AvailabilityRule,
    CalendarConnection,
    CalendarCredential,
    Meeting,
    SessionToken,
    TelegramAccount,
    User,
)
from app.seed import seed_database


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def login(client: TestClient, email: str) -> None:
    response = client.post("/auth/dev-login", json={"email": email})
    assert response.status_code == 200, response.text


def login_admin(client: TestClient) -> None:
    login(client, "admin.demo@telkomuniversity.ac.id")


def new_lecturer_payload(**overrides) -> dict:
    payload = {
        "name": "Dosen CRUD",
        "email": "dosen.crud@telkomuniversity.ac.id",
        "role": "lecturer",
        "lecturerCode": "CRD",
        "faculty": "Fakultas Informatika",
        "studyProgram": "S1 Informatika",
        "active": True,
    }
    payload.update(overrides)
    return payload


def admin_meeting_payload(**overrides) -> dict:
    payload = {
        "creatorId": "demo-lecturer",
        "title": "Rapat Kelola Admin",
        "agenda": "Menguji CRUD meeting oleh admin secara end-to-end.",
        "dateStart": "2026-09-07",
        "dateEnd": "2026-09-08",
        "slotStartTime": "09:00",
        "slotEndTime": "11:00",
        "timezone": "Asia/Jakarta",
        "location": "Ruang Rapat A",
        "participantEmails": ["dosen02@telkomuniversity.ac.id"],
    }
    payload.update(overrides)
    return payload


def test_admin_routes_reject_anonymous_and_lecturer_sessions() -> None:
    reset_database()
    with TestClient(app) as anonymous:
        assert anonymous.get("/admin/users").status_code == 401

    with TestClient(app) as lecturer:
        login(lecturer, "dosen.demo@telkomuniversity.ac.id")
        attempts = (
            lecturer.get("/admin/users"),
            lecturer.post("/admin/users", json=new_lecturer_payload()),
            lecturer.put(
                "/admin/users/demo-lecturer/availability",
                json={"recurringAvailableSlots": [], "slotOverrides": {}},
            ),
            lecturer.delete("/admin/users/demo-lecturer/integrations/telegram"),
            lecturer.post("/admin/meetings", json=admin_meeting_payload()),
            lecturer.get("/admin/audit-logs"),
        )
        assert [response.status_code for response in attempts] == [403] * len(attempts)


def test_admin_user_crud_revokes_sessions_and_records_actor_audit() -> None:
    reset_database()
    with TestClient(app) as admin, TestClient(app) as lecturer:
        login_admin(admin)
        created = admin.post("/admin/users", json=new_lecturer_payload())
        assert created.status_code == 201, created.text
        user_id = created.json()["id"]
        assert created.json()["lecturerCode"] == "CRD"
        assert created.json()["status"] == "active"

        detail = admin.get(f"/admin/users/{user_id}")
        assert detail.status_code == 200
        assert detail.json()["email"] == "dosen.crud@telkomuniversity.ac.id"
        assert admin.get("/admin/users/tidak-ada").status_code == 404

        duplicate_email = admin.post(
            "/admin/users",
            json=new_lecturer_payload(lecturerCode="CR2"),
        )
        assert duplicate_email.status_code == 409
        duplicate_code = admin.post(
            "/admin/users",
            json=new_lecturer_payload(email="beda@telkomuniversity.ac.id"),
        )
        assert duplicate_code.status_code == 409

        login(lecturer, "dosen.crud@telkomuniversity.ac.id")
        assert lecturer.get("/me").status_code == 200

        disabled = admin.patch(f"/admin/users/{user_id}", json={"active": False})
        assert disabled.status_code == 200, disabled.text
        assert disabled.json()["status"] == "inactive"
        assert lecturer.get("/me").status_code == 401

        restored = admin.post(f"/admin/users/{user_id}/restore")
        assert restored.status_code == 200
        assert restored.json()["status"] == "active"
        # Restore tidak boleh menghidupkan kembali token sesi yang sudah dicabut.
        assert lecturer.get("/me").status_code == 401

        login(lecturer, "dosen.crud@telkomuniversity.ac.id")
        assert lecturer.get("/me").status_code == 200
        archived = admin.delete(f"/admin/users/{user_id}")
        assert archived.status_code == 204
        assert lecturer.get("/me").status_code == 401
        assert admin.get(f"/admin/users/{user_id}").json()["status"] == "inactive"

        assert admin.delete("/admin/users/demo-admin").status_code == 409

        logs = admin.get("/admin/audit-logs", params={"query": "user."})
        assert logs.status_code == 200, logs.text
        actions = {row["action"] for row in logs.json() if row["targetId"] == user_id}
        assert {"user.created", "user.updated", "user.reactivated", "user.deactivated"} <= actions
        for row in logs.json():
            if row["targetId"] == user_id:
                assert row["actor"]["id"] == "demo-admin"

    with SessionLocal() as db:
        user = db.get(User, user_id)
        assert user is not None and user.active is False
        assert db.scalar(
            select(func.count())
            .select_from(SessionToken)
            .where(SessionToken.user_id == user_id, SessionToken.revoked_at.is_(None))
        ) == 0


def test_admin_user_validation_is_atomic_and_protects_admin_role() -> None:
    reset_database()
    with TestClient(app) as admin:
        login_admin(admin)
        assert admin.post(
            "/admin/users",
            json=new_lecturer_payload(lecturerCode=None),
        ).status_code == 422
        assert admin.post(
            "/admin/users",
            json=new_lecturer_payload(role="admin", lecturerCode="ADM"),
        ).status_code == 422
        assert admin.patch(
            "/admin/users/demo-admin",
            json={"role": "lecturer", "lecturerCode": "ADM"},
        ).status_code == 409
        assert admin.patch("/admin/users/demo-admin", json={"active": False}).status_code == 409
        assert admin.patch("/admin/users/demo-lecturer", json={}).status_code == 422

    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 21
        root_admin = db.get(User, "demo-admin")
        assert root_admin.role == "admin" and root_admin.active is True


def test_admin_replaces_and_clears_availability_deterministically_with_audit() -> None:
    reset_database()
    replacement = {
        "recurringAvailableSlots": ["1-08", "3-13", "5-16"],
        "slotOverrides": {
            "2026-09-07_09:00_10:00": True,
            "2026-09-08_13:00_14:00": False,
        },
    }
    with TestClient(app) as admin:
        login_admin(admin)
        response = admin.put("/admin/users/demo-lecturer/availability", json=replacement)
        assert response.status_code == 200, response.text
        assert response.json()["recurringAvailableSlots"] == ["1-08", "3-13", "5-16"]
        assert response.json()["slotOverrides"] == replacement["slotOverrides"]

        row = next(
            item for item in admin.get("/availability").json()
            if item["lecturerId"] == "demo-lecturer"
        )
        assert row["recurringAvailableSlots"] == ["1-08", "3-13", "5-16"]
        assert row["slotOverrides"] == replacement["slotOverrides"]

        duplicate = admin.put(
            "/admin/users/demo-lecturer/availability",
            json={"recurringAvailableSlots": ["1-08", "1-08"], "slotOverrides": {}},
        )
        assert duplicate.status_code == 422
        reversed_time = admin.put(
            "/admin/users/demo-lecturer/availability",
            json={
                "recurringAvailableSlots": [],
                "slotOverrides": {"2026-09-07_10:00_09:00": True},
            },
        )
        assert reversed_time.status_code == 422

        # Kedua request gagal harus rollback seluruh delete awal di service.
        row_after_invalid = next(
            item for item in admin.get("/availability").json()
            if item["lecturerId"] == "demo-lecturer"
        )
        assert row_after_invalid["recurringAvailableSlots"] == ["1-08", "3-13", "5-16"]
        assert row_after_invalid["slotOverrides"] == replacement["slotOverrides"]

        assert admin.put(
            "/admin/users/demo-admin/availability",
            json={"recurringAvailableSlots": [], "slotOverrides": {}},
        ).status_code == 422

        cleared = admin.delete("/admin/users/demo-lecturer/availability")
        assert cleared.status_code == 204
        final_row = next(
            item for item in admin.get("/availability").json()
            if item["lecturerId"] == "demo-lecturer"
        )
        assert final_row["recurringAvailableSlots"] == []
        assert final_row["slotOverrides"] == {}

    with SessionLocal() as db:
        assert db.scalar(
            select(func.count()).select_from(AvailabilityRule).where(AvailabilityRule.user_id == "demo-lecturer")
        ) == 0
        assert db.scalar(
            select(func.count()).select_from(AvailabilityOverride).where(AvailabilityOverride.user_id == "demo-lecturer")
        ) == 0
        audits = list(
            db.scalars(
                select(AuditLog).where(
                    AuditLog.actor_id == "demo-admin",
                    AuditLog.action == "availability.replaced",
                    AuditLog.target_id == "demo-lecturer",
                )
            ).all()
        )
        assert len(audits) == 2


def test_admin_meeting_crud_uses_lecturer_as_creator_and_exposes_cancelled_status() -> None:
    reset_database()
    with TestClient(app) as admin:
        login_admin(admin)
        created = admin.post("/admin/meetings", json=admin_meeting_payload())
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]
        assert created.json()["createdBy"]["id"] == "demo-lecturer"
        assert [item["email"] for item in created.json()["participants"]] == [
            "dosen02@telkomuniversity.ac.id"
        ]

        changed = admin.put(
            f"/admin/meetings/{meeting_id}",
            json=admin_meeting_payload(
                title="Rapat Setelah Diedit",
                location="Ruang Rapat B",
                participantEmails=["dosen03@telkomuniversity.ac.id"],
            ),
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["title"] == "Rapat Setelah Diedit"
        assert changed.json()["location"] == "Ruang Rapat B"
        assert [item["email"] for item in changed.json()["participants"]] == [
            "dosen03@telkomuniversity.ac.id"
        ]

        cancelled = admin.delete(f"/admin/meetings/{meeting_id}")
        assert cancelled.status_code == 204
        detail = admin.get(f"/meetings/{meeting_id}")
        assert detail.status_code == 200
        assert detail.json()["status"] == "cancelled"
        assert detail.json()["cancelledAt"]
        assert admin.put(
            f"/admin/meetings/{meeting_id}",
            json=admin_meeting_payload(title="Tidak Boleh Berubah"),
        ).status_code == 409

        invalid_creator = admin.post(
            "/admin/meetings",
            json=admin_meeting_payload(creatorId="demo-admin"),
        )
        assert invalid_creator.status_code == 422

        logs = admin.get("/admin/audit-logs", params={"query": "meeting."}).json()
        actions = {row["action"] for row in logs if row["targetId"] == meeting_id}
        assert {"meeting.created", "meeting.updated", "meeting.cancelled"} <= actions
        assert all(
            row["actor"]["id"] == "demo-admin"
            for row in logs
            if row["targetId"] == meeting_id
        )

    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        assert meeting is not None and meeting.cancelled_at is not None
        assert meeting.creator_id == "demo-lecturer"


def test_admin_can_read_but_cannot_mark_meeting_poll_slots_as_itself() -> None:
    reset_database()
    with TestClient(app) as admin:
        login_admin(admin)
        created = admin.post("/admin/meetings", json=admin_meeting_payload())
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]

        grid = admin.get(f"/meetings/{meeting_id}/slots")
        assert grid.status_code == 200, grid.text
        assert grid.json()["participants"][0]["userId"] == "demo-lecturer"

        mark = admin.put(
            f"/meetings/{meeting_id}/slots/me",
            json={"marks": ["2026-09-07_09:00"]},
        )
        assert mark.status_code == 403


def test_admin_revokes_integrations_without_deleting_credentials_and_audits_actor() -> None:
    reset_database()
    with SessionLocal() as db:
        db.add(
            TelegramAccount(
                user_id="demo-lecturer",
                telegram_user_id="700123456",
                chat_id="700123456",
                username="dosen_demo",
            )
        )
        connection = db.scalar(
            select(CalendarConnection).where(CalendarConnection.user_id == "demo-lecturer")
        )
        connection.provider = "google"
        connection.status = "connected"
        connection.connected_at = datetime.utcnow()
        db.add(
            CalendarCredential(
                user_id="demo-lecturer",
                provider="google",
                access_token_encrypted="ciphertext-access",
                refresh_token_encrypted="ciphertext-refresh",
                token_expires_at=datetime.utcnow() + timedelta(hours=1),
                scopes="calendar.freebusy",
                external_email="dosen@gmail.com",
            )
        )
        db.commit()

    with TestClient(app) as admin:
        login_admin(admin)
        before = admin.get("/admin/users/demo-lecturer")
        assert before.json()["telegramLinked"] is True

        assert admin.delete(
            "/admin/users/demo-lecturer/integrations/telegram"
        ).status_code == 204
        assert admin.delete(
            "/admin/users/demo-lecturer/integrations/calendar"
        ).status_code == 204
        assert admin.delete(
            "/admin/users/demo-lecturer/integrations/tidak-ada"
        ).status_code == 404
        assert admin.get("/admin/users/demo-lecturer").json()["telegramLinked"] is False

        logs = admin.get("/admin/audit-logs", params={"query": "integration."})
        assert logs.status_code == 200
        actions = {row["action"] for row in logs.json()}
        assert actions == {
            "integration.telegram.revoked",
            "integration.calendar.revoked",
        }
        assert all(row["actor"]["id"] == "demo-admin" for row in logs.json())

    with SessionLocal() as db:
        telegram = db.scalar(
            select(TelegramAccount).where(TelegramAccount.user_id == "demo-lecturer")
        )
        credential = db.scalar(
            select(CalendarCredential).where(
                CalendarCredential.user_id == "demo-lecturer",
                CalendarCredential.provider == "google",
            )
        )
        connection = db.scalar(
            select(CalendarConnection).where(CalendarConnection.user_id == "demo-lecturer")
        )
        assert telegram is not None and telegram.revoked_at is not None
        assert credential is not None and credential.revoked_at is not None
        assert connection.provider is None
        assert connection.status == "not_connected"
