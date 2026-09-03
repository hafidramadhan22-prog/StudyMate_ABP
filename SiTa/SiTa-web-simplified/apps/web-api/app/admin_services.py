from __future__ import annotations

import json
from datetime import date, datetime, time

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from .models import (
    AuditLog,
    AvailabilityOverride,
    AvailabilityRule,
    CalendarConnection,
    CalendarCredential,
    Meeting,
    MeetingParticipant,
    OutboxEvent,
    SessionToken,
    TelegramAccount,
    User,
)
from .schemas import AdminAvailabilityReplace, AdminMeetingWrite, UserCreate, UserUpdate
from .serializers import managed_user_json, meeting_json
from .services import (
    _meeting_participants,
    audit,
    create_meeting_for,
    get_meeting,
    telegram_account_for_user,
)


def _user_or_404(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    return user


def _unique_user_fields(
    db: Session,
    *,
    email: str,
    lecturer_code: str | None,
    excluding_id: str | None = None,
) -> None:
    statement = select(User).where(func.lower(User.email) == email.lower())
    if excluding_id:
        statement = statement.where(User.id != excluding_id)
    if db.scalar(statement):
        raise HTTPException(status_code=409, detail="Email sudah dipakai akun lain.")
    if lecturer_code:
        statement = select(User).where(User.lecturer_code == lecturer_code)
        if excluding_id:
            statement = statement.where(User.id != excluding_id)
        if db.scalar(statement):
            raise HTTPException(status_code=409, detail="Kode dosen sudah dipakai akun lain.")


def _protect_last_admin(db: Session, user: User, *, next_role: str, next_active: bool) -> None:
    loses_admin_access = user.role == "admin" and user.active and (next_role != "admin" or not next_active)
    if not loses_admin_access:
        return
    other_admins = db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.role == "admin", User.active.is_(True), User.id != user.id)
    ) or 0
    if other_admins == 0:
        raise HTTPException(status_code=409, detail="Minimal satu akun admin aktif harus tetap tersedia.")


def create_user(db: Session, admin: User, value: UserCreate) -> dict:
    _unique_user_fields(db, email=value.email, lecturer_code=value.lecturer_code)
    user = User(
        name=value.name.strip(),
        email=value.email,
        role=value.role,
        lecturer_code=value.lecturer_code,
        faculty=value.faculty.strip() if value.faculty else None,
        study_program=value.study_program.strip() if value.study_program else None,
        active=value.active,
    )
    db.add(user)
    db.flush()
    audit(db, admin.id, "user.created", "user", user.id, role=user.role, lecturerCode=user.lecturer_code)
    db.commit()
    return managed_user_json(user)


def update_user(db: Session, admin: User, user_id: str, value: UserUpdate) -> dict:
    user = _user_or_404(db, user_id)
    next_role = value.role if "role" in value.model_fields_set else user.role
    next_active = value.active if "active" in value.model_fields_set else user.active
    next_code = value.lecturer_code if "lecturer_code" in value.model_fields_set else user.lecturer_code
    next_email = value.email if "email" in value.model_fields_set else user.email

    if next_role == "lecturer" and not next_code:
        raise HTTPException(status_code=422, detail="Akun dosen wajib mempunyai kode dosen.")
    if next_role == "admin" and next_code:
        raise HTTPException(status_code=422, detail="Akun admin tidak memakai kode dosen.")
    if user.id == admin.id and not next_active:
        raise HTTPException(status_code=409, detail="Admin tidak dapat menonaktifkan akunnya sendiri.")
    if user.id == admin.id and next_role != "admin":
        raise HTTPException(status_code=409, detail="Admin tidak dapat menurunkan perannya sendiri.")
    _protect_last_admin(db, user, next_role=next_role, next_active=next_active)
    _unique_user_fields(db, email=next_email, lecturer_code=next_code, excluding_id=user.id)

    before = {
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "lecturerCode": user.lecturer_code,
        "faculty": user.faculty,
        "studyProgram": user.study_program,
        "active": user.active,
    }
    for field in ("name", "email", "role", "faculty", "study_program", "active"):
        if field in value.model_fields_set:
            new_value = getattr(value, field)
            if isinstance(new_value, str):
                new_value = new_value.strip()
            setattr(user, field, new_value)
    if "lecturer_code" in value.model_fields_set:
        user.lecturer_code = value.lecturer_code
    user.updated_at = datetime.utcnow()
    if not user.active:
        now = datetime.utcnow()
        for session in db.scalars(
            select(SessionToken).where(SessionToken.user_id == user.id, SessionToken.revoked_at.is_(None))
        ).all():
            session.revoked_at = now
    audit(db, admin.id, "user.updated", "user", user.id, before=before)
    db.commit()
    return managed_user_json(user, telegram_account_for_user(db, user.id) is not None)


def archive_user(db: Session, admin: User, user_id: str) -> None:
    user = _user_or_404(db, user_id)
    if user.id == admin.id:
        raise HTTPException(status_code=409, detail="Admin tidak dapat menghapus akunnya sendiri.")
    _protect_last_admin(db, user, next_role=user.role, next_active=False)
    user.active = False
    user.updated_at = datetime.utcnow()
    now = datetime.utcnow()
    for session in db.scalars(
        select(SessionToken).where(SessionToken.user_id == user.id, SessionToken.revoked_at.is_(None))
    ).all():
        session.revoked_at = now
    audit(db, admin.id, "user.deactivated", "user", user.id)
    db.commit()


def restore_user(db: Session, admin: User, user_id: str) -> dict:
    user = _user_or_404(db, user_id)
    user.active = True
    user.updated_at = datetime.utcnow()
    audit(db, admin.id, "user.reactivated", "user", user.id)
    db.commit()
    return managed_user_json(user, telegram_account_for_user(db, user.id) is not None)


def replace_availability(
    db: Session,
    admin: User,
    user_id: str,
    value: AdminAvailabilityReplace,
) -> dict:
    user = _user_or_404(db, user_id)
    if user.role != "lecturer":
        raise HTTPException(status_code=422, detail="Availability hanya tersedia untuk akun dosen.")
    db.execute(delete(AvailabilityRule).where(AvailabilityRule.user_id == user.id))
    db.execute(delete(AvailabilityOverride).where(AvailabilityOverride.user_id == user.id))
    for raw in value.recurring_available_slots:
        weekday, hour = raw.split("-", 1)
        db.add(AvailabilityRule(user_id=user.id, weekday=int(weekday), hour=int(hour)))
    for raw, available in value.slot_overrides.items():
        raw_date, raw_start, raw_end = raw.split("_", 2)
        start = time.fromisoformat(raw_start)
        end = time.fromisoformat(raw_end)
        if end <= start:
            raise HTTPException(status_code=422, detail=f"Jam override harus berurutan: {raw}")
        db.add(
            AvailabilityOverride(
                user_id=user.id,
                slot_date=date.fromisoformat(raw_date),
                start_time=start,
                end_time=end,
                available=available,
            )
        )
    audit(
        db,
        admin.id,
        "availability.replaced",
        "user",
        user.id,
        recurringCount=len(value.recurring_available_slots),
        overrideCount=len(value.slot_overrides),
    )
    db.commit()
    return {
        "lecturerId": user.id,
        "recurringAvailableSlots": sorted(value.recurring_available_slots),
        "slotOverrides": value.slot_overrides,
    }


def clear_availability(db: Session, admin: User, user_id: str) -> None:
    replace_availability(db, admin, user_id, AdminAvailabilityReplace())


def revoke_integration(db: Session, admin: User, user_id: str, integration: str) -> None:
    user = _user_or_404(db, user_id)
    now = datetime.utcnow()
    if integration == "telegram":
        account = db.scalar(
            select(TelegramAccount).where(
                TelegramAccount.user_id == user.id,
                TelegramAccount.revoked_at.is_(None),
            )
        )
        if account:
            account.revoked_at = now
    elif integration == "calendar":
        for credential in db.scalars(
            select(CalendarCredential).where(
                CalendarCredential.user_id == user.id,
                CalendarCredential.revoked_at.is_(None),
            )
        ).all():
            credential.revoked_at = now
        connection = db.scalar(select(CalendarConnection).where(CalendarConnection.user_id == user.id))
        if connection:
            connection.provider = None
            connection.status = "not_connected"
            connection.connected_at = None
            connection.last_synced_at = None
    else:
        raise HTTPException(status_code=404, detail="Integrasi tidak dikenal.")
    audit(db, admin.id, f"integration.{integration}.revoked", "user", user.id)
    db.commit()


def create_meeting_as_admin(db: Session, admin: User, value: AdminMeetingWrite) -> dict:
    creator = _user_or_404(db, value.creator_id)
    return create_meeting_for(db, admin, creator, value)


def update_meeting_as_admin(
    db: Session,
    admin: User,
    meeting_id: str,
    value: AdminMeetingWrite,
) -> dict:
    meeting = get_meeting(db, meeting_id)
    if meeting.cancelled_at:
        raise HTTPException(status_code=409, detail="Event yang sudah dibatalkan tidak dapat diubah.")
    if meeting.status == "fixed":
        raise HTTPException(status_code=409, detail="Event yang sudah dikunci tidak dapat diubah.")
    creator = _user_or_404(db, value.creator_id)
    if creator.role != "lecturer" or not creator.active:
        raise HTTPException(status_code=422, detail="Pembuat event harus akun dosen aktif.")
    participants = _meeting_participants(db, creator, value)
    meeting.title = value.title.strip()
    meeting.agenda = value.agenda.strip()
    meeting.meeting_date = value.date_start or value.date
    meeting.start_time = value.slot_start_time or value.start_time
    meeting.end_time = value.slot_end_time or value.end_time
    meeting.location = value.location.strip()
    meeting.timezone = value.timezone or "Asia/Jakarta"
    meeting.date_start = value.date_start
    meeting.date_end = value.date_end
    meeting.slot_start_time = value.slot_start_time
    meeting.slot_end_time = value.slot_end_time
    meeting.creator_id = creator.id
    meeting.participants.clear()
    meeting.slots.clear()
    db.flush()
    meeting.participants.extend(MeetingParticipant(user_id=user.id) for user in participants)
    meeting.updated_at = datetime.utcnow()
    db.add(
        OutboxEvent(
            kind="meeting.updated",
            aggregate_id=meeting.id,
            payload_json=json.dumps({"meetingId": meeting.id}),
        )
    )
    audit(db, admin.id, "meeting.updated", "meeting", meeting.id, creatorId=creator.id)
    db.commit()
    return meeting_json(get_meeting(db, meeting.id))


def audit_log_rows(db: Session, limit: int = 100, query: str = "") -> list[dict]:
    statement = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if query.strip():
        term = f"%{query.strip()}%"
        statement = statement.where(
            or_(
                AuditLog.action.ilike(term),
                AuditLog.target_type.ilike(term),
                AuditLog.target_id.ilike(term),
            )
        )
    rows = list(db.scalars(statement).all())
    actor_ids = {row.actor_id for row in rows if row.actor_id}
    actors = {
        user.id: user
        for user in db.scalars(select(User).where(User.id.in_(actor_ids))).all()
    } if actor_ids else {}
    result = []
    for row in rows:
        try:
            metadata = json.loads(row.metadata_json or "{}")
        except json.JSONDecodeError:
            metadata = {}
        actor = actors.get(row.actor_id)
        result.append(
            {
                "id": row.id,
                "action": row.action,
                "targetType": row.target_type,
                "targetId": row.target_id,
                "metadata": metadata,
                "createdAt": row.created_at.isoformat(),
                "actor": (
                    {"id": actor.id, "name": actor.name, "email": actor.email}
                    if actor
                    else None
                ),
            }
        )
    return result
