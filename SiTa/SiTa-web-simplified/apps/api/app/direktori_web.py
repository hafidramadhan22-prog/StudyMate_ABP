"""Kirim snapshot daftar dosen SiTa ke Web Scheduling.

Hanya tiga field yang keluar: kode, nama, dan status aktif. Availability, jadwal
sidang, Telegram ID, nomor telepon, KK, JFA, dan status kepegawaian tidak pernah
menjadi bagian kontrak ini. Pengiriman terpisah dari impor supaya web yang sedang
mati tidak dapat menggagalkan proses penjadwalan sidang.
"""
from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request

from sqlalchemy import select

from .config import WEB_API_TOKEN, WEB_API_URL, web_siap
from .db import SessionLocal, init_db
from .models import AuditLog, Dosen

JALUR = "/integrations/sita/lecturer-directory"
BATAS_DETIK = 15


def _digest(lecturers: list[dict]) -> str:
    canonical = json.dumps(
        sorted(lecturers, key=lambda row: row["code"]),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def buat_snapshot() -> dict:
    init_db()
    with SessionLocal() as db:
        lecturers = [
            {"code": row.kode, "name": row.nama.strip(), "active": bool(row.aktif)}
            for row in db.scalars(select(Dosen).order_by(Dosen.kode)).all()
        ]
    return {
        "schemaVersion": 1,
        "snapshotId": _digest(lecturers),
        "lecturers": lecturers,
    }


def _kirim(snapshot: dict) -> dict:
    if not web_siap():
        raise RuntimeError("WEB_API_URL dan WEB_API_TOKEN wajib diisi untuk sinkronisasi direktori.")
    request = urllib.request.Request(
        WEB_API_URL + JALUR,
        data=json.dumps(snapshot, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-SiTa-Token": WEB_API_TOKEN},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(request, timeout=BATAS_DETIK) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        try:
            payload = json.loads(error.read() or b"{}")
            message = payload.get("error", {}).get("message") or payload.get("detail")
        except Exception:
            message = None
        raise RuntimeError(message or f"Web menolak snapshot direktori (HTTP {error.code}).") from error
    except Exception as error:
        raise RuntimeError(f"Web Scheduling tidak dapat dihubungi ({type(error).__name__}).") from error


def sinkronkan() -> dict:
    snapshot = buat_snapshot()
    try:
        result = _kirim(snapshot)
        ok, detail = True, result
    except Exception as error:
        ok, detail = False, {"error": str(error)}
    with SessionLocal() as db:
        db.add(
            AuditLog(
                aktor="sistem:direktori-web",
                aksi="sinkron_direktori_web",
                detail={
                    "berhasil": ok,
                    "snapshot_id": snapshot["snapshotId"],
                    "jumlah": len(snapshot["lecturers"]),
                    **detail,
                },
            )
        )
        db.commit()
    if not ok:
        raise RuntimeError(detail["error"])
    return result


if __name__ == "__main__":
    result = sinkronkan()
    print(json.dumps(result, ensure_ascii=False, indent=2))
