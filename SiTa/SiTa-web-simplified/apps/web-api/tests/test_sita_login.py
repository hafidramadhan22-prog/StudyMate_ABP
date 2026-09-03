"""Uji jalur masuk lewat SiTa Bot Telegram, kembaran uji `login_web._uji`.

Yang dibuktikan bukan "tidak ada galat", melainkan hal-hal yang bisa salah diam-diam:
rahasia bersama ditolak bila salah DAN bila kosong, akun web tidak pernah dibuat
diam-diam untuk dosen tak dikenal, hasil pemetaan terkunci sehingga complete tidak
memetakan ulang, dan penautan dari halaman profil mengikuti akun yang sedang login.
"""

import os
from urllib.parse import parse_qs, urlparse

os.environ["SITA_DATABASE_URL"] = "sqlite://"
os.environ["SITA_ALLOW_DEMO_LOGIN"] = "true"
os.environ["SITA_TELEGRAM_BOT_TOKEN"] = ""
os.environ["SITA_SERVICE_TOKEN"] = "rahasia-uji-sita"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import SitaLoginChallenge, TelegramAccount, User
from app.seed import seed_database

SECRET = "rahasia-uji-sita"
# Satu tonjolan settings dibuat saat modul uji lain mengimpor aplikasi lebih dulu,
# sebelum SITA_SERVICE_TOKEN sempat ada di lingkungan. Dipaksa di sini supaya uji
# ini tidak bergantung pada urutan pengumpulan berkas oleh pytest.
settings.service_token = SECRET


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def mulai(client: TestClient) -> tuple[str, str]:
    """Buat satu challenge; kembalikan (challenge_token, browser_token)."""
    response = client.post("/auth/sita/challenges")
    assert response.status_code == 200, response.text
    data = response.json()
    query = parse_qs(urlparse(data["botUrl"]).query)
    awalan = query["start"][0]
    assert awalan.startswith("web_"), awalan
    return awalan[len("web_"):], data["browserToken"]


def verifikasi(token: str, rahasia: str = SECRET, **lebih):
    muatan = {
        "token": token,
        "telegramUserId": "700123456",
        "kode": "DMD",
        "nama": "Dosen Demo",
        "email": "dosen.demo@telkomuniversity.ac.id",
        "prodi": "S1 Informatika",
    }
    muatan.update(lebih)
    return client_verifikasi(muatan, rahasia)


def client_verifikasi(muatan: dict, rahasia: str = SECRET):
    with TestClient(app) as c:
        return c.post(
            "/integrations/sita/telegram-login/verify",
            json=muatan,
            headers={"X-SiTa-Token": rahasia},
        )


def test_happy_path_login_complete_and_single_use() -> None:
    reset_database()
    with TestClient(app) as client:
        token, browser_token = mulai(client)

        # Belum diverifikasi: complete ditolak tanpa membuat session.
        early = client.post("/auth/sita/challenges/complete", json={"browserToken": browser_token})
        assert early.status_code == 409, early.text

        jawab = verifikasi(token)
        assert jawab.status_code == 200, jawab.text
        assert "Dosen Demo" in jawab.json()["pesan"]

        status = client.get("/auth/sita/challenges/status", params={"browserToken": browser_token})
        assert status.json()["status"] == "verified"

        selesai = client.post("/auth/sita/challenges/complete", json={"browserToken": browser_token})
        assert selesai.status_code == 200, selesai.text
        assert selesai.json()["email"] == "dosen.demo@telkomuniversity.ac.id"
        me = client.get("/me")
        assert me.status_code == 200 and me.json()["role"] == "lecturer"

        ulang = client.post("/auth/sita/challenges/complete", json={"browserToken": browser_token})
        assert ulang.status_code == 409

        # Token challenge yang sama dipakai bot kedua kali juga ditolak.
        kedua = verifikasi(token)
        assert kedua.status_code == 409


def test_secret_wrong_or_empty_is_fail_closed(monkeypatch) -> None:
    reset_database()
    token, _ = mulai(TestClient(app))
    jawab = client_verifikasi(
        {"token": token, "telegramUserId": "1", "kode": "DMD"}, "bukan-rahasia"
    )
    assert jawab.status_code == 403 and "detail" in jawab.json()
    kosong_header = client_verifikasi({"token": token}, "")
    assert kosong_header.status_code == 403

    monkeypatch.setattr(settings, "service_token", "")
    mati = client_verifikasi({"token": token, "kode": "DMD"}, SECRET)
    assert mati.status_code == 503
    assert "detail" in mati.json()


def test_unknown_and_malformed_tokens() -> None:
    reset_database()
    asing = client_verifikasi({"token": "tidak-ada", "kode": "DMD"})
    assert asing.status_code == 404
    kosong = client_verifikasi({"token": "", "kode": "DMD"})
    assert kosong.status_code == 404


def test_no_matching_user_creates_no_account() -> None:
    reset_database()
    with TestClient(app) as client:
        token, _ = mulai(client)
    with SessionLocal() as db:
        jumlah_sebelum = len(db.scalars(select(User)).all())
    tolak = client_verifikasi(
        {
            "token": token,
            "telegramUserId": "700999999",
            "kode": "ZZZ",
            "nama": "Siapa Pun",
            "email": "asing@example.com",
        }
    )
    assert tolak.status_code == 404, tolak.text
    assert "admin" in tolak.json()["detail"]
    with SessionLocal() as db:
        assert len(db.scalars(select(User)).all()) == jumlah_sebelum
        assert (
            db.scalar(select(TelegramAccount).where(TelegramAccount.telegram_user_id == "700999999"))
            is None
        )


def test_inactive_user_is_refused() -> None:
    reset_database()
    with SessionLocal() as db:
        dsa = db.scalar(select(User).where(User.lecturer_code == "DSA"))
        dsa.active = False
        db.commit()
    with TestClient(app) as client:
        token, _ = mulai(client)
    tolak = client_verifikasi(
        {
            "token": token,
            "telegramUserId": "700222222",
            "kode": "DSA",
            "nama": "Dosa 02",
            "email": "dosen02@telkomuniversity.ac.id",
        }
    )
    assert tolak.status_code == 404


def test_telegram_id_already_linked_to_other_user() -> None:
    reset_database()
    with SessionLocal() as db:
        pemilik_lama = db.scalar(select(User).where(User.email == "dosen02@telkomuniversity.ac.id"))
        db.add(
            TelegramAccount(
                user_id=pemilik_lama.id,
                telegram_user_id="700333333",
                chat_id="700333333",
            )
        )
        db.commit()
    with TestClient(app) as client:
        token, _ = mulai(client)
    bentrok = client_verifikasi(
        {"token": token, "telegramUserId": "700333333", "kode": "DMD"}
    )
    assert bentrok.status_code == 409


def test_expired_challenge() -> None:
    reset_database()
    with TestClient(app) as client:
        token, _ = mulai(client)
    with SessionLocal() as db:
        baris = db.scalar(
            select(SitaLoginChallenge).order_by(SitaLoginChallenge.id.desc())
        )
        from datetime import datetime, timedelta

        baris.expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.commit()
    jawab = client_verifikasi({"token": token, "kode": "DMD"})
    assert jawab.status_code == 410


def test_status_unknown_browser_token() -> None:
    reset_database()
    with TestClient(app) as client:
        kosong = client.get("/auth/sita/challenges/status", params={"browserToken": "tak-ada"})
    assert kosong.status_code == 404


def test_bound_challenge_follows_logged_in_user() -> None:
    """Challenge dari halaman profil: pemetaan mengikuti akun yang sedang login,
    bukan kode yang dibawa pesan bot."""
    reset_database()
    with TestClient(app) as client:
        assert client.post("/auth/dev-login", json={"email": "dosen.demo@telkomuniversity.ac.id"}).status_code == 200
        token, browser_token = mulai(client)
    # Bot melaporkan kode dosen LAIN; yang menang tetap pembindingnya.
    jawab = client_verifikasi(
        {
            "token": token,
            "telegramUserId": "700555555",
            "kode": "DSA",
            "nama": "Nama Lain",
            "email": "dosen02@telkomuniversity.ac.id",
        }
    )
    assert jawab.status_code == 200, jawab.text
    with SessionLocal() as db:
        akun = db.scalar(select(TelegramAccount).where(TelegramAccount.telegram_user_id == "700555555"))
        assert akun is not None and akun.user_id == "demo-lecturer"


def test_admin_cannot_start_challenge() -> None:
    reset_database()
    with TestClient(app) as client:
        assert client.post("/auth/dev-login", json={"email": "admin.demo@telkomuniversity.ac.id"}).status_code == 200
        ditolak = client.post("/auth/sita/challenges")
    assert ditolak.status_code == 403
