from __future__ import annotations

import hashlib
import json
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditLog, DirectorySyncState, LecturerDirectoryEntry, User
from .schemas import LecturerDirectorySnapshot


def snapshot_digest(snapshot: LecturerDirectorySnapshot) -> str:
    canonical = json.dumps(
        [
            {"active": item.active, "code": item.code, "name": item.name.strip()}
            for item in sorted(snapshot.lecturers, key=lambda row: row.code)
        ],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def apply_snapshot(db: Session, snapshot: LecturerDirectorySnapshot) -> dict:
    if snapshot_digest(snapshot) != snapshot.snapshot_id:
        raise HTTPException(status_code=422, detail="snapshotId direktori tidak cocok dengan isinya.")

    state = db.get(DirectorySyncState, "sita")
    if state and state.snapshot_id == snapshot.snapshot_id:
        return {
            "status": "unchanged",
            "snapshotId": state.snapshot_id,
            "recordCount": state.record_count,
            "created": 0,
            "updated": 0,
            "matchedAccounts": 0,
            "syncedAt": state.synced_at.isoformat(),
        }

    now = datetime.utcnow()
    existing = {
        item.code: item
        for item in db.scalars(select(LecturerDirectoryEntry)).all()
    }
    users = {
        item.lecturer_code: item
        for item in db.scalars(
            select(User).where(User.role == "lecturer", User.lecturer_code.is_not(None))
        ).all()
    }
    created = 0
    updated = 0
    matched = 0

    for source in snapshot.lecturers:
        row = existing.get(source.code)
        if row is None:
            row = LecturerDirectoryEntry(
                code=source.code,
                name=source.name.strip(),
                source_active=source.active,
                snapshot_id=snapshot.snapshot_id,
                synced_at=now,
            )
            db.add(row)
            created += 1
        else:
            changed = row.name != source.name.strip() or row.source_active != source.active
            row.name = source.name.strip()
            row.source_active = source.active
            row.snapshot_id = snapshot.snapshot_id
            row.synced_at = now
            updated += int(changed)

        account = users.get(source.code)
        if account:
            matched += 1
            account.name = source.name.strip()
            account.updated_at = now

    if state is None:
        state = DirectorySyncState(source="sita")
        db.add(state)
    state.schema_version = snapshot.schema_version
    state.snapshot_id = snapshot.snapshot_id
    state.record_count = len(snapshot.lecturers)
    state.synced_at = now
    db.add(
        AuditLog(
            actor_id=None,
            action="directory.synced",
            target_type="lecturer_directory",
            target_id=snapshot.snapshot_id,
            metadata_json=json.dumps(
                {
                    "created": created,
                    "updated": updated,
                    "matchedAccounts": matched,
                    "recordCount": len(snapshot.lecturers),
                },
                ensure_ascii=False,
            ),
        )
    )
    db.commit()
    return {
        "status": "synced",
        "snapshotId": snapshot.snapshot_id,
        "recordCount": len(snapshot.lecturers),
        "created": created,
        "updated": updated,
        "matchedAccounts": matched,
        "syncedAt": now.isoformat(),
    }


def directory_rows(db: Session, include_inactive: bool = False, include_accounts: bool = False) -> list[dict]:
    statement = select(LecturerDirectoryEntry)
    if not include_inactive:
        statement = statement.where(LecturerDirectoryEntry.source_active.is_(True))
    entries = list(db.scalars(statement.order_by(LecturerDirectoryEntry.code)).all())
    accounts = {}
    if include_accounts:
        accounts = {
            item.lecturer_code: item
            for item in db.scalars(
                select(User).where(User.role == "lecturer", User.lecturer_code.is_not(None))
            ).all()
        }
    return [
        {
            "code": item.code,
            "name": item.name,
            "active": item.source_active,
            "syncedAt": item.synced_at.isoformat(),
            **(
                {
                    "account": (
                        {
                            "id": accounts[item.code].id,
                            "email": accounts[item.code].email,
                            "active": accounts[item.code].active,
                        }
                        if item.code in accounts
                        else None
                    )
                }
                if include_accounts
                else {}
            ),
        }
        for item in entries
    ]


def directory_status(db: Session) -> dict:
    state = db.get(DirectorySyncState, "sita")
    if not state:
        return {"status": "not_synced", "recordCount": 0}
    return {
        "status": "synced",
        "schemaVersion": state.schema_version,
        "snapshotId": state.snapshot_id,
        "recordCount": state.record_count,
        "syncedAt": state.synced_at.isoformat(),
    }
