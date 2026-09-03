from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.sqlalchemy_url.startswith("sqlite") else {}
engine_options = {"connect_args": connect_args, "pool_pre_ping": True}
if settings.sqlalchemy_url in {"sqlite://", "sqlite:///:memory:"}:
    engine_options["poolclass"] = StaticPool
engine = create_engine(settings.sqlalchemy_url, **engine_options)


if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _tambal_kolom() -> list[str]:
    """Add columns the models have and the existing database table does not.

    `create_all` creates missing TABLES and never touches an existing one, so adding a
    field to a model leaves every database that already exists broken: every read of
    that table fails with "no such column". This is exactly the pattern in
    `apps/api/app/db.py`, applied to both SQLite and Postgres.

    Deliberately the smallest thing that works. It only ADDS nullable columns; it never
    drops, renames, or retypes, and it never touches data. Anything beyond that is a
    migration's job.
    """
    ada = {}
    with engine.begin() as c:
        for nama, tabel in Base.metadata.tables.items():
            if engine.dialect.name == "sqlite":
                ada[nama] = {r[1] for r in c.execute(text(f'PRAGMA table_info("{nama}")'))}
            else:
                ada[nama] = {
                    r[0]
                    for r in c.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_name = :t"
                        ),
                        {"t": nama},
                    )
                }
    ubah = []
    with engine.begin() as c:
        for nama, tabel in Base.metadata.tables.items():
            if not ada[nama]:
                continue                    # table itself is new, create_all handled it
            for kol in tabel.columns:
                if kol.name in ada[nama]:
                    continue
                if not (kol.nullable or kol.default is not None):
                    raise RuntimeError(
                        f"Kolom baru {nama}.{kol.name} tidak boleh kosong, jadi tidak "
                        "bisa ditambahkan otomatis ke basis data yang sudah berisi. "
                        "Perlu migrasi yang menentukan isi untuk baris lama.")
                tipe = kol.type.compile(engine.dialect)
                c.execute(text(f'ALTER TABLE "{nama}" ADD COLUMN "{kol.name}" {tipe}'))
                ubah.append(f"{nama}.{kol.name}")
    return ubah


def _tambal_status() -> list[str]:
    """Backfill kolom baru yang hanya punya default di sisi Python.

    ``_tambal_kolom`` menambah kolom nullable tanpa DEFAULT di SQL sehingga baris
    lama berisi NULL; model mengisi default hanya untuk baris baru. Update ini
    menandai baris lama dengan nilai default model agar serializer tidak pernah
    membaca NULL pada kolom yang semestinya bernilai tetap.
    """
    isi: list[str] = []
    with engine.begin() as c:
        for nama, tabel in Base.metadata.tables.items():
            ada = {r[1] for r in c.execute(text(f'PRAGMA table_info("{nama}")'))} if engine.dialect.name == "sqlite" else {
                r[0]
                for r in c.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = :t"
                    ),
                    {"t": nama},
                )
            }
            for kol in tabel.columns:
                if kol.name not in ada or kol.default is None or kol.default.is_scalar is False:
                    continue
                nilai = kol.default.arg
                c.execute(text(f'UPDATE "{nama}" SET "{kol.name}" = :nilai WHERE "{kol.name}" IS NULL'), {"nilai": nilai})
                isi.append(f"{nama}.{kol.name}")
        # ``updated_at`` uses a callable Python default, so the generic scalar
        # branch above intentionally skips it. Existing users still need a stable
        # value after this column is introduced; their creation time is the safest
        # non-invented backfill.
        if "users" in Base.metadata.tables:
            columns = {r[1] for r in c.execute(text('PRAGMA table_info("users")'))} if engine.dialect.name == "sqlite" else {
                r[0]
                for r in c.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = :t"
                    ),
                    {"t": "users"},
                )
            }
            if {"updated_at", "created_at"}.issubset(columns):
                c.execute(text('UPDATE "users" SET "updated_at" = "created_at" WHERE "updated_at" IS NULL'))
                isi.append("users.updated_at")
    return isi
