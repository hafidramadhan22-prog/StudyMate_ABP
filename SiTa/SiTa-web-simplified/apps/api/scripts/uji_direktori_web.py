"""Uji kontrak snapshot direktori tanpa jaringan dan tanpa basis data sungguhan.

Jalankan dari ``apps/api``:

    python -m scripts.uji_direktori_web

Uji ini sengaja memastikan bahwa data jadwal, availability, Telegram, email, KK,
JFA, dan nomor telepon tidak dapat ikut keluar dari aplikasi sidang.
"""
from __future__ import annotations

from app import direktori_web
from app.db import SessionLocal, init_db, pakai_db_uji
from app.models import AuditLog, Dosen


def main() -> int:
    lokasi = pakai_db_uji("direktori-web")
    init_db()
    with SessionLocal() as db:
        db.add_all(
            [
                Dosen(
                    kode="ABC",
                    nama="  Dosen Aktif  ",
                    email="rahasia@example.ac.id",
                    hp="08123456789",
                    kk="DSIS",
                    jfa="Lektor",
                    aktif=True,
                    telegram_id=8_123_456_789,
                ),
                Dosen(kode="XYZ", nama="Dosen Nonaktif", aktif=False),
            ]
        )
        db.commit()

    snapshot = direktori_web.buat_snapshot()
    assert snapshot["schemaVersion"] == 1
    assert snapshot["lecturers"] == [
        {"code": "ABC", "name": "Dosen Aktif", "active": True},
        {"code": "XYZ", "name": "Dosen Nonaktif", "active": False},
    ]
    assert len(snapshot["snapshotId"]) == 64
    assert direktori_web._digest(list(reversed(snapshot["lecturers"]))) == snapshot["snapshotId"]
    serialized = str(snapshot).lower()
    for forbidden in ("email", "telegram", "availability", "jadwal", "schedule", "hp", "kk", "jfa"):
        assert forbidden not in serialized

    sent: list[dict] = []

    def fake_send(payload: dict) -> dict:
        sent.append(payload)
        return {
            "status": "synced",
            "snapshotId": payload["snapshotId"],
            "recordCount": len(payload["lecturers"]),
        }

    original = direktori_web._kirim
    direktori_web._kirim = fake_send
    try:
        result = direktori_web.sinkronkan()
    finally:
        direktori_web._kirim = original

    assert result["recordCount"] == 2
    assert sent == [snapshot]
    with SessionLocal() as db:
        audit = db.query(AuditLog).filter_by(aksi="sinkron_direktori_web").one()
        assert audit.detail["berhasil"] is True
        assert audit.detail["jumlah"] == 2

    print(f"LULUS: 2 dosen, kontrak 3 field, audit tercatat. DB uji: {lokasi}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
