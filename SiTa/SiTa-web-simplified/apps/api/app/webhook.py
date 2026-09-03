"""
Bot dosen sebagai layanan HTTP, supaya Cloud Run boleh menidurkan kontainernya.

Ini yang membuat angka Rp 0 di RAB berdiri. Cloud Run menagih per detik kontainer hidup
dan mematikannya saat sepi, tapi itu mustahil selama bot yang bertanya terus ke Telegram:

    polling   bot bertanya tiap saat       -> kontainer wajib hidup 24 jam
    webhook   Telegram yang menghubungi    -> kontainer hidup hanya saat dipakai

Selisihnya, dengan volume kita, Rp 0 lawan Rp 35 juta setahun.

**Polling TIDAK dihapus dan tetap jadi bawaan.** Di laptop tidak ada alamat HTTPS publik,
jadi polling memang pilihan yang benar di sana, dan Iqbal masih memakainya untuk demo.
Yang ini jalur kedua yang menyala di tempat yang punya HTTPS.

Keduanya memakai `bot_dosen._kerjakan` yang sama persis, jadi tidak ada satu pun perilaku
percakapan yang berbeda antara dijalankan di laptop dan di Cloud Run. Itu disengaja:
dua salinan logika bot yang harus dijaga tetap sama adalah cara paling mudah membuat
laptop dan produksi diam-diam berbeda.

Jalankan sendiri:  python -m app.webhook
Daftarkan ke Telegram:  python -m app.webhook --daftarkan https://alamat-anda/webhook/telegram
Lepaskan lagi:          python -m app.webhook --lepas
"""
from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .bot_dosen import _kerjakan
from .config import TELEGRAM_BOT_TOKEN
from .db import init_db

log = logging.getLogger("webhook")

# Cloud Run memberi tahu port yang harus didengarkan lewat $PORT, dan kontainer yang
# mendengarkan di port lain dianggap gagal start tanpa pesan yang jelas.
PORT = int(os.environ.get("PORT") or 8443)

# Telegram mengirimkan nilai ini di header tiap permintaan, kalau disetel waktu
# mendaftarkan webhook. Tanpa memeriksanya, siapa pun yang menebak alamatnya bisa
# mengirim update palsu, dan bot akan memperlakukannya sebagai pesan dosen sungguhan:
# menjawab kendala, menerima sidang, mengubah ketersediaan orang. Jadi tanpa secret,
# layanan ini menolak jalan sama sekali.
SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET") or ""

JALUR = "/webhook/telegram"

# 1 MB. Update Telegram terbesar yang pernah kita lihat jauh di bawah ini, dan batas
# ini yang menahan satu permintaan besar dari orang asing memakan memori kontainer.
BATAS_BADAN = 1024 * 1024


class _Penangan(BaseHTTPRequestHandler):
    # Diam. Bawaannya menulis satu baris ke stderr tiap permintaan, termasuk tiap ping
    # kesehatan tiap lima menit, dan itu menenggelamkan log yang sebenarnya berguna.
    def log_message(self, *_a):
        pass

    def _jawab(self, kode: int, teks: str = "") -> None:
        badan = teks.encode()
        self.send_response(kode)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(badan)))
        self.end_headers()
        self.wfile.write(badan)

    def do_GET(self) -> None:
        # Dipakai Cloud Run untuk memastikan kontainernya hidup, dan Cloud Scheduler
        # untuk menahannya tetap hangat selama musim sidang.
        if self.path.rstrip("/") in ("/health", "/healthz", ""):
            self._jawab(200, "ok")
        else:
            self._jawab(404, "not found")

    def do_POST(self) -> None:
        # Badan permintaan SELALU dibaca lebih dulu, termasuk saat hendak ditolak.
        #
        # Menutup sambungan yang masih menyisakan data masuk membuat Windows mengirim
        # RST, bukan FIN, dan sisi seberang lalu melihat sambungannya diputus paksa
        # alih-alih membaca 403 yang sebenarnya sudah kita kirim. Terlihat sebagai 3
        # dari 30 jalan uji yang gagal, dan yang gagal selalu permintaan BERIKUTNYA,
        # bukan yang ditolak, jadi mudah sekali salah dibaca sebagai kesalahan lain.
        # Di produksi yang melihatnya Telegram, dan yang dilihatnya bukan penolakan
        # kita melainkan sambungan yang putus.
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        # Update Telegram paling besar pun jauh di bawah ini. Yang lebih besar bukan
        # dari Telegram, jadi tidak dibaca sampai habis dan memang tidak perlu.
        mentah = self.rfile.read(n) if 0 < n <= BATAS_BADAN else b""

        if self.path.rstrip("/") != JALUR:
            self._jawab(404, "not found")
            return
        if SECRET and self.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
            # Tidak menyebutkan apa yang salah. Pengirimnya bukan Telegram, dan
            # memberi tahu penebak bahwa secretnya salah membantu dia menebak lagi.
            log.warning("permintaan tanpa secret yang benar ditolak")
            self._jawab(403, "forbidden")
            return
        try:
            u = json.loads(mentah or b"{}")
        except Exception:
            # 200, bukan 400. Telegram MENGULANG kiriman yang tidak dijawab 2xx, jadi
            # satu badan rusak akan diulang terus sampai kedaluwarsa. Yang rusak tidak
            # akan jadi benar bila dikirim lagi.
            log.warning("badan permintaan tidak bisa dibaca, dilewati")
            self._jawab(200, "ok")
            return

        # Dijawab SEBELUM dikerjakan. `_kerjakan` menaruh update ke antreannya lalu
        # kembali seketika, tapi urutannya tetap penting: Telegram menunggu jawaban, dan
        # jawaban yang lambat membuatnya mengirim ulang update yang sama.
        self._jawab(200, "ok")
        try:
            _kerjakan(u)
        except Exception:
            log.exception("gagal menyalurkan update")


def _panggil(metode: str, **muatan) -> dict:
    data = urllib.parse.urlencode(
        {k: v for k, v in muatan.items() if v is not None}).encode()
    with urllib.request.urlopen(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{metode}",
            data=data, timeout=30) as r:
        return json.load(r)


def daftarkan(alamat: str) -> str:
    """Beri tahu Telegram ke mana update dikirim. Mematikan polling dengan sendirinya."""
    if not SECRET:
        raise SystemExit(
            "TELEGRAM_WEBHOOK_SECRET belum diisi.\n"
            "Tanpa itu siapa pun yang menebak alamatnya bisa mengirim pesan palsu "
            "atas nama dosen mana pun. Isi dulu, baru daftarkan.")
    h = _panggil("setWebhook", url=alamat, secret_token=SECRET,
                 # Update yang menumpuk selama bot mati TIDAK dibuang. Dosen yang
                 # menjawab saat deploy sedang berjalan tidak boleh jawabannya hilang.
                 drop_pending_updates="false",
                 allowed_updates=json.dumps(
                     ["message", "edited_message", "callback_query"]))
    return f"setWebhook: {h.get('description') or h}"


def lepas() -> str:
    """Kembalikan bot ke polling. Dipakai kalau deploy dibatalkan."""
    h = _panggil("deleteWebhook", drop_pending_updates="false")
    return f"deleteWebhook: {h.get('description') or h}"


def jalan() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN belum diisi di .env")
    if not SECRET:
        raise SystemExit(
            "TELEGRAM_WEBHOOK_SECRET belum diisi.\n"
            "Layanan ini menolak jalan tanpa secret, karena alamatnya publik dan "
            "tanpa pemeriksaan itu siapa pun bisa mengirim update palsu.")
    init_db()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), _Penangan)
    print(f"Webhook bot dosen mendengarkan di :{PORT}{JALUR}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nberhenti.")
    finally:
        from .bot_dosen import _tutup_antrean
        _tutup_antrean()


def _uji() -> None:
    """Uji sendiri, tanpa Telegram dan tanpa jaringan keluar.

    Yang diuji tiga hal yang kalau salah tidak akan kelihatan sampai produksi:
    secret yang menjaga pintunya, jawaban 200 yang mencegah Telegram mengulang, dan
    update yang benar-benar sampai ke antrean bot.
    """
    import threading
    import time
    import urllib.error

    global SECRET
    SECRET = "rahasia-uji"
    masuk = []
    # Ditambal lewat globals() modul INI, bukan lewat `import app.webhook`. Dijalankan
    # dengan `python -m`, berkas ini hidup dua kali dengan nama berbeda (`__main__` dan
    # `app.webhook`), dan menambal yang satu tidak terlihat oleh yang lain. Uji pertama
    # lulus semua pemeriksaan secretnya lalu gagal di baris terakhir karena itu.
    asli = globals()["_kerjakan"]
    globals()["_kerjakan"] = lambda u: masuk.append(u)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Penangan)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    def kirim(jalur, badan=None, secret=None, metode="POST"):
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{jalur}",
            data=json.dumps(badan).encode() if badan is not None else None,
            method=metode)
        if secret:
            req.add_header("X-Telegram-Bot-Api-Secret-Token", secret)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    try:
        assert kirim("/health", metode="GET") == 200, "health harus 200"

        # Tanpa secret, dan dengan secret yang salah. Keduanya harus ditolak, karena
        # yang lolos di sini bisa menjawab kendala atas nama dosen mana pun.
        pesan = {"message": {"from": {"id": 42}, "text": "halo"}}
        assert kirim(JALUR, pesan) == 403, "tanpa secret harus ditolak"
        assert kirim(JALUR, pesan, "salah") == 403, "secret salah harus ditolak"
        assert not masuk, "update yang ditolak tidak boleh sampai ke bot"

        # Penolakannya harus benar-benar SAMPAI, bukan cuma dikirim. Kalau badan
        # permintaan tidak dibaca sebelum sambungan ditutup, Windows mengirim RST dan
        # yang diterima seberang sambungan putus, bukan 403 ini.
        req = urllib.request.Request(f"http://127.0.0.1:{port}{JALUR}",
                                     data=json.dumps(pesan).encode(), method="POST")
        try:
            urllib.request.urlopen(req, timeout=5)
            raise AssertionError("tanpa secret harus ditolak")
        except urllib.error.HTTPError as e:
            assert e.code == 403 and e.read() == b"forbidden", e.code

        assert kirim(JALUR, pesan, SECRET) == 200, "secret benar harus diterima"

        # Ditunggu, bukan langsung diperiksa. `do_POST` sengaja menjawab 200 LEBIH DULU
        # baru menyalurkan updatenya, jadi saat urlopen kembali, thread penangannya
        # bisa jadi belum sampai ke `_kerjakan`. Diperiksa seketika, uji ini kadang
        # lulus kadang tidak, dan yang lebih menyesatkan: kegagalannya menaruh kembali
        # `_kerjakan` yang asli lewat `finally` selagi thread itu masih jalan, jadi
        # update ujinya betul-betul masuk ke antrean bot sungguhan.
        batas = time.time() + 5
        while not masuk and time.time() < batas:
            time.sleep(0.01)
        assert masuk == [pesan], f"update tidak sampai ke bot: {masuk}"

        # Badan rusak dijawab 200, BUKAN 400. Telegram mengulang kiriman yang tidak
        # dijawab 2xx, dan badan rusak tidak akan jadi benar kalau dikirim lagi.
        req = urllib.request.Request(f"http://127.0.0.1:{port}{JALUR}",
                                     data=b"bukan json", method="POST")
        req.add_header("X-Telegram-Bot-Api-Secret-Token", SECRET)
        with urllib.request.urlopen(req, timeout=5) as r:
            assert r.status == 200, "badan rusak harus tetap dijawab 200"

        assert kirim("/webhook/salah", pesan, SECRET) == 404
    finally:
        globals()["_kerjakan"] = asli
        srv.shutdown()

    print("OK, secret menjaga pintunya, update sampai ke bot, badan rusak tidak diulang")


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if "--daftarkan" in sys.argv:
        print(daftarkan(sys.argv[sys.argv.index("--daftarkan") + 1]))
    elif "--lepas" in sys.argv:
        print(lepas())
    elif "--uji" in sys.argv:
        _uji()
    else:
        jalan()
