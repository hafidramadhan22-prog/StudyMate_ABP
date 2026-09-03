"""Masuk website lewat SiTa Bot Telegram, memakai identitas yang sudah terbukti.

PEMBAGI KERJA, dan kenapa sisi web tidak membuktikan apa pun di sini. Bukti identitas
dosen sudah selesai terjadi di sistem sidang: Dosen.telegram_id baru terisi sesudah
dosen lulus verifikasi email resminya. Jadi alurnya:

    web    membuat challenge, memegang session, punya /me        (sudah ada)
    bot    memberi tahu "yang mengetuk ini dosen KODE"           (apps/api/app/login_web.py)
    sini   menerima kabar itu, memetakan ke users, mengunci hasil (berkas ini)

DUA DATABASE, dan satu-satunya jembatannya adalah pemetaan identitas. Tabel dosen
milik sistem sidang tidak terbaca dari sini; yang dibandingkan cuma `lecturer_code`
(kode 3 huruf) lalu email. Sesuai keputusan, kalau keduanya tidak ketemu akun web
TIDAK dibuat diam-diam: ditolak dengan pesan menghubungi admin. Akun adalah milik
admin, bukan efek samping sebuah klik.

KONTRAK dengan login_web.py, dan jangan diubah sepihak:
  POST /integrations/sita/telegram-login/verify   header X-SiTa-Token
  body {token, telegramUserId, kode, nama, email, prodi}
Galatnya berbentuk {"detail": "<kalimat untuk dosen>"} di level atas, BUKAN envelope
error aplikasi, karena pembacanya login_web._kirim yang mengambil isi.get("detail")
lalu meneruskan kalimatnya apa adanya ke dosen yang sedang menunggu di depan layar.
"""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import AuditLog, SitaLoginChallenge, TelegramAccount, User
from .security import new_token, token_hash

STATUS_PENDING = "pending"
STATUS_VERIFIED = "verified"
STATUS_CONSUMED = "consumed"
STATUS_EXPIRED = "expired"

# Pesan penolakan saat dosen belum punya akun web. Dipakai dua kali (verify dan
# complete), dan isinya keputusan yang sudah diputuskan: tidak ada provisioning.
BELUM_PUNYA_AKUN = (
    "Akun website untuk dosen ini belum dibuat admin. Hubungi admin program "
    "studi, lalu ulangi masuk dari website."
)


def bot_deeplink(challenge_token: str) -> str:
    username = settings.telegram_bot_username.lstrip("@")
    return f"https://t.me/{username}?start=web_{challenge_token}"


def create_challenge(db: Session, user: User | None) -> dict:
    """Buat pasangan token. challenge_token hanya hidup di dalam tautan bot;
    browser hanya pernah melihat browser_token untuk bertanya status."""
    challenge_token = new_token()
    browser_token = new_token()
    db.add(
        SitaLoginChallenge(
            challenge_token_hash=token_hash(challenge_token),
            browser_token_hash=token_hash(browser_token),
            user_id=user.id if user else None,
            expires_at=datetime.utcnow() + timedelta(minutes=settings.login_minutes),
        )
    )
    db.commit()
    return {
        "browserToken": browser_token,
        "botUrl": bot_deeplink(challenge_token),
        "botUsername": settings.telegram_bot_username.lstrip("@"),
        "expiresIn": settings.login_minutes * 60,
    }


def _kedaluwarsa(row: SitaLoginChallenge) -> bool:
    if row.status == STATUS_PENDING and row.expires_at < datetime.utcnow():
        row.status = STATUS_EXPIRED
    return row.status == STATUS_EXPIRED


def _cari_target(db: Session, row: SitaLoginChallenge, payload: dict) -> User | None:
    """Pemetaan lintas database: challenge terbinding menang, lalu kode, lalu email."""
    if row.user_id:
        return db.get(User, row.user_id)
    kode = (payload.get("kode") or "").strip()
    email = (payload.get("email") or "").strip()
    target = None
    if kode:
        target = db.scalar(select(User).where(func.lower(User.lecturer_code) == kode.lower()))
    if target is None and email:
        target = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    return target


def verify_login(db: Session, payload: dict, provided_secret: str) -> tuple[int, dict]:
    """Kembaran kontrak login_web.masuk(). Mengembalikan (status_http, isi_json).

    Tidak melempar pengecualian: setiap jalur gagal punya status dan kalimatnya,
    dan kalimat itulah yang sampai ke dosen lewat bot.
    """
    if not settings.service_token:
        return 503, {
            "detail": "Endpoint verifikasi SiTa belum disiapkan di website, jadi "
            "masuk lewat bot belum bisa diproses."
        }
    if not provided_secret or not secrets.compare_digest(provided_secret, settings.service_token):
        return 403, {"detail": "Rahasia bersama salah atau tidak dikirim."}

    raw_token = (payload.get("token") or "").strip()
    if not raw_token:
        return 404, {"detail": "Token masuk tidak lengkap. Ulangi dari halaman website."}
    row = db.scalar(
        select(SitaLoginChallenge).where(
            SitaLoginChallenge.challenge_token_hash == token_hash(raw_token)
        )
    )
    if not row:
        return 404, {"detail": "Permintaan masuk tidak dikenal. Ulangi dari halaman website."}
    if _kedaluwarsa(row):
        db.commit()
        return 410, {
            "detail": "Permintaan masuk sudah kedaluwarsa. Ulangi dari halaman website."
        }
    if row.status != STATUS_PENDING:
        return 409, {"detail": "Permintaan masuk ini sudah pernah dipakai."}

    telegram_user_id = str(payload.get("telegramUserId") or "").strip()
    if not telegram_user_id:
        return 422, {"detail": "Identitas Telegram tidak terbaca."}

    kode = (payload.get("kode") or "").strip()[:3]
    nama = (payload.get("nama") or "").strip()
    email = (payload.get("email") or "").strip()

    target = _cari_target(db, row, payload)
    if not target or not target.active or target.role != "lecturer":
        # Keputusan tetap: tanpa user yang cocok, TIDAK ADA akun yang dibuat.
        return 404, {"detail": BELUM_PUNYA_AKUN}

    bentrok = db.scalar(
        select(TelegramAccount).where(TelegramAccount.telegram_user_id == telegram_user_id)
    )
    if bentrok and bentrok.user_id != target.id:
        return 409, {"detail": "Akun Telegram ini sudah tertaut ke akun dosen lain."}
    miliknya = db.scalar(select(TelegramAccount).where(TelegramAccount.user_id == target.id))
    if miliknya:
        if miliknya.telegram_user_id != telegram_user_id:
            miliknya.telegram_user_id = telegram_user_id
            miliknya.linked_at = datetime.utcnow()
        miliknya.chat_id = telegram_user_id
        miliknya.revoked_at = None
    else:
        db.add(
            TelegramAccount(
                user_id=target.id,
                telegram_user_id=telegram_user_id,
                chat_id=telegram_user_id,
                linked_at=datetime.utcnow(),
            )
        )

    row.status = STATUS_VERIFIED
    row.verified_at = datetime.utcnow()
    # Hasil pemetaan DIKUNCI di sini, supaya complete() tidak memetakan ulang.
    row.user_id = target.id
    row.telegram_user_id = telegram_user_id
    row.dosen_kode, row.dosen_nama, row.dosen_email = kode or None, nama or None, email or None
    row.dosen_prodi = (payload.get("prodi") or "").strip() or None
    db.add(
        AuditLog(
            actor_id=f"telegram:{telegram_user_id}",
            action="sita_login_verified",
            target_type="user",
            target_id=target.id,
            metadata_json=json.dumps({"kode": kode, "nama": nama}, ensure_ascii=False),
        )
    )
    db.commit()
    return 200, {
        "pesan": f"Masuk sebagai {target.name} ({target.lecturer_code}) sudah diverifikasi.",
        "name": target.name,
        "kode": target.lecturer_code,
    }


def challenge_status(db: Session, browser_token: str) -> dict | None:
    row = db.scalar(
        select(SitaLoginChallenge).where(
            SitaLoginChallenge.browser_token_hash == token_hash(browser_token)
        )
    )
    if not row:
        return None
    _kedaluwarsa(row)
    db.commit()
    data: dict = {"status": row.status, "expiresIn": max(0, int((row.expires_at - datetime.utcnow()).total_seconds()))}
    if row.status == STATUS_VERIFIED:
        data["name"] = row.dosen_nama or ""
        data["kode"] = row.dosen_kode or ""
    return data


def consume_challenge(db: Session, browser_token: str) -> tuple[SitaLoginChallenge, User]:
    """Kunci status verified menjadi session. Dipanggil sekali; kedua kalinya ditolak."""
    row = db.scalar(
        select(SitaLoginChallenge).where(
            SitaLoginChallenge.browser_token_hash == token_hash(browser_token)
        )
    )
    if not row:
        raise LookupError("Permintaan masuk tidak dikenal.")
    if _kedaluwarsa(row):
        db.commit()
        raise TimeoutError("Permintaan masuk sudah kedaluwarsa. Ulangi dari halaman website.")
    if row.status != STATUS_VERIFIED or not row.user_id:
        raise PermissionError("Bot belum memverifikasi permintaan ini.")
    target = db.get(User, row.user_id)
    if not target or not target.active:
        raise PermissionError(BELUM_PUNYA_AKUN)
    row.status = STATUS_CONSUMED
    row.used_at = datetime.utcnow()
    db.commit()
    return row, target
