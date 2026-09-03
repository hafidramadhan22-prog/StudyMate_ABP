"""MCP adapter SiTa.

Jalankan dengan ``python -m app.mcp_server``. Actor MCP wajib berupa akun
terdaftar melalui SITA_MCP_ACTOR_EMAIL; setiap tool tetap memakai aturan domain
yang sama dengan REST API dan bot Telegram.
"""

from datetime import date, time

from mcp.server.fastmcp import FastMCP
from sqlalchemy import func, select

from .config import settings
from .database import Base, SessionLocal, engine
from .models import User
from .schemas import MeetingCreate
from .seed import seed_database
from .serializers import managed_user_json
from .services import availability_rows, create_meeting, lecturer_query, list_meetings, respond_meeting


mcp = FastMCP(
    "SiTa",
    instructions=(
        "Tools resmi untuk mencari dosen, memeriksa availability, membuat meeting, "
        "dan merespons undangan SiTa. Konfirmasi pengguna sebelum tool yang mengubah data."
    ),
    host=settings.mcp_host,
    port=settings.mcp_port,
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
)


def prepare() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def actor(db) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == settings.mcp_actor_email.lower(), User.active.is_(True)))
    if not user:
        raise ValueError("SITA_MCP_ACTOR_EMAIL tidak menunjuk akun aktif.")
    return user


@mcp.tool()
def cari_dosen(query: str = "") -> list[dict]:
    """Cari dosen aktif berdasarkan nama, email, atau kode maksimal tiga karakter."""
    with SessionLocal() as db:
        return [managed_user_json(user) for user in lecturer_query(db, query)]


@mcp.tool()
def lihat_availability(query: str = "") -> list[dict]:
    """Lihat pola availability dan override tanggal dosen; operasi ini baca-saja."""
    with SessionLocal() as db:
        actor(db)
        return availability_rows(db, query)


@mcp.tool()
def lihat_meeting_saya() -> list[dict]:
    """Lihat meeting yang dibuat atau diikuti actor MCP."""
    with SessionLocal() as db:
        return list_meetings(db, actor(db))


@mcp.tool()
def buat_meeting(
    title: str,
    agenda: str,
    tanggal: str,
    jam_mulai: str,
    jam_selesai: str,
    lokasi: str,
    email_peserta: list[str],
) -> dict:
    """Buat meeting setelah pengguna menyetujui detail dan daftar peserta."""
    value = MeetingCreate(
        title=title,
        agenda=agenda,
        date=date.fromisoformat(tanggal),
        start_time=time.fromisoformat(jam_mulai),
        end_time=time.fromisoformat(jam_selesai),
        location=lokasi,
        participant_emails=email_peserta,
    )
    with SessionLocal() as db:
        return create_meeting(db, actor(db), value)


@mcp.tool()
def respons_undangan(meeting_id: str, respons: str) -> dict:
    """Terima atau tolak undangan milik actor MCP. respons: accepted atau declined."""
    if respons not in {"accepted", "declined"}:
        raise ValueError("respons harus accepted atau declined")
    with SessionLocal() as db:
        return respond_meeting(db, actor(db), meeting_id, respons)


if __name__ == "__main__":
    prepare()
    mcp.run(transport=settings.mcp_transport)  # type: ignore[arg-type]
