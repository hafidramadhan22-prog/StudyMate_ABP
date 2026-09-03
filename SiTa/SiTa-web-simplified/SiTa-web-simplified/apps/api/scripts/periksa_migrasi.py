"""Pastikan migrasi Alembic masih menghasilkan skema yang sama dengan model.

Kenapa ini perlu ada. Di SQLite, kolom baru masuk sendiri lewat `_tambal_kolom`, jadi
menambah field di `models.py` langsung jalan di laptop. Di Postgres fungsi itu sengaja
tidak melakukan apa-apa, karena di sana Alembic yang memiliki skema. Akibatnya:

    tambah kolom di models.py, lupa bikin migrasi
      -> di laptop     : jalan, semua uji lulus
      -> di Cloud Run  : setiap baca tabel itu gagal, "column does not exist"

Selisihnya baru terlihat SESUDAH deploy, dan yang mengalaminya dosen, bukan kita.
Skrip ini membangun dua basis data kosong, satu lewat migrasi dan satu lewat model,
lalu membandingkan tabel dan kolomnya.

Jalankan:  python -m scripts.periksa_migrasi
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent


def _skema(berkas: Path) -> set[tuple[str, str]]:
    # Ditutup dengan `closing`, bukan `with sqlite3.connect(...)`. Yang kedua cuma
    # menutup transaksinya dan membiarkan berkasnya terpegang, dan di Windows berkas
    # yang masih terpegang tidak bisa dihapus, jadi direktori sementaranya gagal
    # dibersihkan dan skrip ini mati justru sesudah pekerjaannya selesai.
    with closing(sqlite3.connect(berkas)) as c:
        return {
            (t, k) for t, k in c.execute(
                "select m.name, p.name from sqlite_master m "
                "join pragma_table_info(m.name) p "
                "where m.type='table' and m.name not like 'alembic%'")
        }


def periksa() -> list[str]:
    """Kembalikan daftar selisih. Kosong berarti model dan migrasi masih sejalan."""
    with tempfile.TemporaryDirectory() as d:
        lewat_migrasi = Path(d) / "migrasi.db"
        lewat_model = Path(d) / "model.db"

        # SQLite, bukan Postgres, karena yang diuji isi migrasinya, bukan dialeknya.
        # Model kita sengaja memakai tipe portabel saja (lihat catatan di models.py),
        # jadi tabel dan kolom yang dihasilkan sama di kedua mesin basis data.
        lingkungan = {**os.environ,
                      "DATABASE_URL": f"sqlite:///{lewat_migrasi.as_posix()}"}
        jadi = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=AKAR, env=lingkungan, capture_output=True, text=True)
        if jadi.returncode:
            return [f"alembic upgrade head gagal:\n{jadi.stderr.strip()}"]

        os.environ["DATABASE_URL"] = f"sqlite:///{lewat_model.as_posix()}"
        from sqlalchemy import create_engine

        from app.models import Base
        mesin = create_engine(os.environ["DATABASE_URL"])
        Base.metadata.create_all(mesin)
        mesin.dispose()          # alasan yang sama seperti di `_skema`

        migrasi, model = _skema(lewat_migrasi), _skema(lewat_model)

    beda = []
    for t, k in sorted(model - migrasi):
        beda.append(f"  {t}.{k} ada di models.py tapi TIDAK dibuat migrasi")
    for t, k in sorted(migrasi - model):
        beda.append(f"  {t}.{k} dibuat migrasi tapi TIDAK ada di models.py")
    return beda


if __name__ == "__main__":
    selisih = periksa()
    if selisih:
        print("Model dan migrasi sudah berselisih:")
        print("\n".join(selisih))
        print("\nBikin migrasinya:  python -m alembic revision --autogenerate -m 'apa'")
        raise SystemExit(1)
    print("OK, migrasi Alembic menghasilkan skema yang sama persis dengan models.py")
