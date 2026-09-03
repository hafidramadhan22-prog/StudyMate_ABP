"""
The lecturer bot, run by us rather than through Hermes.

Hermes stays where it earns its keep: the admin bot, where the agent loop and tool
calling genuinely help. The lecturer side has no tools and no agent loop at all, so
Hermes was only ever a courier there, and its courier rules were costing us the thing
that matters most for lecturers: inline buttons attached to the message.

Hermes swallows callback queries whose data it does not recognise, so buttons routed
through it would render beautifully and do nothing when pressed. Running the bot
ourselves is both simpler and safer than reaching into Hermes internals for a hook
that could break on the next update.

Everything here is deterministic. The model is called in exactly one place, to turn a
free sentence into dates, and even that result is echoed back for confirmation before
it is stored.

Run:  python -m app.bot_dosen
"""
from __future__ import annotations

import json
import logging
import socket
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .config import TELEGRAM_BOT_TOKEN
from .db import init_db
from .dosen_bot import tangani

log = logging.getLogger("bot_dosen")
API = "https://api.telegram.org/bot"


def _panggil(metode: str, **muatan) -> dict:
    data = urllib.parse.urlencode(
        {k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
         for k, v in muatan.items() if v is not None}).encode()
    # getUpdates sengaja TIDAK dijejaki: ia memang menunggu lama, itu long polling, dan
    # mencatatnya akan menenggelamkan langkah yang benar-benar lambat.
    from .jejak import jejak
    nama = "telegram" if metode != "getUpdates" else "polling"
    alamat = f"{API}{TELEGRAM_BOT_TOKEN}/{metode}"
    with jejak(nama), urllib.request.urlopen(alamat, data=data, timeout=70) as r:
        return json.load(r)


def _papan(tombol) -> dict | None:
    """Inline keyboard. Callback data is a short verb, never free text."""
    if not tombol:
        return None
    return {"inline_keyboard": [[{"text": t, "callback_data": f"d:{a}"} for t, a in baris]
                                for baris in tombol]}


def _balas(chat_id: int, r, ubah_pesan_id: int | None = None) -> None:
    """Send the reply, or edit the message the button was attached to.

    Editing in place is what makes a menu feel like a menu instead of a growing wall
    of chat. A lecturer opening this bot twice a year should see one screen that
    changes, not a transcript to scroll through.
    """
    papan = _papan(r.tombol)
    if ubah_pesan_id:
        try:
            _panggil("editMessageText", chat_id=chat_id, message_id=ubah_pesan_id,
                     text=r.teks, reply_markup=papan)
            return
        except Exception:
            pass          # message too old or unchanged, fall back to a new one
    _panggil("sendMessage", chat_id=chat_id, text=r.teks, reply_markup=papan)


# Empat antrean, masing masing satu utas, dosen dipetakan ke antrean lewat id-nya.
#
# Kenapa bukan satu utas seperti dulu: satu kalimat bebas menunggu model 2,7 detik, dan
# selama itu SEMUA orang lain menunggu. Sesudah blast, 183 dosen menjawab dalam rentang
# waktu yang sama, dan yang terakhir menunggu sembilan menit untuk sesuatu yang butuh
# tiga detik.
#
# Kenapa bukan kolam utas biasa: dua pesan dari orang yang SAMA harus dikerjakan urut.
# Percakapan di sini punya keadaan, "isi" lalu kalimatnya, dan mengerjakan keduanya
# bersamaan akan menyimpan jawaban ke mode yang belum sempat disetel. Satu utas per
# antrean menjaga urutan itu tanpa satu pun kunci.
#
# Empat, bukan dua puluh, karena SQLite hanya punya satu penulis pada satu waktu, dan
# antrean yang lebih banyak cuma memindahkan antriannya ke sana.
_ANTREAN = [ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"dosen{i}")
            for i in range(4)]


def _kerjakan(u: dict) -> None:
    """Kirim satu update ke antrean pemiliknya. Tidak pernah menunggu hasilnya."""
    asal = ((u.get("callback_query") or u.get("message") or
             u.get("edited_message") or {}).get("from") or {})
    uid = int(asal.get("id") or 0)
    _ANTREAN[uid % len(_ANTREAN)].submit(_jalankan_aman, u, uid)


def _jalankan_aman(u: dict, uid: int) -> None:
    from .jejak import mulai as jejak_mulai, ringkas
    jejak_mulai()
    t0 = time.time()
    try:
        tangani_update(u)
    except Exception:
        log.exception("gagal menangani update, dilewati")
    lama = time.time() - t0
    # Diukur, bukan ditebak. Butir 12 dilaporkan tanpa satu angka pun tentang di mana
    # waktunya habis, dan tanpa angka perbaikannya cuma tebakan yang kelihatan sibuk.
    # Rinciannya ikut, karena total tanpa rincian cuma memberi tahu ADA yang lambat.
    # 18 Agustus empat tersangka diperiksa satu per satu dan keempatnya meleset; lihat
    # `jejak.py`. `lain` yang besar berarti probenya dipasang di tempat yang salah.
    if lama > 2:
        log.warning("update dari %s makan %.1f detik%s", uid, lama, ringkas(lama))
    else:
        log.info("update dari %s selesai %.2f detik%s", uid, lama, ringkas(lama))


def _tutup_antrean() -> None:
    for a in _ANTREAN:
        a.shutdown(wait=True)


def tangani_update(u: dict) -> None:
    cq = u.get("callback_query")
    if cq:
        data = (cq.get("data") or "")
        pesan = cq.get("message") or {}
        chat_id = (pesan.get("chat") or {}).get("id")
        uid = (cq.get("from") or {}).get("id")
        # Acknowledge first: without this Telegram shows a spinner on the button
        # until it times out, which reads as a broken bot.
        try:
            _panggil("answerCallbackQuery", callback_query_id=cq["id"])
        except Exception:
            pass
        if not chat_id or not uid or not data.startswith("d:"):
            return
        r = tangani(int(uid), data[2:])
        if r.ditangani:
            _balas(int(chat_id), r, ubah_pesan_id=pesan.get("message_id"))
        return

    m = u.get("message") or u.get("edited_message")
    if not m:
        return
    chat_id = (m.get("chat") or {}).get("id")
    uid = (m.get("from") or {}).get("id")
    teks = m.get("text") or ""
    if not chat_id or not uid:
        return
    # Tanda hidup, dikirim sebelum kerjanya dimulai. Kalimat bebas dosen dijawab lewat
    # model, dan panggilannya terukur 2,1 sampai 2,7 detik: tiga detik layar diam tanpa
    # satu tanda pun adalah bot yang tampak mati, dan orang mengirim ulang pesannya.
    # Gagal di sini tidak boleh menghentikan apa pun, ini cuma hiasan.
    try:
        _panggil("sendChatAction", chat_id=chat_id, action="typing")
    except Exception:
        pass
    r = tangani(int(uid), teks)
    if r.ditangani:
        _balas(int(chat_id), r)
    else:
        # No agent behind this bot on purpose: saying so is better than improvising.
        _balas(int(chat_id), type(r)(
            "Mohon maaf, saya hanya menangani pengisian ketersediaan sidang.\n\n"
            "Silakan tekan Menu utama di bawah, atau hubungi admin prodi untuk "
            "keperluan lain.",
            tombol=[[("Menu utama", "menu")]]))


# Registered with Telegram so they appear under the blue Menu button. A command a
# lecturer cannot discover may as well not exist, and these people open the bot twice
# a year with no memory of what it accepts.
PERINTAH = [
    ("start", "Menu utama"),
    ("menu", "Menu utama"),
    ("isi", "Isi waktu tidak dapat hadir"),
    ("jawaban", "Lihat semua jawaban saya"),
    ("jadwal", "Jadwal sidang saya"),
    ("periode", "Tanggal periode sidang"),
    ("siapa", "Akun ini terhubung sebagai siapa"),
    ("lepas", "Lepaskan tautan akun ini"),
    ("bantuan", "Panduan singkat"),
    ("admin", "Hubungi admin prodi"),
]


def _daftarkan_perintah() -> None:
    try:
        _panggil("setMyCommands",
                 commands=[{"command": c, "description": d} for c, d in PERINTAH])
    except Exception:
        # Cosmetic: the bot works without the menu, so a failure here must not stop it.
        log.warning("gagal mendaftarkan daftar perintah ke Telegram")


def jalan() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN belum diisi di .env")
    init_db()
    me = _panggil("getMe")["result"]
    _daftarkan_perintah()
    print(f"Bot dosen jalan: @{me['username']}. Tekan Ctrl+C untuk berhenti.")

    offset = None
    while True:
        try:
            r = _panggil("getUpdates", offset=offset, timeout=50,
                         allowed_updates=["message", "edited_message", "callback_query"])
            for u in r.get("result", []):
                offset = u["update_id"] + 1
                _kerjakan(u)
        except KeyboardInterrupt:
            print("\nberhenti.")
            _tutup_antrean()
            return
        except Exception as e:
            # Never die on a network hiccup: a lecturer bot that stops answering is
            # indistinguishable from a lecturer who never replied.
            #
            # Timeout baca DIPISAHKAN dari galat lain, dan itu yang Iqbal lihat di log
            # (butir 12). Long polling memang menahan sambungan sampai 50 detik, jadi
            # sambungan yang terputus di tengahnya adalah kejadian biasa, bukan tanda
            # ada yang rusak. Menidurkannya 5 detik berarti lima detik bot benar-benar
            # tidak mendengarkan, untuk sesuatu yang jalan keluarnya justru menyambung
            # lagi secepatnya.
            if isinstance(e, (TimeoutError, socket.timeout)) or "timed out" in str(e):
                log.info("getUpdates habis waktu, menyambung lagi")
                continue
            log.warning("getUpdates gagal (%s), coba lagi", e)
            time.sleep(5)


def _uji() -> None:
    """Uji antreannya, tanpa Telegram dan tanpa basis data.

    Dua sifat yang harus benar bersamaan, dan keduanya mudah rusak diam-diam:
    urut untuk satu orang, sejajar untuk orang berbeda.
    """
    import threading

    urutan, mulai_bareng = [], []
    kunci = threading.Lock()

    def palsu(u, uid):
        n = u["catatan"]
        with kunci:
            mulai_bareng.append((uid, time.time()))
        time.sleep(0.15)
        with kunci:
            urutan.append((uid, n))

    asli, globals()["_jalankan_aman"] = _jalankan_aman, palsu
    try:
        # Satu dosen, lima pesan berturut turut. Harus keluar 1,2,3,4,5.
        for n in range(1, 6):
            _kerjakan({"message": {"from": {"id": 500}}, "catatan": n})
        # Tiga dosen di antrean 1, 2, dan 3, dikirim bersamaan. Antrean 0 sengaja
        # dilewati: di sana sudah ada lima pesan dosen tadi, dan orang keempat yang
        # jatuh ke antrean yang sama memang menunggu. Itu batas yang disengaja dari
        # membagi empat, bukan cacat: yang dijaga urutannya, bukan keadilannya.
        for uid in (601, 602, 603):
            _kerjakan({"message": {"from": {"id": uid}}, "catatan": 0})
        for a in _ANTREAN:
            a.shutdown(wait=True)
    finally:
        globals()["_jalankan_aman"] = asli

    satu = [n for uid, n in urutan if uid == 500]
    assert satu == [1, 2, 3, 4, 5], f"pesan satu dosen keluar tidak urut: {satu}"

    lain = [t for uid, t in mulai_bareng if uid != 500]
    assert len(lain) == 3
    # Sejajar berarti keempatnya mulai dalam satu jendela yang jauh lebih pendek
    # daripada bila dikerjakan berurutan (3 x 0,15 detik).
    assert max(lain) - min(lain) < 0.3, \
        f"dosen berbeda ternyata masih antre: rentang mulai {max(lain) - min(lain):.2f}s"
    print("OK, urut per dosen, sejajar antar dosen")


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if "--uji" in sys.argv:
        _uji()
    else:
        jalan()
