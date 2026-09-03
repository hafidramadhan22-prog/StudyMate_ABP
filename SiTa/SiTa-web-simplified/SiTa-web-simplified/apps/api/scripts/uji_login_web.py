"""
Buktikan login website lewat bot sidang, dari ujung ke ujung, tanpa menyentuh Telegram.

KENAPA SKRIP INI ADA. Uji di dalam `app/login_web.py` memakai server tiruan, dan uji di
sisi web memakai TestClient. Keduanya lulus meski kedua belah pihak sebenarnya tidak
sepakat soal nama field, bentuk header, atau jalur URL, karena masing-masing cuma bicara
dengan tiruannya sendiri. Yang sering patah justru sambungannya, dan sambungan itu hanya
bisa dibuktikan dengan dua proses sungguhan yang saling memanggil.

Telegram sengaja tidak dilibatkan. Bot dan Telegram sudah punya ujinya sendiri; yang
ditiru di sini cuma satu hal, yaitu bahwa ada orang mengetuk deep link. Ketukan itu
diwakili panggilan langsung ke `dosen_bot.tangani`, fungsi yang sama persis yang dipanggil
bot waktu Telegram mengirim pesan sungguhan.

SYARAT: web API sudah jalan di `WEB_API_URL`, dan `WEB_API_TOKEN` di sini sama dengan
`SITA_SERVICE_TOKEN` di sisi web.

    python -m scripts.uji_login_web
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.config import WEB_API_TOKEN, WEB_API_URL, web_siap  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.dosen_bot import tangani  # noqa: E402
from app.models import Dosen  # noqa: E402

# Di atas batas 32-bit dengan sengaja: ID Telegram sungguhan sudah melewatinya, dan
# kolom yang masih INTEGER akan gagal justru di sini, bukan di uji yang memakai angka
# kecil yang nyaman.
ID_UJI = 8_286_428_598
KODE_UJI = "ZQA"

_kuki = CookieJar()
_buka = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_kuki))


def _panggil(jalur: str, muatan: dict | None = None, metode: str = "POST") -> tuple[int, dict]:
    permintaan = urllib.request.Request(
        WEB_API_URL + jalur,
        data=json.dumps(muatan).encode() if muatan is not None else None,
        headers={"Content-Type": "application/json"},
        method=metode,
    )
    try:
        with _buka.open(permintaan, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}


def _langkah(nomor: str, kalimat: str) -> None:
    print(f"{nomor:>3}. {kalimat}")


def main() -> int:
    if not web_siap():
        print("WEB_API_URL atau WEB_API_TOKEN belum diisi di .env. Lihat "
              "docs/WEB-TELEGRAM-SINKRON.md bagian 4.")
        return 2

    kode, jawab = _panggil("/health", metode="GET")
    if kode != 200:
        print(f"Web API di {WEB_API_URL} tidak menjawab (kode {kode}). "
              "Jalankan uvicorn lebih dulu.")
        return 2
    _langkah("1", f"web API hidup di {WEB_API_URL}")

    init_db()
    with SessionLocal() as s:
        # Bersihkan sisa jalan uji sebelumnya. `telegram_id` unik, jadi baris lain yang
        # memegang ID ini akan menggagalkan penyiapan dengan pesan yang membingungkan.
        for d in s.scalars(select(Dosen).where(Dosen.telegram_id == ID_UJI)):
            if d.kode != KODE_UJI:
                d.telegram_id = None
        d = s.scalar(select(Dosen).where(Dosen.kode == KODE_UJI))
        if not d:
            d = Dosen(kode=KODE_UJI, nama="Dosen Uji Login Web")
            s.add(d)
        d.nama = "Dosen Uji Login Web"
        d.email = "uji.login.web@example.ac.id"
        d.prodi = "S1 Informatika"
        d.aktif = True
        d.telegram_id = ID_UJI
        s.commit()
    _langkah("2", f"dosen {KODE_UJI} disiapkan di basis data sidang, telegram_id {ID_UJI}")

    kode, tantangan = _panggil("/auth/telegram/challenges", {})
    if kode != 201:
        print(f"    GAGAL membuat challenge: {kode} {tantangan}")
        return 1
    tautan = tantangan["telegramUrl"]
    muatan_start = tautan.split("start=", 1)[1]
    if not muatan_start.startswith("web_"):
        print(f"    GAGAL: tautannya masih jalur lama, {tautan}")
        print("    Sebabnya hampir pasti SITA_SERVICE_TOKEN belum terbaca di sisi web.")
        return 1
    if tantangan["otp"]:
        print("    GAGAL: OTP masih ditampilkan, padahal jalur ini tidak memakainya.")
        return 1
    _langkah("3", f"web membuat permintaan login, tautannya ke @"
                  f"{tautan.split('t.me/')[1].split('?')[0]} dengan muatan web_...")

    akses = {"challengeId": tantangan["challengeId"],
             "browserToken": tantangan["browserToken"]}
    _, status = _panggil("/auth/telegram/challenges/status", akses)
    if status["status"] != "pending":
        print(f"    GAGAL: status awal seharusnya pending, dapat {status}")
        return 1
    _langkah("4", "status awal pending, browser mulai menunggu")

    balasan = tangani(ID_UJI, f"/start {muatan_start}")
    if "Masuk sebagai" not in balasan.teks:
        print(f"    GAGAL: bot menjawab lain.\n    {balasan.teks}")
        return 1
    _langkah("5", "bot dosen menerima ketukan dan memberi tahu web")

    _, status = _panggil("/auth/telegram/challenges/status", akses)
    if status["status"] != "verified" or status.get("lecturerCode") != KODE_UJI:
        print(f"    GAGAL: web belum menganggapnya terverifikasi, {status}")
        return 1
    _langkah("6", f"web melihat status verified atas nama {status['lecturerCode']}")

    kode, profil = _panggil("/auth/telegram/challenges/complete", akses)
    if kode != 200 or profil.get("lecturerCode") != KODE_UJI:
        print(f"    GAGAL menukar jadi session: {kode} {profil}")
        return 1
    _langkah("7", f"session terbentuk untuk {profil['name']}")

    kode, saya = _panggil("/me", metode="GET")
    if kode != 200 or saya.get("lecturerCode") != KODE_UJI:
        print(f"    GAGAL: /me tidak mengenali session, {kode} {saya}")
        return 1
    _langkah("8", f"/me menjawab {saya['name']} ({saya['lecturerCode']}), "
                  f"{saya.get('email')}")

    kode, _ = _panggil("/auth/telegram/challenges/complete", akses)
    if kode != 409:
        print(f"    GAGAL: challenge bekas masih bisa dipakai lagi (kode {kode})")
        return 1
    _langkah("9", "challenge bekas ditolak kalau dicoba dua kali")

    balasan = tangani(ID_UJI + 1, "/start web_tokenpalsu")
    if "belum tertaut" not in balasan.teks:
        print(f"    GAGAL: akun asing seharusnya ditolak.\n    {balasan.teks}")
        return 1
    _langkah("10", "akun Telegram yang belum tertaut ditolak bot, tidak sampai ke web")

    with SessionLocal() as s:
        d = s.scalar(select(Dosen).where(Dosen.kode == KODE_UJI))
        if d:
            s.delete(d)
            s.commit()

    print("\nSEMUA LULUS. Alur login website lewat bot sidang jalan dari ujung ke ujung.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
