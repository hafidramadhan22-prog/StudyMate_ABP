from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import AvailabilityRule, CalendarConnection, CalendarCredential, User


FACULTY = "Fakultas Informatika"
PROGRAMS = ["S1 Informatika", "S1 Teknologi Informasi", "S1 Rekayasa Perangkat Lunak"]
CODES = ["DMD", "DSA", "DSB", "DSC", "DSD", "DSE", "DSF", "DSG", "DSH", "DSI", "DSJ", "DSK", "DSL", "DSM", "DSN", "DSO", "DSP", "DSQ", "DSR", "DSS"]


def demo_users() -> list[User]:
    lecturers: list[User] = []
    for index, code in enumerate(CODES):
        number = index + 1
        if index == 0:
            user_id, name, email = "demo-lecturer", "Dosen Demo", "dosen.demo@telkomuniversity.ac.id"
        else:
            shown = index + 1
            user_id, name, email = f"lecturer-{shown:02d}", f"Dosen {shown:02d}", f"dosen{shown:02d}@telkomuniversity.ac.id"
        lecturers.append(
            User(
                id=user_id,
                name=name,
                email=email,
                role="lecturer",
                lecturer_code=code,
                faculty=FACULTY,
                study_program=PROGRAMS[(number - 1) % len(PROGRAMS)],
            )
        )
    return lecturers + [User(id="demo-admin", name="Admin Demo", email="admin.demo@telkomuniversity.ac.id", role="admin", faculty=FACULTY)]


def seed_database(db: Session) -> None:
    if (db.scalar(select(func.count()).select_from(User)) or 0) > 0:
        credential_users = {
            item.user_id
            for item in db.scalars(
                select(CalendarCredential).where(CalendarCredential.revoked_at.is_(None))
            ).all()
        }
        for connection in db.scalars(select(CalendarConnection)).all():
            if connection.user_id not in credential_users:
                connection.provider = None
                connection.status = "not_connected"
                connection.connected_at = None
                connection.last_synced_at = None
        db.commit()
        return
    # Demo identities are convenient locally and in the automated test suite, but
    # must never become an implicit production bootstrap. Production admins are
    # provisioned explicitly before the service is exposed.
    if not settings.allow_demo_login or settings.environment.lower() not in {"development", "test"}:
        return
    users = demo_users()
    db.add_all(users)
    db.flush()
    for index, user in enumerate(users[:-1]):
        for weekday in range(1, 6):
            for hour in range(8, 17):
                if (index * 5 + weekday * 3 + hour * 2) % 10 < 6:
                    db.add(AvailabilityRule(user_id=user.id, weekday=weekday, hour=hour))
        db.add(
            CalendarConnection(
                user_id=user.id,
                provider=None,
                status="not_connected",
            )
        )
    db.commit()
