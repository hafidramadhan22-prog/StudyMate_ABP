"""Konfigurasi uji yang harus terpasang sebelum modul aplikasi diimpor.

Beberapa berkas uji mengatur environment masing-masing saat module collection. Jika
``app.config`` lebih dulu diimpor oleh berkas lain, nilai itu terlambat karena Settings
dibuat sekali. Menaruh baseline di conftest membuat hasil suite tidak bergantung pada
urutan collection, sekaligus membuat ``pytest`` dan ``python -m pytest`` sama-sama dapat
menemukan package ``app``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest


WEB_API_DIR = Path(__file__).resolve().parents[1]
if str(WEB_API_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_API_DIR))


TEST_SETTINGS = {
    "SITA_DATABASE_URL": "sqlite://",
    "SITA_ALLOW_DEMO_LOGIN": "true",
    "SITA_TELEGRAM_BOT_TOKEN": "",
    "SITA_SERVICE_TOKEN": "rahasia-uji-sita",
    "SITA_ADMIN_PASSWORD": "sita-admin",
    "SITA_OTP_SMTP_HOST": "",
    "SITA_GOOGLE_CLIENT_ID": "client-id",
    "SITA_GOOGLE_CLIENT_SECRET": "client-secret",
    "SITA_FERNET_KEY": "x6-AVZcflx5Y2lXdj9NzVeDNk4drG8X-QzrEFwKj1i0=",
}

for key, value in TEST_SETTINGS.items():
    os.environ[key] = value


@pytest.fixture(autouse=True)
def stable_runtime_settings():
    """Pulihkan singleton Settings setelah test yang sengaja mengubah konfigurasinya."""

    from app.config import settings

    expected = {
        "database_url": "sqlite://",
        "allow_demo_login": True,
        "telegram_bot_token": "",
        "service_token": "rahasia-uji-sita",
        "admin_password": "sita-admin",
        "otp_smtp_host": "",
        "google_client_id": "client-id",
        "google_client_secret": "client-secret",
        "fernet_key": "x6-AVZcflx5Y2lXdj9NzVeDNk4drG8X-QzrEFwKj1i0=",
    }
    original = {name: getattr(settings, name) for name in expected}
    for name, value in expected.items():
        setattr(settings, name, value)
    try:
        yield
    finally:
        for name, value in original.items():
            setattr(settings, name, value)
