import os
import re

os.environ["SITA_DATABASE_URL"] = "sqlite://"
os.environ["SITA_ALLOW_DEMO_LOGIN"] = "true"
os.environ["SITA_TELEGRAM_BOT_TOKEN"] = ""
os.environ["SITA_OTP_SMTP_HOST"] = ""

from fastapi.testclient import TestClient

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.seed import seed_database


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)


def test_google_link_code_and_otp_flow(capsys) -> None:
    reset_database()
    with TestClient(app) as client:
        denied = client.post(
            "/auth/link/start",
            json={"googleSub": "sub-pribadi", "googleEmail": "pribadi@gmail.com", "dosenCode": "ZZZ"},
        )
        assert denied.status_code == 404

        started = client.post(
            "/auth/link/start",
            json={"googleSub": "sub-pribadi", "googleEmail": "pribadi@gmail.com", "dosenCode": "dmd"},
        )
        assert started.status_code == 200, started.text
        payload = started.json()
        assert payload["name"] == "Dosen Demo"
        assert "…@" in payload["maskedEmail"]

        sent = client.post(
            "/auth/link/send-otp",
            json={"googleSub": "sub-pribadi", "googleEmail": "pribadi@gmail.com", "dosenCode": "DMD"},
        )
        assert sent.status_code == 200, sent.text
        assert sent.json()["expiresIn"] == 300
        match = re.search(r"\[OTP\].*?(\d{6})", capsys.readouterr().out)
        assert match, "OTP harus tercetak ke log saat SMTP tidak dikonfigurasi"
        otp = match.group(1)

        wrong = client.post("/auth/link/verify", json={"googleSub": "sub-pribadi", "otp": "999999"})
        assert wrong.status_code == 422
        assert "Sisa 4" in wrong.json()["error"]["message"]

        verified = client.post("/auth/link/verify", json={"googleSub": "sub-pribadi", "otp": otp})
        assert verified.status_code == 200, verified.text
        assert verified.json()["role"] == "lecturer"
        assert client.get("/me").json()["email"] == "dosen.demo@telkomuniversity.ac.id"

        reused = client.post("/auth/link/verify", json={"googleSub": "sub-pribadi", "otp": otp})
        assert reused.status_code == 422


def test_admin_login_shared_password() -> None:
    reset_database()
    settings.admin_password = "sita-admin"
    with TestClient(app) as client:
        ok = client.post("/auth/login", json={"email": "admin.demo@telkomuniversity.ac.id", "password": "sita-admin"})
        assert ok.status_code == 200, ok.text
        assert ok.json()["role"] == "admin"
        assert client.get("/me").json()["role"] == "admin"

        wrong_password = client.post("/auth/login", json={"email": "admin.demo@telkomuniversity.ac.id", "password": "salah"})
        assert wrong_password.status_code == 401

        non_admin = client.post("/auth/login", json={"email": "dosen.demo@telkomuniversity.ac.id", "password": "sita-admin"})
        assert non_admin.status_code == 401


def test_admin_login_unconfigured() -> None:
    reset_database()
    previous = settings.admin_password
    settings.admin_password = ""
    try:
        with TestClient(app) as client:
            response = client.post("/auth/login", json={"email": "admin.demo@telkomuniversity.ac.id", "password": "x"})
            assert response.status_code == 503
    finally:
        settings.admin_password = previous
