import json
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from .models import (
    AuditLog,
    AvailabilityOverride,
    AvailabilityRule,
    CalendarConnection,
    Meeting,
    MeetingParticipant,
    MeetingSlot,
    OutboxEvent,
    TelegramAccount,
    User,
)
from .schemas import AvailabilityToggle, MeetingCreate
from .serializers import meeting_json


def audit(db: Session, actor_id: str | None, action: str, target_type: str, target_id: str | None, **metadata) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            metadata_json=json.dumps(metadata, ensure_ascii=False),
        )
    )


def lecturer_query(db: Session, query: str = "") -> list[User]:
    statement = select(User).where(User.role == "lecturer", User.active.is_(True))
    if query.strip():
        term = f"%{query.strip()}%"
        statement = statement.where(
            or_(User.name.ilike(term), User.email.ilike(term), User.lecturer_code.ilike(term))
        )
    return list(db.scalars(statement.order_by(User.lecturer_code)).all())


def availability_rows(db: Session, query: str = "") -> list[dict]:
    lecturers = lecturer_query(db, query)
    ids = [item.id for item in lecturers]
    rules = list(db.scalars(select(AvailabilityRule).where(AvailabilityRule.user_id.in_(ids))).all()) if ids else []
    overrides = list(db.scalars(select(AvailabilityOverride).where(AvailabilityOverride.user_id.in_(ids))).all()) if ids else []
    rule_map: dict[str, list[str]] = {item.id: [] for item in lecturers}
    override_map: dict[str, dict[str, bool]] = {item.id: {} for item in lecturers}
    updated_map: dict[str, datetime] = {}
    for rule in rules:
        rule_map[rule.user_id].append(f"{rule.weekday}-{rule.hour:02d}")
    for override in overrides:
        key = f"{override.slot_date.isoformat()}_{override.start_time.strftime('%H:%M')}_{override.end_time.strftime('%H:%M')}"
        override_map[override.user_id][key] = override.available
        updated_map[override.user_id] = max(updated_map.get(override.user_id, override.updated_at), override.updated_at)
    return [
        {
            "lecturerId": user.id,
            "lecturerName": user.name,
            "lecturerEmail": user.email,
            "lecturerCode": user.lecturer_code or "---",
            "recurringAvailableSlots": sorted(rule_map[user.id]),
            "slotOverrides": override_map[user.id],
            "updatedAt": updated_map.get(user.id, user.created_at).isoformat(),
        }
        for user in lecturers
    ]


def toggle_availability(db: Session, actor: User, value: AvailabilityToggle) -> list[dict]:
    current = db.scalar(
        select(AvailabilityOverride).where(
            AvailabilityOverride.user_id == actor.id,
            AvailabilityOverride.slot_date == value.date,
            AvailabilityOverride.start_time == value.start_time,
            AvailabilityOverride.end_time == value.end_time,
        )
    )
    if current:
        current.available = not current.available
        current.updated_at = datetime.utcnow()
    else:
        weekday = value.date.isoweekday()
        hours = range(value.start_time.hour, value.end_time.hour)
        recurring = set(
            db.scalars(
                select(AvailabilityRule.hour).where(
                    AvailabilityRule.user_id == actor.id,
                    AvailabilityRule.weekday == weekday,
                )
            ).all()
        )
        currently_available = all(hour in recurring for hour in hours)
        db.add(
            AvailabilityOverride(
                user_id=actor.id,
                slot_date=value.date,
                start_time=value.start_time,
                end_time=value.end_time,
                available=not currently_available,
            )
        )
    audit(db, actor.id, "availability.toggled", "user", actor.id, date=value.date.isoformat())
    db.commit()
    return availability_rows(db)


def meeting_statement():
    return select(Meeting).options(
        selectinload(Meeting.creator),
        selectinload(Meeting.participants).selectinload(MeetingParticipant.user),
    )


def get_meeting(db: Session, meeting_id: str) -> Meeting:
    meeting = db.scalar(meeting_statement().where(Meeting.id == meeting_id))
    if not meeting:
        raise HTTPException(status_code=404, detail="Event tidak ditemukan.")
    return meeting


def can_read_meeting(user: User, meeting: Meeting) -> bool:
    return user.role == "admin" or meeting.creator_id == user.id or any(p.user_id == user.id for p in meeting.participants)


def list_meetings(db: Session, actor: User) -> list[dict]:
    statement = meeting_statement().order_by(Meeting.meeting_date.desc(), Meeting.start_time.desc())
    if actor.role != "admin":
        statement = statement.where(
            or_(
                Meeting.creator_id == actor.id,
                Meeting.participants.any(MeetingParticipant.user_id == actor.id),
            )
        )
    return [meeting_json(item) for item in db.scalars(statement).unique().all()]


def _meeting_participants(db: Session, creator: User, value: MeetingCreate) -> list[User]:
    emails = value.participant_emails or [item.get("email", "") for item in value.participants]
    normalized = {email.strip().lower() for email in emails if email.strip()}
    normalized.discard(creator.email.lower())
    users = list(db.scalars(select(User).where(User.email.in_(normalized), User.role == "lecturer", User.active.is_(True))).all())
    missing = sorted(normalized - {item.email.lower() for item in users})
    if missing:
        raise HTTPException(status_code=422, detail=f"Dosen tidak terdaftar: {', '.join(missing)}")
    if not users:
        raise HTTPException(status_code=422, detail="Pilih minimal satu dosen peserta.")
    return users


def create_meeting_for(db: Session, actor: User, creator: User, value: MeetingCreate) -> dict:
    if creator.role != "lecturer" or not creator.active:
        raise HTTPException(status_code=422, detail="Pembuat event harus akun dosen aktif.")
    users = _meeting_participants(db, creator, value)
    poll = value.date_start is not None
    meeting = Meeting(
        title=value.title.strip(),
        agenda=value.agenda.strip(),
        meeting_date=value.date_start or value.date,
        start_time=value.slot_start_time or value.start_time,
        end_time=value.slot_end_time or value.end_time,
        location=value.location.strip(),
        timezone=value.timezone or "Asia/Jakarta",
        date_start=value.date_start,
        date_end=value.date_end,
        slot_start_time=value.slot_start_time,
        slot_end_time=value.slot_end_time,
        creator_id=creator.id,
        participants=[MeetingParticipant(user_id=user.id) for user in users],
    )
    db.add(meeting)
    db.flush()
    db.add(OutboxEvent(kind="meeting.created", aggregate_id=meeting.id, payload_json=json.dumps({"meetingId": meeting.id})))
    audit(
        db,
        actor.id,
        "meeting.created",
        "meeting",
        meeting.id,
        creatorId=creator.id,
        participantCount=len(users),
        poll=poll,
    )
    db.commit()
    return meeting_json(get_meeting(db, meeting.id))


def create_meeting(db: Session, actor: User, value: MeetingCreate) -> dict:
    if actor.role != "lecturer":
        raise HTTPException(status_code=403, detail="Hanya dosen yang dapat membuat event.")
    return create_meeting_for(db, actor, actor, value)


def respond_meeting(db: Session, actor: User, meeting_id: str, response: str) -> dict:
    meeting = get_meeting(db, meeting_id)
    if meeting.cancelled_at:
        raise HTTPException(status_code=409, detail="Event sudah dibatalkan.")
    participant = next((item for item in meeting.participants if item.user_id == actor.id), None)
    if not participant:
        raise HTTPException(status_code=403, detail="Anda bukan peserta event ini.")
    participant.response = response
    participant.responded_at = datetime.utcnow()
    meeting.updated_at = datetime.utcnow()
    db.add(OutboxEvent(kind="meeting.response_changed", aggregate_id=meeting.id, payload_json=json.dumps({"meetingId": meeting.id, "response": response})))
    audit(db, actor.id, "meeting.responded", "meeting", meeting.id, response=response)
    db.commit()
    return meeting_json(get_meeting(db, meeting.id))


def cancel_meeting(db: Session, actor: User, meeting_id: str) -> dict:
    meeting = get_meeting(db, meeting_id)
    if actor.role != "admin" and meeting.creator_id != actor.id:
        raise HTTPException(status_code=403, detail="Hanya pembuat event atau admin yang dapat membatalkan.")
    if meeting.cancelled_at:
        raise HTTPException(status_code=409, detail="Event sudah dibatalkan.")
    meeting.cancelled_at = datetime.utcnow()
    meeting.updated_at = datetime.utcnow()
    db.add(OutboxEvent(kind="meeting.cancelled", aggregate_id=meeting.id, payload_json=json.dumps({"meetingId": meeting.id})))
    audit(db, actor.id, "meeting.cancelled", "meeting", meeting.id)
    db.commit()
    return meeting_json(get_meeting(db, meeting.id))


def telegram_account_for_user(db: Session, user_id: str) -> TelegramAccount | None:
    return db.scalar(select(TelegramAccount).where(TelegramAccount.user_id == user_id, TelegramAccount.revoked_at.is_(None)))


def ensure_poll_meeting(meeting: Meeting) -> None:
    if meeting.date_start is None or meeting.date_end is None or meeting.slot_start_time is None or meeting.slot_end_time is None:
        raise HTTPException(status_code=422, detail="Event tidak memakai poll ketersediaan.")


def ensure_open_meeting(meeting: Meeting) -> None:
    if meeting.cancelled_at:
        raise HTTPException(status_code=409, detail="Event sudah dibatalkan.")
    if meeting.status == "fixed":
        raise HTTPException(status_code=409, detail="Event sudah dikunci; slot tidak dapat diubah lagi.")


def can_mark_slots(user: User, meeting: Meeting) -> None:
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Admin tidak dapat mengisi availability atas nama dosen.")
    if meeting.creator_id != user.id and not any(p.user_id == user.id for p in meeting.participants):
        raise HTTPException(status_code=403, detail="Anda bukan peserta event ini.")


def _grid_dates(meeting: Meeting) -> list:
    cursor = meeting.date_start
    dates = []
    while cursor <= meeting.date_end:
        dates.append(cursor)
        cursor += timedelta(days=1)
    return dates


def _grid_times(meeting: Meeting) -> list[time]:
    start = meeting.slot_start_time.minute + meeting.slot_start_time.hour * 60
    end = meeting.slot_end_time.minute + meeting.slot_end_time.hour * 60
    return [time(hour=minute // 60, minute=minute % 60) for minute in range(start, end, 30)]


def slot_key(slot_date: date, slot_time: time) -> str:
    return f"{slot_date.isoformat()}_{slot_time.strftime('%H:%M')}"


def meeting_slots_json(db: Session, meeting: Meeting, viewer: User | None = None) -> dict:
    voters = [meeting.creator, *[participant.user for participant in meeting.participants]]
    marks = db.scalars(
        select(MeetingSlot).where(MeetingSlot.meeting_id == meeting.id)
    ).all()
    by_user: dict[str, list[str]] = {item.id: [] for item in voters}
    sources: dict[str, set[str]] = {item.id: set() for item in voters}
    for mark in marks:
        by_user.setdefault(mark.user_id, []).append(slot_key(mark.slot_date, mark.slot_time))
        sources.setdefault(mark.user_id, set()).add(mark.source)
    participants_report = []
    for voter in voters:
        participants_report.append({
            "userId": voter.id,
            "name": voter.name,
            "lecturerCode": voter.lecturer_code,
            "marks": sorted(by_user.get(voter.id, [])),
            "sources": sorted(sources.get(voter.id, set())),
        })
    counts = {}
    for slot_date in _grid_dates(meeting):
        for slot_time in _grid_times(meeting):
            key = slot_key(slot_date, slot_time)
            counts[key] = {
                "available": sum(key in marks_by_voter for marks_by_voter in by_user.values()),
                "of": len(voters),
            }
    payload = {
        "dateStart": meeting.date_start.isoformat(),
        "dateEnd": meeting.date_end.isoformat(),
        "slotStartTime": meeting.slot_start_time.strftime("%H:%M"),
        "slotEndTime": meeting.slot_end_time.strftime("%H:%M"),
        "stepMinutes": 30,
        "timezone": meeting.timezone,
        "participants": participants_report,
        "counts": counts,
    }
    if viewer is not None:
        connection = db.scalar(
            select(CalendarConnection).where(
                CalendarConnection.user_id == viewer.id,
                CalendarConnection.status == "connected",
            )
        )
        payload["importable"] = {
            "connected": connection is not None,
            "provider": connection.provider if connection else None,
        }
    return payload


def get_meeting_slots(db: Session, meeting: Meeting, viewer: User) -> dict:
    ensure_poll_meeting(meeting)
    return meeting_slots_json(db, meeting, viewer)


def put_meeting_slots(db: Session, meeting: Meeting, user: User, marks: list[str]) -> dict:
    ensure_poll_meeting(meeting)
    ensure_open_meeting(meeting)
    valid = set()
    dates = set(_grid_dates(meeting))
    times = set(_grid_times(meeting))
    for mark in marks:
        raw_date, raw_time = mark.split("_", 1)
        parsed_date = date.fromisoformat(raw_date)
        parsed_time = time.fromisoformat(raw_time)
        if parsed_date not in dates or parsed_time not in times:
            raise HTTPException(status_code=422, detail=f"Slot di luar grid poll: {mark}")
        valid.add((parsed_date, parsed_time))
    existing = db.scalars(
        select(MeetingSlot).where(
            MeetingSlot.meeting_id == meeting.id,
            MeetingSlot.user_id == user.id,
        )
    ).all()
    for slot in existing:
        db.delete(slot)
    db.flush()
    for slot_date, slot_time in valid:
        db.add(
            MeetingSlot(
                meeting_id=meeting.id,
                user_id=user.id,
                slot_date=slot_date,
                slot_time=slot_time,
                source="manual",
            )
        )
    meeting.updated_at = datetime.utcnow()
    audit(db, user.id, "meeting.slots.updated", "meeting", meeting.id, markCount=len(valid))
    db.commit()
    return meeting_slots_json(db, meeting, user)


async def import_calendar_slots(db: Session, meeting: Meeting, user: User) -> dict:
    ensure_poll_meeting(meeting)
    ensure_open_meeting(meeting)
    connection = db.scalar(
        select(CalendarConnection).where(
            CalendarConnection.user_id == user.id,
            CalendarConnection.status == "connected",
        )
    )
    if not connection or not connection.provider:
        raise HTTPException(status_code=409, detail="Kalender Anda belum terhubung.")
    zone = ZoneInfo(meeting.timezone)
    time_min = datetime.combine(meeting.date_start, time.min, tzinfo=zone)
    time_max = datetime.combine(meeting.date_end + timedelta(days=1), time.min, tzinfo=zone)
    if connection.provider == "google":
        from .google_calendar import google_free_busy
        busy = await google_free_busy(db, user.id, time_min, time_max)
    elif connection.provider == "microsoft":
        from .microsoft_calendar import microsoft_free_busy
        busy = await microsoft_free_busy(db, user.id, time_min, time_max)
    else:
        raise HTTPException(status_code=409, detail="Provider kalender Anda tidak didukung.")

    busy_ranges = []
    for interval in busy:
        start = datetime.fromisoformat(interval["start"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(interval["end"].replace("Z", "+00:00"))
        if start.tzinfo is None:
            start = start.replace(tzinfo=ZoneInfo("UTC"))
        if end.tzinfo is None:
            end = end.replace(tzinfo=ZoneInfo("UTC"))
        busy_ranges.append((start, end))

    free_slots = set()
    for slot_date in _grid_dates(meeting):
        for slot_time in _grid_times(meeting):
            start = datetime.combine(slot_date, slot_time, tzinfo=zone)
            end = start + timedelta(minutes=30)
            busy_overlap = any(
                b_start < end and b_end > start for b_start, b_end in busy_ranges
            )
            if not busy_overlap:
                free_slots.add((slot_date, slot_time))

    existing = db.scalars(
        select(MeetingSlot).where(
            MeetingSlot.meeting_id == meeting.id,
            MeetingSlot.user_id == user.id,
        )
    ).all()
    for slot in existing:
        db.delete(slot)
    db.flush()
    for slot_date, slot_time in free_slots:
        db.add(
            MeetingSlot(
                meeting_id=meeting.id,
                user_id=user.id,
                slot_date=slot_date,
                slot_time=slot_time,
                source="calendar",
            )
        )
    meeting.updated_at = datetime.utcnow()
    audit(db, user.id, "meeting.slots.imported", "meeting", meeting.id, provider=connection.provider, markCount=len(free_slots))
    db.commit()
    return meeting_slots_json(db, meeting, user)


def finalize_meeting(db: Session, actor: User, meeting_id: str, slots: list[str]) -> dict:
    meeting = get_meeting(db, meeting_id)
    if actor.role != "admin" and meeting.creator_id != actor.id:
        raise HTTPException(status_code=403, detail="Hanya pembuat event yang dapat mengunci.")
    if meeting.cancelled_at:
        raise HTTPException(status_code=409, detail="Event sudah dibatalkan.")
    if meeting.status == "fixed":
        raise HTTPException(status_code=409, detail="Event sudah dikunci.")
    ensure_poll_meeting(meeting)
    grid_dates = set(_grid_dates(meeting))
    grid_times = set(_grid_times(meeting))
    parsed: set[tuple[date, time]] = set()
    for raw in slots:
        slot_date = date.fromisoformat(raw[:10])
        slot_time = time.fromisoformat(raw[11:])
        if slot_date not in grid_dates or slot_time not in grid_times:
            raise HTTPException(status_code=422, detail="Slot final di luar grid poll.")
        parsed.add((slot_date, slot_time))
    dates = {item[0] for item in parsed}
    if len(dates) != 1:
        raise HTTPException(status_code=422, detail="Slot final harus berada pada satu tanggal yang sama.")
    slot_date = dates.pop()
    times_sorted = sorted(item[1] for item in parsed)
    start = times_sorted[0]
    end = times_sorted[-1]
    step = timedelta(minutes=30)
    expected: set[tuple[date, time]] = set()
    cursor = start
    while True:
        expected.add((slot_date, cursor))
        if cursor == end:
            break
        cursor = (datetime.combine(date.min, cursor) + step).time()
    if parsed != expected:
        raise HTTPException(status_code=422, detail="Slot final harus berupa blok waktu berurutan tanpa celah.")
    slot_end = (datetime.combine(slot_date, end) + step).time()
    meeting.status = "fixed"
    meeting.fixed_at = datetime.utcnow()
    meeting.meeting_date = slot_date
    meeting.start_time = start
    meeting.end_time = slot_end
    meeting.updated_at = datetime.utcnow()
    db.add(
        OutboxEvent(
            kind="calendar.meeting.fixed",
            aggregate_id=meeting.id,
            payload_json=json.dumps({"meetingId": meeting.id, "date": slot_date.isoformat(), "start": start.strftime("%H:%M"), "end": slot_end.strftime("%H:%M")}),
        )
    )
    audit(db, actor.id, "meeting.finalized", "meeting", meeting.id, date=slot_date.isoformat(), start=start.strftime("%H:%M"), end=slot_end.strftime("%H:%M"), slotCount=len(slots))
    db.commit()
    return meeting_json(get_meeting(db, meeting.id))
