"""
Login website rapat memakai identitas dosen yang sudah terbukti di Telegram.

MASALAHNYA. Web rapat milik Hafid punya login sendiri: dosen mengetik kode 3 huruf lalu
OTP enam angka yang tampil di browser. Kode dosen bukan rahasia, ia tercetak di sheet dan
di jadwal, jadi yang benar-benar membuktikan identitas cuma OTP itu, dan OTP itu lahir
dari browser yang sama yang sedang minta masuk.

Sistem sidang sudah punya bukti yang lebih kuat dan sudah dipakai sungguhan:
`Dosen.telegram_id` terisi hanya sesudah dosen lulus verifikasi lewat OTP ke alamat email
resminya, atau lewat tautan sekali pakai yang dikirim ke alamat itu. Jadi begitu bot tahu
sebuah pesan datang dari `telegram_id` tertentu, ia sudah tahu dosen mana itu, dengan
bukti yang tidak perlu diulang.

BENTUK YANG DIPILIH, dan kenapa bukan yang tertulis di rancangan awal. Dokumen
`WEB-TELEGRAM-SINKRON.md` sempat menyebut satu tabel `login_web` plus tiga endpoint di
sisi kita. Waktu kodenya dibaca sungguhan, itu ternyata membangun ulang yang sudah ada:
web sudah punya tabel challenge, endpoint status, penukaran session, `/me`, dan seluruh
dashboard yang berdiri di atas session itu. Menaruh session kedua di sisi kita berarti
dosen punya dua session untuk satu orang, dan halaman rapat tetap tidak bisa dibuka
karena datanya memang ada di sana.

Jadi arahnya dibalik, dan hasilnya jauh lebih kecil:

    web    membuat permintaan login, memegang session, punya /me      (sudah ada)
    bot    memberi tahu "yang mengetuk tautan ini dosen KODE"         (berkas ini)

Nol tabel baru, nol endpoint baru di sisi sidang.

ALURNYA, dan satu-satunya bagian yang berjalan di sini adalah langkah 3.

    1. dosen menekan "Masuk lewat Telegram" di web
    2. web membuat challenge, membuka t.me/<bot dosen>?start=web_<token>
    3. dosen mengetuk. Bot mengenali telegram_id-nya, lalu memberi tahu web
    4. web melihat status verified, menukarnya jadi session, dashboard terbuka

YANG DIJAGA DI SINI:

    dosen tidak dikenal   ditolak, dan disebutkan cara menaut lebih dulu
    dosen nonaktif        ditolak
    tidak ada token       ditolak
    web mati atau lambat  ditolak dengan pesan yang menyebut sebabnya, bukan diam

Satu hal yang SENGAJA tidak dilakukan: menaut akun. Kalau `telegram_id` pengetuk belum
dikenal, berkas ini tidak menawarkan menaut sambil jalan. Menaut menuntut bukti email,
dan menyelipkannya ke dalam alur login web berarti membuat pintu kedua yang lebih longgar
menuju hal yang sama. Dosen diarahkan ke jalur penautan yang sudah ada, lalu kembali.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from sqlalchemy import select

from .config import WEB_API_TOKEN, WEB_API_URL, web_siap
from .db import SessionLocal
from .models import AuditLog, Dosen

AWALAN = "web_"
JALUR = "/integrations/sita/telegram-login/verify"

# Dosen sedang menunggu di depan layar sambil memegang telepon. Sepuluh detik sudah
# terasa lama, dan menunggu lebih lama tidak membuat web yang mati jadi hidup.
BATAS_DETIK = 10

_BELUM_TERTAUT = (
    "Akun Telegram ini belum tertaut ke dosen mana pun, jadi saya belum bisa "
    "memastikan Anda siapa.\n\n"
    "Tautkan dulu lewat bot ini: kirim kode dosen Anda (3 huruf), lalu masukkan "
    "kode yang saya kirim ke email resmi Anda. Sesudah itu ulangi masuk dari website."
)


def _kirim(muatan: dict) -> tuple[bool, str]:
    """Beri tahu web bahwa satu permintaan login sudah terbukti. True kalau web menerima.

    Galat jaringan TIDAK dilempar ke atas. Yang memanggil fungsi ini adalah penangan
    pesan Telegram, dan pengecualian di sana menghasilkan bot yang diam sama sekali,
    yang bagi dosen tidak bisa dibedakan dari bot mati.
    """
    permintaan = urllib.request.Request(
        WEB_API_URL + JALUR,
        data=json.dumps(muatan).encode(),
        headers={"Content-Type": "application/json", "X-SiTa-Token": WEB_API_TOKEN},
        method="POST",
    )
    try:
        with urllib.request.urlopen(permintaan, timeout=BATAS_DETIK) as r:
            jawab = json.loads(r.read() or b"{}")
        return True, jawab.get("pesan") or "Berhasil."
    except urllib.error.HTTPError as e:
        # Web menjawab, dan jawabannya penolakan. Alasannya berasal dari web dan
        # biasanya sudah berbentuk kalimat untuk dosen, misalnya tautan kedaluwarsa.
        try:
            isi = json.loads(e.read() or b"{}")
            alasan = isi.get("detail") or isi.get("pesan") or ""
        except Exception:
            alasan = ""
        return False, alasan or f"Website menolak permintaan ini (kode {e.code})."
    except Exception as e:
        return False, ("Website rapat sedang tidak bisa dihubungi, jadi masuknya belum "
                       f"bisa diselesaikan. Coba lagi sebentar lagi. ({type(e).__name__})")


def masuk(telegram_id: int, muatan: str) -> tuple[bool, str]:
    """Kerjakan `web_<token>` dari deep link. Kembalikan (berhasil, kalimat untuk dosen).

    Tidak pernah melempar pengecualian: seluruh jalan gagal punya kalimatnya sendiri.
    """
    token = (muatan or "")[len(AWALAN):].strip()
    if not token:
        return False, "Tautan masuk website ini tidak lengkap. Ulangi dari halaman login."
    if not web_siap():
        return False, ("Masuk lewat website belum disiapkan di sistem ini. "
                       "Hubungi admin, dan sementara ini pakai bot saja.")

    with SessionLocal() as s:
        d = s.scalar(select(Dosen).where(Dosen.telegram_id == telegram_id))
        if not d:
            return False, _BELUM_TERTAUT
        if not d.aktif:
            return False, ("Akun dosen Anda tercatat tidak aktif, jadi tidak bisa "
                           "dipakai masuk website. Hubungi admin prodi.")
        muatan_kirim = {
            "token": token,
            "telegramUserId": str(telegram_id),
            "kode": d.kode,
            "nama": d.nama,
            "email": d.email or "",
            "prodi": d.prodi or "",
        }
        kode, nama = d.kode, d.nama

    ok, kabar = _kirim(muatan_kirim)

    # Dicatat SESUDAH web menjawab, dan hasilnya ikut dicatat. Catatan "login berhasil"
    # yang ditulis sebelum webnya menjawab akan berbohong tiap kali webnya menolak.
    with SessionLocal() as s:
        s.add(AuditLog(aktor=f"dosen:{kode}", aksi="login_web",
                       detail={"berhasil": ok, "kabar": kabar[:200]}))
        s.commit()

    if not ok:
        return False, kabar
    return True, (f"Masuk sebagai <b>{nama}</b> ({kode}).\n\n"
                  "Halaman website sudah terbuka sendiri. Anda bisa menutup chat ini.")


def _uji() -> None:
    """Uji tanpa jaringan dan tanpa Telegram: server HTTP tiruan di localhost.

    Yang dibuktikan bukan "tidak ada galat" melainkan empat hal yang bisa salah diam
    diam: muatan yang dikirim benar isinya, dosen tak dikenal ditolak SEBELUM apa pun
    dikirim, penolakan web sampai apa adanya ke dosen, dan web mati tidak membuat bot
    melempar pengecualian.
    """
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from . import config as cfg
    from .db import init_db
    from .models import Dosen as D

    diterima: list[dict] = []
    jawaban = {"kode": 200, "isi": {"pesan": "ok"}}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *_a):
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            badan = json.loads(self.rfile.read(n) or b"{}")
            diterima.append({"jalur": self.path, "rahasia": self.headers.get("X-SiTa-Token"),
                             **badan})
            b = json.dumps(jawaban["isi"]).encode()
            self.send_response(jawaban["kode"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    global WEB_API_URL, WEB_API_TOKEN
    asli = (cfg.WEB_API_URL, cfg.WEB_API_TOKEN)
    WEB_API_URL = cfg.WEB_API_URL = f"http://127.0.0.1:{srv.server_port}"
    WEB_API_TOKEN = cfg.WEB_API_TOKEN = "rahasia-uji"

    init_db()
    ID_ADA, ID_ASING, ID_MATI = 9_000_000_001, 9_000_000_002, 9_000_000_003
    with SessionLocal() as s:
        for tid in (ID_ADA, ID_ASING, ID_MATI):
            for d in s.scalars(select(D).where(D.telegram_id == tid)):
                d.telegram_id = None
        s.commit()
        uji = s.scalar(select(D).where(D.kode == "UJI"))
        if not uji:
            uji = D(kode="UJI", nama="Dosen Uji", email="uji@example.ac.id")
            s.add(uji)
        uji.telegram_id, uji.aktif, uji.nama = ID_ADA, True, "Dosen Uji"
        mati = s.scalar(select(D).where(D.kode == "UJX"))
        if not mati:
            mati = D(kode="UJX", nama="Dosen Nonaktif", email="ujx@example.ac.id")
            s.add(mati)
        mati.telegram_id, mati.aktif = ID_MATI, False
        s.commit()

    ok, kabar = masuk(ID_ADA, "web_TOKEN123")
    assert ok, kabar
    assert "Dosen Uji" in kabar and "UJI" in kabar, kabar
    assert len(diterima) == 1, diterima
    kirim = diterima[0]
    assert kirim["jalur"] == JALUR, kirim["jalur"]
    assert kirim["rahasia"] == "rahasia-uji", "rahasia bersama tidak ikut terkirim"
    assert kirim["token"] == "TOKEN123", kirim
    assert kirim["kode"] == "UJI" and kirim["telegramUserId"] == str(ID_ADA), kirim
    print("OK  dosen tertaut: muatan benar, rahasia terkirim, dosen dapat kabar berhasil")

    ok, kabar = masuk(ID_ASING, "web_TOKEN123")
    assert not ok and "belum tertaut" in kabar
    assert len(diterima) == 1, "dosen tak dikenal TIDAK BOLEH sampai terkirim ke web"
    print("OK  dosen tak dikenal ditolak sebelum apa pun dikirim keluar")

    ok, kabar = masuk(ID_MATI, "web_TOKEN123")
    assert not ok and "tidak aktif" in kabar, kabar
    assert len(diterima) == 1, "dosen nonaktif tidak boleh terkirim ke web"
    print("OK  dosen nonaktif ditolak, dan juga tidak terkirim")

    ok, kabar = masuk(ID_ADA, "web_")
    assert not ok and "tidak lengkap" in kabar, kabar
    assert len(diterima) == 1
    print("OK  token kosong ditolak")

    jawaban["kode"], jawaban["isi"] = 409, {"detail": "Permintaan login sudah kedaluwarsa."}
    ok, kabar = masuk(ID_ADA, "web_KADALUARSA")
    assert not ok and "kedaluwarsa" in kabar, kabar
    print("OK  penolakan web sampai apa adanya ke dosen")

    srv.shutdown()
    ok, kabar = masuk(ID_ADA, "web_TOKEN123")
    assert not ok and "tidak bisa dihubungi" in kabar, kabar
    print("OK  web mati: ditolak dengan sebabnya, dan tidak melempar pengecualian")

    WEB_API_URL, WEB_API_TOKEN = cfg.WEB_API_URL, cfg.WEB_API_TOKEN = asli
    with SessionLocal() as s:
        for k in ("UJI", "UJX"):
            d = s.scalar(select(D).where(D.kode == k))
            if d:
                s.delete(d)
        s.commit()
    print("\nSEMUA LULUS")


if __name__ == "__main__":
    _uji()
