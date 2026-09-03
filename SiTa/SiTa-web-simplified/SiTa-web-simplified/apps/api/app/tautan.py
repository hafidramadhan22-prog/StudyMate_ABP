"""
Deep link: satu ketukan di email, akun Telegram dosen tertaut.

Jalur yang ada sekarang menuntut dosen mengetik kode 3 huruf, menunggu email, lalu
mengetik 6 angka. Tiga langkah, dua di antaranya berpindah aplikasi, dan setiap langkah
adalah tempat orang berhenti. Iqbal memintanya dihapus (temuan demo butir 1): dosen dapat
email berisi tautan, mengetuknya, selesai.

YANG DIPERTUKARKAN, dan ini harus disebut terang terangan. Token di dalam tautan itu
setara kunci: siapa pun yang bisa membaca email tersebut bisa menjawab atas nama dosen
itu. Jalur kode plus OTP menuntut dua hal, akses email DAN pengetahuan kodenya; jalur ini
menuntut satu. Iqbal memilihnya dengan sadar 12 Agustus, dengan dua pagar:

    sekali pakai        token hangus begitu diketuk, ketukan kedua ditolak
    hangus tujuh hari   tautan lama di kotak masuk tidak hidup selamanya

Jalur kode plus OTP TIDAK dihapus. Dosen yang tautannya kedaluwarsa, sudah terpakai, atau
emailnya tidak pernah sampai tetap bisa lewat sana, dan setiap penolakan di sini
menyebutkan jalan itu. Menutup satu satunya pintu cadangan demi kenyamanan pintu utama
adalah cara membuat orang terkunci di luar.
"""
from __future__ import annotations

import secrets
import ssl
import os
import smtplib
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage

from sqlalchemy import select

from .config import (KONTAK_ADMIN, SMTP_DARI, SMTP_HOST, SMTP_PASS, SMTP_PORT,
                     SMTP_USER, TELEGRAM_BOT_TOKEN, smtp_siap)
from .db import SessionLocal, init_db
from .models import AuditLog, Dosen, Periode, Tautan

BERLAKU = timedelta(days=7)


def _nama_bot() -> str:
    """Username bot, ditanyakan ke Telegram dan diingat selama proses hidup.

    Tidak disimpan di .env karena satu nilai yang bisa ditanyakan tidak perlu jadi satu
    baris konfigurasi lagi yang bisa salah ketik dan tidak ada yang tahu sampai ada
    dosen menerima tautan ke bot yang tidak ada.

    Alasan itu benar SELAMA cuma ada satu bot, dan patah sejak ada dua.

    Di GCP, MCP server ini hidup di sebelah bot ADMIN, jadi `TELEGRAM_BOT_TOKEN` di
    mesin itu adalah token admin. Ditanyakan ke Telegram, yang kembali nama bot admin,
    dan tautannya akan mengirim dosen ke bot yang salah. Itu lebih buruk daripada gagal,
    karena kelihatan berhasil.

    Jadi `NAMA_BOT_DOSEN` boleh diisi untuk memaksa nama yang benar. Diperiksa lebih
    dulu supaya salah ketik tidak diam: kalau isinya diawali "@" atau memuat spasi, itu
    ditolak, bukan dipakai. Kalau kosong, perilakunya persis seperti sebelumnya.
    """
    if getattr(_nama_bot, "_ingat", None):
        return _nama_bot._ingat
    paksa = (os.environ.get("NAMA_BOT_DOSEN") or "").strip()
    if paksa:
        if paksa.startswith("@") or " " in paksa or "/" in paksa:
            raise SystemExit(
                f"NAMA_BOT_DOSEN={paksa!r} tidak berbentuk username bot.\n"
                "Isi namanya saja, tanpa @ dan tanpa alamat lengkap, misal sita_chatbot.")
        _nama_bot._ingat = paksa
        return paksa
    if not TELEGRAM_BOT_TOKEN:
        return ""
    with urllib.request.urlopen(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getMe", timeout=15) as r:
        import json
        _nama_bot._ingat = (json.load(r).get("result") or {}).get("username", "")
    return _nama_bot._ingat


def buat(s, kode: str, p: Periode) -> str:
    """Token baru untuk satu dosen di satu periode. Yang lama dibatalkan.

    Dibatalkan, bukan dibiarkan hidup berdampingan: dosen yang meminta tautan kedua
    karena yang pertama tidak sampai tidak boleh meninggalkan dua kunci beredar.
    """
    s.execute(
        Tautan.__table__.delete().where(
            (Tautan.dosen_kode == kode) & (Tautan.periode_id == p.id)
            & (Tautan.dipakai_at.is_(None))))
    t = Tautan(token=secrets.token_urlsafe(24), dosen_kode=kode, periode_id=p.id)
    s.add(t)
    return t.token


def _kirim_email(ke: str, nama: str, tautan: str, p: Periode) -> None:
    """Kirim suratnya. Melempar bila gagal, karena gagal yang diam terlihat seperti berhasil."""
    from .blast import _batas
    m = EmailMessage()
    m["Subject"] = "Pengisian ketersediaan sidang tugas akhir"
    m["From"] = SMTP_DARI
    m["To"] = ke
    m.set_content(
        f"Selamat siang, {nama}.\n\n"
        f"Untuk periode sidang tugas akhir {p.tanggal_mulai:%d %B} sampai "
        f"{p.tanggal_selesai:%d %B %Y}, mohon disampaikan kapan Bapak/Ibu TIDAK dapat "
        f"hadir.\n\n"
        f"{_batas(p)}"
        f"Silakan ketuk tautan berikut. Akun Telegram Bapak/Ibu akan langsung "
        f"terhubung, tanpa perlu memasukkan kode apa pun:\n\n"
        f"    {tautan}\n\n"
        f"Tautan ini hanya berlaku sekali dan hangus dalam "
        f"{BERLAKU.days} hari. Mohon tidak diteruskan ke orang lain, karena siapa pun "
        f"yang membukanya akan terhubung sebagai Bapak/Ibu.\n\n"
        f"Bila tautannya tidak dapat dibuka, Bapak/Ibu tetap dapat membuka bot "
        f"SiTa di Telegram lalu mengirimkan kode dosen 3 huruf seperti biasa.\n\n"
        f"{KONTAK_ADMIN}\n")
    from .jejak import jejak
    with jejak("smtp"), smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(SMTP_USER, SMTP_PASS)
        smtp.send_message(m)


def kirim(kode: str, p: Periode | None = None, aktor: str = "admin") -> tuple[bool, str]:
    """Buat token lalu emailkan tautannya ke satu dosen."""
    init_db()
    with SessionLocal() as s:
        p = p if p is not None else s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return False, "Belum ada periode."
        d = s.get(Dosen, kode)
        if not d or not d.aktif:
            return False, f"{kode} tidak ada dalam data dosen aktif."
        if not d.email:
            return False, f"{kode} ({d.nama}) belum punya alamat email di data."
        if not smtp_siap():
            return False, "SMTP belum siap, jadi tidak ada email yang bisa dikirim."
        nama_bot = _nama_bot()
        if not nama_bot:
            return False, ("Nama bot Telegram tidak dapat saya tanyakan, jadi tautannya "
                           "tidak dapat dibentuk.")
        token = buat(s, kode, p)
        alamat = f"https://t.me/{nama_bot}?start={urllib.parse.quote(token)}"
        try:
            _kirim_email(d.email, d.nama, alamat, p)
        except Exception as e:
            s.rollback()
            return False, (f"Gagal mengirim email ke {d.email} "
                           f"({e.__class__.__name__}).")
        # `flush` dulu, dan ini bukan kehati-hatian berlebihan.
        #
        # `buat()` di atas cuma `s.add()`, dan SessionLocal dibuat dengan
        # `autoflush=False`, jadi baris tautannya BELUM ada di basis data waktu baris
        # berikut jalan. UPDATE-nya mencocokkan nol baris, tidak melempar apa pun, lalu
        # commit menyimpan tautannya dengan `dikirim_ke` kosong.
        #
        # Akibatnya diam: emailnya benar-benar terkirim, tokennya sah, tapi catatan siapa
        # yang menerima tautan mana hilang. Waktu ada dosen mengaku tidak menerima, tidak
        # ada yang bisa dibuka untuk memeriksanya.
        #
        # Terbukti 14 Agustus dengan menjalankannya: tanpa flush 0 baris kena, dengan
        # flush 1. Ini jebakan `autoflush=False` yang sama yang sudah pernah menggigit
        # proyek ini, dan berlaku di SQLite maupun Postgres.
        s.flush()
        kena = s.query(Tautan).filter(Tautan.token == token).update(
            {"dikirim_ke": d.email})
        if kena != 1:
            raise RuntimeError(
                f"tautan {kode} tersimpan tanpa catatan penerima ({kena} baris kena "
                "update). Jangan dibiarkan diam: emailnya sudah terkirim.")
        s.add(AuditLog(aktor=aktor, aksi="tautan_dikirim", entitas="dosen",
                       entitas_id=kode, detail={"email": d.email,
                                                "periode": p.id}))
        s.commit()
        return True, f"{kode} ({d.nama}) ke {d.email}"


def kirim_banyak(hanya_belum: bool = True, aktor: str = "admin") -> str:
    """Tautan ke banyak dosen sekaligus. Bawaannya hanya yang belum terhubung."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        q = select(Dosen).where(Dosen.aktif.is_(True), Dosen.email.is_not(None))
        if hanya_belum:
            q = q.where(Dosen.telegram_id.is_(None))
        kode = [d.kode for d in s.scalars(q)]
        tanpa_email = s.scalars(select(Dosen).where(
            Dosen.aktif.is_(True), Dosen.email.is_(None),
            *( [Dosen.telegram_id.is_(None)] if hanya_belum else [] ))).all()

    if not kode:
        return ("Tidak ada dosen yang perlu dikirimi tautan: semua yang punya email "
                "sudah terhubung." if hanya_belum else
                "Tidak ada dosen aktif yang punya alamat email.")

    berhasil, gagal = [], []
    for k in kode:
        ok, pesan = kirim(k, aktor=aktor)
        (berhasil if ok else gagal).append(pesan)

    b = [f"Tautan masuk dikirim ke {len(berhasil)} dosen."]
    if gagal:
        b.append(f"\n{len(gagal)} gagal:")
        b += [f"- {x}" for x in gagal[:10]]
    if tanpa_email:
        # Disebut, bukan didiamkan. Mereka justru yang paling mungkin tidak pernah
        # menjawab, dan satu satunya cara menghubungi mereka lewat orang.
        b.append(f"\n{len(tanpa_email)} dosen tidak punya email di data, jadi tidak "
                 "dapat dikirimi tautan sama sekali: "
                 + ", ".join(d.kode for d in tanpa_email[:10])
                 + ". Mereka perlu dihubungi terpisah.")
    return "\n".join(b)


def pakai(telegram_id: int, token: str) -> tuple[bool, str]:
    """Tukarkan token jadi tautan akun. Mengembalikan (berhasil, pesan)."""
    init_db()
    token = (token or "").strip()
    with SessionLocal() as s:
        t = s.get(Tautan, token)
        if not t:
            return False, ("Tautan itu tidak saya kenali. Mungkin tautannya terpotong "
                           "waktu disalin.\n\n"
                           "Bapak/Ibu tetap dapat masuk dengan mengirimkan kode dosen "
                           "3 huruf, contoh: ABK")
        d = s.get(Dosen, t.dosen_kode)
        if t.dipakai_at:
            # Disebut apa adanya, termasuk bahwa akunnya mungkin sudah tertaut. Dosen
            # yang mengetuk tautan lamanya dua minggu kemudian tidak sedang berbuat
            # salah, dia cuma membuka email lama.
            sama = d and d.telegram_id == telegram_id
            return False, (
                "Tautan ini sudah pernah dipakai, jadi tidak berlaku lagi."
                + ("\n\nAkun Telegram ini memang sudah terhubung, jadi tidak ada yang "
                   "perlu Bapak/Ibu lakukan. Silakan tekan /menu."
                   if sama else
                   "\n\nBila Bapak/Ibu belum pernah menghubungkan akun ini, mohon "
                   "kirimkan kode dosen 3 huruf, dan beri tahu admin prodi bahwa "
                   f"tautan Bapak/Ibu sudah terpakai.\n{KONTAK_ADMIN}"))
        if datetime.now() - t.created_at > BERLAKU:
            return False, (f"Tautan ini sudah kedaluwarsa, karena berlaku "
                           f"{BERLAKU.days} hari sejak dikirim.\n\n"
                           "Bapak/Ibu tetap dapat masuk dengan mengirimkan kode dosen "
                           "3 huruf, contoh: ABK")
        if not d or not d.aktif:
            return False, (f"Kode {t.dosen_kode} sudah tidak ada dalam data dosen "
                           f"aktif. Mohon menghubungi admin prodi.\n{KONTAK_ADMIN}")
        if d.telegram_id and d.telegram_id != telegram_id:
            # Kode ini sudah dipegang akun lain. Ditolak, dan TIDAK dipindahkan sendiri:
            # tautan yang bisa merebut akun orang lain adalah tautan yang salah kirim
            # sekali saja sudah cukup untuk membuat kekacauan.
            return False, (f"Kode {t.dosen_kode} sudah terhubung dengan akun Telegram "
                           "lain.\n\nBila ini keliru, mohon hubungi admin prodi untuk "
                           f"memindahkannya.\n{KONTAK_ADMIN}")

        d.telegram_id = telegram_id
        t.dipakai_at, t.dipakai_oleh = datetime.now(), telegram_id
        s.add(AuditLog(aktor=f"telegram:{telegram_id}", aksi="tautan_dipakai",
                       entitas="dosen", entitas_id=t.dosen_kode,
                       detail={"periode": t.periode_id}))
        s.commit()
        return True, (f"Terima kasih, akun Telegram ini sudah terhubung sebagai "
                      f"{d.nama} ({d.kode}).")


if __name__ == "__main__":
    from datetime import date

    from .db import pakai_db_uji
    from .models import StatusPeriode

    print(f"basis data uji: {pakai_db_uji('tautan')}")
    init_db()
    with SessionLocal() as s:
        for t in (Tautan, Periode, Dosen):
            s.execute(t.__table__.delete())
        s.add_all([Dosen(kode="ZZA", nama="Dosen A", aktif=True,
                         email="zza@example.ac.id"),
                   Dosen(kode="ZZB", nama="Dosen B", aktif=True,
                         email="zzb@example.ac.id")])
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7),
                    status=StatusPeriode.kumpul_ketersediaan)
        s.add(p)
        s.commit()
        pid = p.id
        tok = buat(s, "ZZA", p)
        s.commit()

    UID, LAIN = 700001, 700002

    ok, pesan = pakai(UID, tok)
    assert ok and "ZZA" in pesan, pesan
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id == UID
        assert s.get(Tautan, tok).dipakai_at, "pemakaian harus tercatat"

    # Sekali pakai. Ketukan kedua ditolak, dan karena akunnya memang sudah tertaut,
    # dosennya diberi tahu bahwa tidak ada yang perlu dia lakukan.
    ok, pesan = pakai(UID, tok)
    assert not ok and "sudah pernah dipakai" in pesan, pesan
    assert "sudah terhubung" in pesan, pesan

    # Orang LAIN yang memegang tautan terpakai tidak boleh mendapat apa pun, dan
    # diarahkan ke admin, karena ini keadaan yang layak dicurigai.
    ok, pesan = pakai(LAIN, tok)
    assert not ok and "belum pernah menghubungkan" in pesan, pesan
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id == UID, "akun direbut tautan terpakai"

    # Kedaluwarsa tujuh hari, dan penolakannya selalu menyebutkan jalan lain.
    with SessionLocal() as s:
        p = s.get(Periode, pid)
        lama = buat(s, "ZZB", p)
        s.commit()
        s.get(Tautan, lama).created_at = datetime.now() - BERLAKU - timedelta(hours=1)
        s.commit()
    ok, pesan = pakai(LAIN, lama)
    assert not ok and "kedaluwarsa" in pesan and "3 huruf" in pesan, pesan

    # Token yang tidak dikenal tidak boleh membuat bot diam.
    ok, pesan = pakai(LAIN, "bukan-token-apa-apa")
    assert not ok and "3 huruf" in pesan, pesan

    # Token baru membatalkan yang lama: dua kunci beredar untuk satu orang adalah
    # keadaan yang tidak boleh ada.
    with SessionLocal() as s:
        p = s.get(Periode, pid)
        t1 = buat(s, "ZZB", p)
        s.commit()
        t2 = buat(s, "ZZB", p)
        s.commit()
        assert s.get(Tautan, t1) is None, "token lama harus dibatalkan"
        assert s.get(Tautan, t2) is not None
        # Yang SUDAH dipakai tidak ikut dihapus, karena riwayatnya masih ditanyakan.
        assert s.get(Tautan, tok) is not None, "riwayat pemakaian tidak boleh hilang"

    print("OK, tautan sekali pakai, hangus 7 hari, tidak dapat merebut akun")
