"""Engine, session, and schema bootstrap. DATABASE_URL from env (see .env.example).

SQLite by default so development needs no Docker. Postgres later is a URL change only:
the models use portable types on purpose (see models.py). Alembic comes back at deploy
time, since right now there is no data anywhere that a migration would protect.
"""
from __future__ import annotations

import os
import re
from datetime import time

from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import sessionmaker

from .config import DATABASE_URL, REPO_ROOT
from .models import Base, Sesi

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

def _wal_aman() -> bool:
    """Apakah SQLite yang terpasang bebas dari bug WAL-reset yang merusak berkas.

    Versi yang sudah ditambal: 3.44.6, 3.50.7, dan 3.51.3 ke atas. Yang di antaranya
    rentan, termasuk 3.45.x dan 3.46.x yang dibawa Python di laptop dan di VM.
    """
    import sqlite3
    v = tuple(int(x) for x in sqlite3.sqlite_version.split("."))
    return v >= (3, 51, 3) or (3, 50, 7) <= v < (3, 51, 0) or (3, 44, 6) <= v < (3, 45, 0)


_WAL_AMAN = _wal_aman()

# SQLite ignores foreign keys unless asked. Without this a bad lecturer code slips in
# silently and only surfaces at solve time, which is the worst place to find it.
if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _fk_on(conn, _record):
        conn.execute("PRAGMA foreign_keys=ON")
        # Kalau harus antre, tunggu 5 detik lalu menyerah dengan pesan jelas, bukan
        # langsung "database is locked" pada bentrokan pertama.
        conn.execute("PRAGMA busy_timeout=5000")
        # Dua bot menulis ke satu berkas: bot dosen dan bot admin jalan sebagai dua
        # proses terpisah, dan tiap bot dosen punya empat antrean berutas sendiri.
        # Bawaan SQLite mode DELETE, dan di mode itu satu penulis mengunci SELURUH
        # berkas sampai pembaca ikut kena. WAL membiarkan pembaca jalan terus.
        #
        # TAPI HANYA KALAU RUNTIME-NYA AMAN. SQLite di bawah 3.50.7 punya bug
        # WAL-reset yang MERUSAK basis data, https://sqlite.org/wal.html#walresetbug.
        # Laptop Iqbal membawa 3.45.3 dan VM membawa 3.46.1, keduanya di dalam
        # rentang itu, jadi WAL di sana menukar satu masalah kecepatan dengan satu
        # masalah kehilangan data. Ketahuan 19 Agustus dari peringatan Hermes yang
        # menolak WAL untuk state.db-nya sendiri dengan alasan yang sama.
        #
        # Mode DELETE lebih lambat, bukan salah. Yang hilang cuma pembaca yang bisa
        # jalan bersamaan, dan `busy_timeout` di atas sudah menutupi akibatnya.
        # DELETE ditulis aktif, bukan sekadar WAL tidak dinyalakan. Mode jurnal
        # tersimpan DI DALAM berkasnya: basis data yang sempat dijadikan WAL tetap
        # WAL selamanya sampai ada yang mengembalikannya. `sita.db` di laptop sudah
        # sempat begitu selama sehari.
        #
        # Dibaca dulu, dan kegagalannya ditelan. Keluar dari WAL menuntut akses
        # eksklusif ke berkas, jadi sambungan KEDUA dari kolam yang sama pasti gagal
        # selagi yang pertama memegangnya. Menjadikan itu galat berarti bot menolak
        # start karena sesuatu yang akan berhasil sendiri di start berikutnya.
        inginkan = "wal" if _WAL_AMAN else "delete"
        if (conn.execute("PRAGMA journal_mode").fetchone() or [""])[0].lower() != inginkan:
            try:
                conn.execute(f"PRAGMA journal_mode={inginkan}")
            except Exception:
                pass  # dipegang sambungan lain; start berikutnya yang mengubahnya


# Seeded from alur-jadwal.md section 6. Session 3 WAS disputed (TANYA-7), settled
# 31 July at 13.00-14.30 following the source file. They still live in a table,
# because a settled value is not a permanent one.
SESI_DEFAULT = [(1, time(8, 0), time(9, 30)), (2, time(10, 0), time(11, 30)),
                (3, time(13, 0), time(14, 30)), (4, time(15, 0), time(16, 30))]


def pakai_db_uji(nama: str = "uji") -> str:
    """Point every session at a throwaway database. Call this FIRST in a self-test.

    The self-tests used to run against the same file the admin bot reads, and it cost
    real data twice: two fixture lecturers stayed behind and made the bot report 15
    lecturers where the import reported 13, and the importer's own test wipes every
    Periode row, which took the collected availability answers with it.

    Rebinding the existing sessionmaker rather than creating a new one is what makes
    this work at all: every module already holds a reference to this same SessionLocal
    object, so reconfiguring it here reaches all of them without touching their imports.
    """
    global engine
    # One folder, not thirty-three loose files in the repo root. Each self-test names its
    # own database and never deletes it afterwards, which is deliberate: when a test
    # fails, the database it failed on is the first thing worth opening. What was not
    # deliberate is where they landed. Tests whose names no longer exist anywhere had
    # left their databases sitting beside the source files for weeks.
    # DATABASE_URL_UJI menjalankan uji yang sama di Postgres, dan itu bukan kemewahan.
    #
    # Sebelum ini fungsi ini memaksa SQLite tanpa melihat lingkungan sama sekali, jadi
    # `uji_alur` yang dijalankan di VM dengan DATABASE_URL menunjuk Cloud SQL tetap
    # menguji SQLite, dan lulus. Keluarannya meyakinkan dan buktinya nol. Padahal seluruh
    # alur delapan tahap belum pernah sekali pun dijalankan di mesin basis data yang
    # dipakai produksi, dan SQLite memaafkan banyak hal yang Postgres tolak.
    #
    # Variabelnya sengaja BUKAN `DATABASE_URL`. Uji ini menghapus seluruh tabel lebih
    # dulu, dan memakai variabel yang sama dengan basis data sungguhan berarti satu
    # perintah salah ketik menghapus data periode berjalan.
    uji = os.environ.get("DATABASE_URL_UJI")
    if uji:
        # Penjaga, bukan formalitas. Menolak apa pun yang nama basis datanya tidak
        # berakhiran `_uji`, karena baris berikutnya menghapus SEMUA tabel di sana.
        akhir = uji.split("/")[-1].split("?")[0]
        if not akhir.endswith("_uji"):
            raise SystemExit(
                f"DATABASE_URL_UJI menunjuk basis data '{akhir}', dan namanya tidak "
                "berakhiran _uji.\nDitolak, karena langkah berikutnya menghapus seluruh "
                "tabel di sana.")
        engine = create_engine(uji, future=True)
        Base.metadata.drop_all(engine)      # tiap jalan mulai dari nol, atau bukan uji
        Base.metadata.create_all(engine)
        SessionLocal.configure(bind=engine)
        return re.sub(r"://([^:]+):[^@]*@", r"://\1:***@", uji)

    folder = REPO_ROOT / ".uji"
    folder.mkdir(exist_ok=True)
    berkas = folder / f"sita-{nama}.db"
    if berkas.exists():
        berkas.unlink()          # every run starts from nothing, or it is not a test
    engine = create_engine(f"sqlite:///{berkas}", future=True)

    @event.listens_for(engine, "connect")
    def _fk_on_uji(conn, _record):
        conn.execute("PRAGMA foreign_keys=ON")

    SessionLocal.configure(bind=engine)
    return str(berkas)


def _tambal_kolom() -> list[str]:
    """Add columns the models have and the existing SQLite file does not.

    `create_all` creates missing TABLES and never touches an existing one, so adding a
    field to a model leaves every database that already exists broken: every read of
    that table fails with "no such column". That is not hypothetical, it happened the
    moment `periode.batas_ketersediaan` was added.

    The alternative was to delete the file and re-import, which is fine today and will
    not be fine in the middle of a semester: availability answers typed by lecturers
    live only here and cannot be re-imported from any sheet.

    Deliberately the smallest thing that works. It only ADDS nullable columns; it never
    drops, renames, or retypes, and it never touches data. Anything beyond that is a
    migration, and a migration is Alembic's job at deploy time.

    PostgreSQL ikut ditangani sejak 20 Agustus 2026, dan sebelumnya tidak. Fungsi ini dulu
    keluar lebih dulu untuk dialek apa pun selain sqlite, dengan alasan bahwa migrasi itu
    urusan Alembic saat deploy. Alasan itu runtuh di kenyataan: deploy ke VM dilakukan
    dengan MENYALIN berkas, tidak ada langkah migrasi sama sekali, jadi setiap kolom yang
    ditambahkan ke model sesudah basis data produksi lahir tidak pernah sampai ke sana.

    Gejalanya menipu karena bot tetap hidup dan tetap menjawab: `periode.tanggal_tutup`
    hilang di produksi selama entah berapa lama, dan yang terlihat cuma bot mengeluh
    "kolom tanggal_tutup tidak ditemukan" ke admin di tengah percakapan. Di laptop tidak
    pernah terjadi, karena di sana dialeknya sqlite dan tambalannya jalan.

    `ALTER TABLE ... ADD COLUMN` bentuknya sama di keduanya, jadi yang perlu diganti cuma
    cara membaca kolom yang sudah ada: `inspect()` menggantikan PRAGMA yang khas sqlite.
    """
    if engine.dialect.name not in ("sqlite", "postgresql"):
        return []
    from sqlalchemy import inspect as _inspect
    from sqlalchemy import text
    ins = _inspect(engine)
    ubah = []
    with engine.begin() as c:
        for nama, tabel in Base.metadata.tables.items():
            try:
                ada = {k["name"] for k in ins.get_columns(nama)}
            except Exception:
                ada = set()
            if not ada:
                continue                    # table itself is new, create_all handled it
            for kol in tabel.columns:
                if kol.name in ada:
                    continue
                if not (kol.nullable or kol.default is not None):
                    # A NOT NULL column cannot be added to rows that already exist
                    # without deciding what those rows should say, and that decision is
                    # not ours to make silently.
                    raise RuntimeError(
                        f"Kolom baru {nama}.{kol.name} tidak boleh kosong, jadi tidak "
                        "bisa ditambahkan otomatis ke basis data yang sudah berisi. "
                        "Perlu migrasi yang menentukan isi untuk baris lama.")
                tipe = kol.type.compile(engine.dialect)
                c.execute(text(f'ALTER TABLE "{nama}" ADD COLUMN "{kol.name}" {tipe}'))
                ubah.append(f"{nama}.{kol.name}")

            # Kolom yang SUDAH ADA tapi terlalu sempit. Satu kelas saja yang ditangani
            # di sini, INTEGER yang seharusnya BIGINT, karena cuma kelas itu yang sudah
            # terbukti menggigit: ID Telegram melewati batas 32-bit sejak sekitar 2021.
            #
            # Kenapa tidak cukup memperbaiki modelnya saja. Mengubah `Integer` jadi
            # `BigInteger` di `models.py` tidak mengubah apa pun di basis data yang sudah
            # jadi, dan SQLite menyimpan integer secara dinamis sehingga laptop selalu
            # lolos. Jadi selisihnya hanya muncul di PostgreSQL, hanya di produksi, dan
            # hanya pada dosen yang akun Telegram-nya baru. Tepat 20 Agustus 2026 tiga
            # kolom diperbaiki dengan ALTER manual, dan `tautan.dipakai_oleh` terlewat
            # karena tidak ada satu pun yang membandingkan tipe.
            #
            # Melebarkan kolom tidak pernah menghilangkan data, tidak seperti
            # menyempitkannya, jadi ini aman dijalankan berulang kali.
            if engine.dialect.name == "postgresql":
                from sqlalchemy import BigInteger
                tipe_ada = {k["name"]: str(k["type"]).upper()
                            for k in ins.get_columns(nama)}
                for kol in tabel.columns:
                    if not isinstance(kol.type, BigInteger):
                        continue
                    if tipe_ada.get(kol.name) != "INTEGER":
                        continue
                    c.execute(text(f'ALTER TABLE "{nama}" '
                                   f'ALTER COLUMN "{kol.name}" TYPE BIGINT'))
                    ubah.append(f"{nama}.{kol.name} -> BIGINT")
    return ubah


def init_db() -> None:
    """Create tables if missing and seed the four sessions. Safe to run repeatedly.

    On Postgres it does NOT create tables. Alembic owns the schema there, and two
    owners is how dev and production quietly stop matching: `create_all` builds
    whatever the models say right now, while `alembic upgrade head` builds what the
    migrations say, and nothing compares them. It also breaks loudly on a fresh
    database, because whichever runs second finds the tables already there.

    Locally SQLite keeps `create_all` plus `_tambal_kolom`, because a laptop has no
    deploy step to hang a migration on.
    """
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)
        _tambal_kolom()
    elif not inspect(engine).has_table("sesi"):
        raise RuntimeError(
            "Basis datanya kosong. Jalankan dulu:  alembic upgrade head\n"
            "Di luar SQLite, skema dibangun Alembic, bukan oleh bot waktu start.")
    with SessionLocal() as s:
        if not s.scalar(select(Sesi).limit(1)):
            s.add_all([Sesi(nomor=n, mulai=a, selesai=b) for n, a, b in SESI_DEFAULT])
            s.commit()


if __name__ == "__main__":
    init_db()
    with SessionLocal() as s:
        sesi = s.scalars(select(Sesi).order_by(Sesi.nomor)).all()
    assert len(sesi) == 4, f"expected 4 sessions, got {len(sesi)}"

    # Kolom baru masuk ke basis data yang sudah ada, tanpa menghapus isinya. Diuji
    # dengan membuang satu kolom sungguhan lalu memintanya kembali.
    from sqlalchemy import text
    with engine.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS coba_tambal"))
        c.execute(text("CREATE TABLE coba_tambal (id INTEGER PRIMARY KEY)"))
        c.execute(text("INSERT INTO coba_tambal (id) VALUES (1)"))
    from sqlalchemy import Column, Integer, Table
    Table("coba_tambal", Base.metadata, Column("id", Integer, primary_key=True),
          Column("baru", Integer, nullable=True))
    assert "coba_tambal.baru" in _tambal_kolom()
    with engine.begin() as c:
        assert c.execute(text("SELECT id, baru FROM coba_tambal")).all() == [(1, None)], \
            "baris lama harus utuh, cuma bertambah kolom"
        c.execute(text("DROP TABLE coba_tambal"))
    Base.metadata.remove(Base.metadata.tables["coba_tambal"])
    print("OK, kolom baru bisa ditambahkan tanpa membuang data lama")

    print(f"OK, database siap: {DATABASE_URL}")
    for x in sesi:
        print(f"  Sesi {x.nomor}: {x.mulai:%H:%M} sampai {x.selesai:%H:%M}")
