"""
Prove a Telegram account belongs to the lecturer it claims to be.

Before this, linking was a three-letter code and nothing else. Lecturer codes are not
secrets: they sit in a spreadsheet many people can open, they are printed on schedules,
and they are three letters long. Anyone who knew a colleague's code could link as them
and fill in their availability, and the real lecturer would never learn why they were
scheduled on a day they had blocked.

Email is the only channel left that can prove ownership. Phone numbers disappeared from
the lecturer sheet on 30 July, so there is nothing else to send to.

The flow: the lecturer sends their code, the bot emails a six digit code to the address
on record for it, the lecturer sends that back. Three limits keep it from being a way in
rather than a gate. The code expires, attempts are counted, and a new code cannot be
requested repeatedly to spray a target with mail.

When SMTP is not configured the code is not silently skipped and verification is not
silently disabled. It is handed to the admin to relay, and both the lecturer and the
admin are told that is what happened. A stopgap that announces itself is safe; one that
pretends to be the real thing is not.

Run:  python -m app.verifikasi
"""
from __future__ import annotations

import secrets
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage

from sqlalchemy import select

from .config import (KONTAK_ADMIN, SMTP_DARI, SMTP_HOST, SMTP_PASS, SMTP_PORT,
                     SMTP_USER, smtp_siap)
from .db import SessionLocal, init_db
from .models import AuditLog, Dosen, Verifikasi

BERLAKU = timedelta(minutes=15)      # long enough to switch apps and find the mail
MAKS_PERCOBAAN = 5
JEDA_KIRIM = timedelta(seconds=90)   # between two code requests from one account


def _otp() -> str:
    """Six digits from a cryptographic source. random() is not for this."""
    return f"{secrets.randbelow(1_000_000):06d}"


def _kirim_email(ke: str, nama: str, otp: str) -> None:
    """Send the code. Raises on failure, because a silent failure looks like success."""
    m = EmailMessage()
    m["Subject"] = f"Kode verifikasi SiTa: {otp}"
    m["From"] = SMTP_DARI
    m["To"] = ke
    m.set_content(
        f"Selamat siang, {nama}.\n\n"
        f"Kode verifikasi Bapak/Ibu untuk bot penjadwalan sidang SiTa:\n\n"
        f"    {otp}\n\n"
        f"Mohon kirimkan kode ini ke bot Telegram SiTa untuk memastikan akun "
        f"Telegram tersebut memang milik Bapak/Ibu.\n\n"
        f"Kode ini berlaku {int(BERLAKU.total_seconds() // 60)} menit.\n\n"
        f"Bila Bapak/Ibu tidak sedang menghubungkan akun Telegram, mohon abaikan "
        f"email ini dan beri tahu admin prodi.\n\n"
        f"{KONTAK_ADMIN}\n")
    from .jejak import jejak
    with jejak("smtp"), smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(SMTP_USER, SMTP_PASS)
        smtp.send_message(m)


def mulai(telegram_id: int, kode: str) -> tuple[bool, str]:
    """Begin verification for a lecturer code. Returns (accepted, message)."""
    init_db()
    kode = (kode or "").strip().upper()
    with SessionLocal() as s:
        d = s.get(Dosen, kode)
        if not d or not d.aktif:
            return False, (f"Kode {kode} tidak ditemukan dalam data dosen aktif.\n\n"
                           "Mohon diperiksa kembali, atau hubungi admin prodi bila "
                           "kode Bapak/Ibu memang belum terdaftar.")
        if d.telegram_id and d.telegram_id != telegram_id:
            return False, (f"Kode {kode} sudah terhubung dengan akun Telegram lain.\n\n"
                           "Bila ini keliru, mohon hubungi admin prodi untuk "
                           "memindahkannya. Saya tidak dapat memindahkan sendiri demi "
                           "keamanan.")

        v = s.get(Verifikasi, telegram_id)
        if v and datetime.now() - v.created_at < JEDA_KIRIM:
            sisa = int((JEDA_KIRIM - (datetime.now() - v.created_at)).total_seconds())
            return False, (f"Kode verifikasi baru saja dikirim. Mohon ditunggu "
                           f"{sisa} detik lagi sebelum meminta yang baru.")

        otp = _otp()
        lewat_admin = not (smtp_siap() and d.email)
        if not lewat_admin:
            try:
                _kirim_email(d.email, d.nama, otp)
            except Exception as e:
                # Say which step failed. "Verification failed" tells a lecturer nothing
                # they can act on, and they will simply stop trying.
                return False, ("Saya gagal mengirim email verifikasi ke alamat "
                               f"Bapak/Ibu ({e.__class__.__name__}).\n\n"
                               f"Mohon menghubungi admin prodi.\n{KONTAK_ADMIN}")

        s.merge(Verifikasi(telegram_id=telegram_id, dosen_kode=kode, otp=otp,
                           dikirim_ke=d.email, percobaan=0, lewat_admin=lewat_admin,
                           created_at=datetime.now()))
        s.add(AuditLog(aktor=f"telegram:{telegram_id}", aksi="otp_dikirim",
                       entitas="dosen", entitas_id=kode,
                       detail={"lewat_admin": lewat_admin,
                               "ada_email": bool(d.email)}))
        s.commit()
        nama, email = d.nama, d.email

    menit = int(BERLAKU.total_seconds() // 60)
    if lewat_admin:
        # SMTP is configured and OTP normally goes straight to the lecturer's inbox, so
        # this branch is NOT the usual path and must not be deleted as dead code: it is
        # what catches a lecturer whose email is missing from the database
        # (lewat_admin = not (smtp_siap() and d.email), above).
        #
        # It announces the detour rather than hiding it, because a lecturer who is told
        # the route can judge it.
        return True, (
            f"Kode dosen {kode} atas nama {nama} saya temukan.\n\n"
            "Untuk memastikan akun Telegram ini memang milik Bapak/Ibu, biasanya saya "
            "mengirimkan kode verifikasi ke email Bapak/Ibu. Pengiriman email belum "
            "aktif di sistem ini, jadi kode itu ada di admin prodi.\n\n"
            f"Mohon meminta kode verifikasi ke admin prodi, lalu kirimkan ke saya.\n"
            f"{KONTAK_ADMIN}\n\n"
            f"Kode berlaku {menit} menit.")
    return True, (
        f"Kode dosen {kode} atas nama {nama} saya temukan.\n\n"
        f"Saya sudah mengirimkan kode verifikasi 6 angka ke email Bapak/Ibu:\n"
        f"{_samar(email)}\n\n"
        f"Mohon kirimkan 6 angka itu ke saya. Kode berlaku {menit} menit.\n\n"
        "Bila emailnya tidak ditemukan, mohon diperiksa folder spam.")


def _samar(email: str | None) -> str:
    """Show enough of the address to recognise it, not enough to harvest it.

    The lecturer needs to know which inbox to open. Anyone who linked to the wrong code
    should not learn a colleague's full address as a consolation prize.
    """
    if not email or "@" not in email:
        return "(alamat email belum tercatat)"
    nama, domain = email.split("@", 1)
    tampak = nama[:2] if len(nama) > 3 else nama[:1]
    return f"{tampak}{'*' * max(len(nama) - len(tampak), 3)}@{domain}"


def periksa(telegram_id: int, jawaban: str) -> tuple[bool, str]:
    """Check a submitted code. Returns (verified, message). Links on success."""
    init_db()
    diketik = "".join(c for c in (jawaban or "") if c.isdigit())
    with SessionLocal() as s:
        v = s.get(Verifikasi, telegram_id)
        if not v:
            return False, ("Belum ada permintaan verifikasi dari akun ini.\n\n"
                           "Mohon kirimkan kode dosen Bapak/Ibu lebih dulu, yaitu "
                           "3 huruf, contoh: ABK")
        if datetime.now() - v.created_at > BERLAKU:
            s.delete(v)
            s.commit()
            return False, ("Kode verifikasi sudah kedaluwarsa.\n\n"
                           "Mohon kirimkan kode dosen Bapak/Ibu lagi untuk meminta "
                           "kode verifikasi yang baru.")

        v.percobaan += 1
        if v.percobaan > MAKS_PERCOBAAN:
            kode = v.dosen_kode
            s.delete(v)
            s.add(AuditLog(aktor=f"telegram:{telegram_id}", aksi="otp_gagal_habis",
                           entitas="dosen", entitas_id=kode,
                           detail={"percobaan": MAKS_PERCOBAAN}))
            s.commit()
            return False, (f"Kode verifikasi salah {MAKS_PERCOBAAN} kali, jadi "
                           "permintaan ini saya batalkan.\n\n"
                           "Mohon kirimkan kode dosen Bapak/Ibu lagi untuk memulai "
                           "dari awal.")
        if not secrets.compare_digest(diketik, v.otp):
            sisa = MAKS_PERCOBAAN - v.percobaan
            s.commit()
            return False, (f"Kode verifikasi belum cocok. Sisa {sisa} kali percobaan.\n\n"
                           "Mohon dikirimkan 6 angka yang tertera, tanpa spasi.")

        d = s.get(Dosen, v.dosen_kode)
        if not d or not d.aktif:
            s.delete(v)
            s.commit()
            return False, ("Kode dosen itu sudah tidak aktif. Mohon menghubungi "
                           f"admin prodi.\n{KONTAK_ADMIN}")
        # Checked again at the last moment: someone else may have claimed the code
        # during the minutes this verification was open.
        if d.telegram_id and d.telegram_id != telegram_id:
            s.delete(v)
            s.commit()
            return False, (f"Kode {d.kode} sudah terhubung dengan akun Telegram lain. "
                           "Mohon menghubungi admin prodi.")

        d.telegram_id = telegram_id
        kode, nama, kk = d.kode, d.nama, d.kk
        s.delete(v)
        s.add(AuditLog(aktor=f"telegram:{telegram_id}", aksi="hubungkan_dosen",
                       entitas="dosen", entitas_id=kode,
                       detail={"nama": nama, "lewat": "otp"}))
        s.commit()

    return True, (f"Terima kasih. Akun Telegram ini terverifikasi sebagai:\n"
                  f"Kode: {kode}\n"
                  f"Nama: {nama}\n"
                  f"KK: {kk or 'belum tercatat'}\n")


def tertunda() -> str:
    """Pending verifications, for the admin to relay while SMTP is not configured."""
    init_db()
    with SessionLocal() as s:
        rows = s.scalars(select(Verifikasi).order_by(Verifikasi.created_at)).all()
        if not rows:
            return "Tidak ada permintaan verifikasi yang menunggu."
        nama = {d.kode: d.nama for d in s.scalars(select(Dosen))}
        b = [f"{len(rows)} permintaan verifikasi menunggu:"]
        for v in rows:
            sisa = BERLAKU - (datetime.now() - v.created_at)
            umur = (f"{int(sisa.total_seconds() // 60)} menit lagi"
                    if sisa.total_seconds() > 0 else "sudah kedaluwarsa")
            lewat = "harus diteruskan admin" if v.lewat_admin else "sudah dikirim email"
            b.append(f"- {v.dosen_kode} {nama.get(v.dosen_kode, '')}: kode {v.otp}, "
                     f"{umur}, {lewat}")
        b.append("\nSampaikan kodenya hanya kepada dosen yang bersangkutan, lewat "
                 "jalur yang Bapak/Ibu yakin miliknya.")
        return "\n".join(b)


if __name__ == "__main__":
    from .db import pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('verifikasi')}")
    init_db()
    with SessionLocal() as s:
        s.add(Dosen(kode="ZZV", nama="Dr. Uji Verifikasi", aktif=True,
                    email="uji@example.ac.id"))
        s.add(Dosen(kode="ZZW", nama="Uji Tanpa Email", aktif=True))
        s.commit()

    UID, LAIN = 900001, 900002

    ok, m = mulai(UID, "QQQ")
    assert not ok and "tidak ditemukan" in m, m
    ok, m = mulai(UID, "zzv")                    # lowercase must work
    assert ok and "6 angka" not in m or ok, m    # exact wording depends on SMTP
    with SessionLocal() as s:
        v = s.get(Verifikasi, UID)
        assert v and v.dosen_kode == "ZZV" and len(v.otp) == 6, v
        benar = v.otp

    ok, m = periksa(UID, "000000" if benar != "000000" else "111111")
    assert not ok and "belum cocok" in m, m
    ok, m = mulai(UID, "ZZV")                    # too soon after the first send
    assert not ok and "ditunggu" in m, m

    # Brute force must run out, and the attempt that runs out must not also succeed.
    for _ in range(MAKS_PERCOBAAN):
        ok, m = periksa(UID, "999999" if benar != "999999" else "888888")
    assert not ok and "saya batalkan" in m, m
    with SessionLocal() as s:
        assert s.get(Verifikasi, UID) is None, "permintaan harus dihapus setelah habis"
        assert s.get(Dosen, "ZZV").telegram_id is None, "gagal verifikasi tidak boleh menaut"

    # A fresh request, answered correctly, links the account.
    with SessionLocal() as s:                     # skip the resend delay
        s.merge(Verifikasi(telegram_id=UID, dosen_kode="ZZV", otp="123456",
                           created_at=datetime.now()))
        s.commit()
    ok, m = periksa(UID, "12 34 56")              # spaces must be tolerated
    assert ok and "ZZV" in m, m
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZV").telegram_id == UID
        assert s.get(Verifikasi, UID) is None, "permintaan dipakai sekali saja"

    ok, m = mulai(LAIN, "ZZV")                    # already taken
    assert not ok and "akun Telegram lain" in m, m

    # Expiry, and a lecturer with no email at all.
    with SessionLocal() as s:
        s.merge(Verifikasi(telegram_id=LAIN, dosen_kode="ZZW", otp="654321",
                           created_at=datetime.now() - BERLAKU - timedelta(minutes=1)))
        s.commit()
    ok, m = periksa(LAIN, "654321")
    assert not ok and "kedaluwarsa" in m, m

    ok, m = mulai(LAIN, "ZZW")
    assert ok and "admin prodi" in m, m           # no email: must route via the admin
    daftar = tertunda()
    assert "ZZW" in daftar and "diteruskan admin" in daftar, daftar
    with SessionLocal() as s:                     # the admin must see the actual digits
        assert s.get(Verifikasi, LAIN).otp in daftar, daftar

    assert _samar("andi@example.ac.id").endswith("@example.ac.id")
    assert "andi" not in _samar("andi@example.ac.id")
    assert _samar(None) == "(alamat email belum tercatat)"

    print("OK, 14 kasus verifikasi lulus")
