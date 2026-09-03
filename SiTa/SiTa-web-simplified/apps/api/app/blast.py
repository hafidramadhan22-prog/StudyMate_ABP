"""
Stage 2 outbound: open availability collection and ask the lecturers (SPEC A-02, A-07).

Every message here is a filled template, never a generated sentence. Two reasons.

Throughput: 183 lecturers times one model call each would take hours, which is what
killed the idea of generating each message individually.

Safety: this is the moment the system speaks to people who cannot verify it. A
template can be wrong, but it is wrong in a way the admin can read once and fix
forever. A generated message is wrong differently every time.

Lecturers who never pressed Start cannot be reached at all: a Telegram bot may not
message someone who has not contacted it first. They are surfaced to the admin with
their contacts, because only she can reach them.
"""
from __future__ import annotations

import json
import urllib.parse
import uuid
import urllib.request
from datetime import date, datetime

from sqlalchemy import func, select

from .config import TELEGRAM_ADMIN_BOT_TOKEN, TELEGRAM_BOT_TOKEN
from . import teks as T
from .db import SessionLocal, init_db
from .models import (AuditLog, Blast, Dosen, JenisBlast, Ketersediaan, Mahasiswa,
                     Periode, StatusPeriode)


def _kirim(chat_id: int, teks: str, tombol=None) -> bool:
    """Send one message as the lecturer bot. Returns whether Telegram accepted it.

    Buttons ride on the message, which for the schedule blast is the whole point: a
    lecturer must be able to accept or object without typing anything.
    """
    if not TELEGRAM_BOT_TOKEN:
        return False
    muatan = {"chat_id": chat_id, "text": teks}
    if tombol:
        muatan["reply_markup"] = json.dumps({"inline_keyboard": [
            [{"text": t, "callback_data": f"d:{a}"} for t, a in baris]
            for baris in tombol]})
    data = urllib.parse.urlencode(muatan).encode()
    from .jejak import jejak
    try:
        with jejak("telegram"), urllib.request.urlopen(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                data=data, timeout=20) as r:
            return json.load(r).get("ok", False)
    except Exception:
        return False


def _kirim_admin(chat_id: int, teks: str) -> bool:
    """Kirim satu pesan sebagai bot ADMIN. Mengembalikan apakah Telegram menerimanya.

    Fungsi terpisah, bukan argumen tambahan di `_kirim`. `_kirim` dipanggil dari banyak
    tempat, dan satu argumen bawaan yang salah di salah satunya berarti pesan untuk
    dosen dikirim lewat bot admin, ke chat yang dosen itu tidak pernah buka: gagalnya
    senyap dan yang kehilangan pesan adalah orang yang paling tidak tahu apa-apa.

    Tanpa tombol, dan itu disengaja. Tombol di bot admin berarti ada perbuatan yang bisa
    dipicu dari pemberitahuan, dan keputusan admin atas kendala melewati alat yang sudah
    ada supaya tercatat siapa memutuskan apa.
    """
    if not TELEGRAM_ADMIN_BOT_TOKEN:
        return False
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": teks}).encode()
    from .jejak import jejak
    try:
        with jejak("telegram"), urllib.request.urlopen(
                f"https://api.telegram.org/bot{TELEGRAM_ADMIN_BOT_TOKEN}/sendMessage",
                data=data, timeout=20) as r:
            return json.load(r).get("ok", False)
    except Exception:
        return False


def kirim_berkas(chat_id: int, nama_berkas: str, isi: str, keterangan: str = "") -> bool:
    """Send a text file as a Telegram document. Used for the .ics on accept.

    multipart/form-data is assembled by hand because urllib has no encoder for it and
    this is the only place in the codebase that uploads anything. Adding a dependency
    for one call would cost more than the twenty lines.
    """
    if not TELEGRAM_BOT_TOKEN:
        return False
    batas = "----sita" + uuid.uuid4().hex
    bagian = []
    for k, v in (("chat_id", str(chat_id)), ("caption", keterangan)):
        if v:
            bagian.append(f'--{batas}\r\nContent-Disposition: form-data; name="{k}"'
                          f'\r\n\r\n{v}\r\n')
    badan = "".join(bagian).encode()
    badan += (f'--{batas}\r\nContent-Disposition: form-data; name="document"; '
              f'filename="{nama_berkas}"\r\n'
              "Content-Type: text/calendar\r\n\r\n").encode()
    badan += isi.encode("utf-8") + f"\r\n--{batas}--\r\n".encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument", data=badan,
        headers={"Content-Type": f"multipart/form-data; boundary={batas}"})
    try:
        from .jejak import jejak
        with jejak("telegram-berkas"), urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r).get("ok", False)
    except Exception:
        return False


def _batas(p: Periode) -> str:
    """The deadline sentence, or nothing at all when no deadline was set.

    Never invented, and never softened into "secepatnya". A lecturer reading an
    imaginary deadline is being pressured by a number the admin never agreed to.
    """
    return (f"Mohon jawabannya kami terima paling lambat "
            f"{p.batas_ketersediaan:%d %B %Y}.\n\n"
            if p.batas_ketersediaan else "")


def _pesan(p: Periode) -> str:
    return (f"Assalamualaikum, mohon bantuannya.\n\n"
            f"Untuk periode sidang tugas akhir {p.tanggal_mulai:%d %b} sampai "
            f"{p.tanggal_selesai:%d %b %Y}, mohon disampaikan "
            "kapan Bapak/Ibu TIDAK dapat hadir.\n\n"
            f"{_batas(p)}"
            "Silakan dibalas dengan kalimat biasa, contoh:\n"
            "\"Senin sampai Rabu saya tidak bisa\"\n"
            "\"3 sampai 5 Agustus ada rapat\"\n"
            "\"Jangan sesi 1, rumah saya jauh\"\n\n"
            "Bila tidak ada kendala sama sekali, cukup dibalas: bebas\n\n"
            "Terima kasih.")


def buka(kirim: bool = False, aktor: str = "admin") -> str:
    """Open collection, optionally blasting the question to linked lecturers."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode. Impor datanya dulu."

        terhubung = s.scalars(select(Dosen).where(
            Dosen.aktif.is_(True), Dosen.telegram_id.is_not(None))).all()
        belum = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(True), Dosen.telegram_id.is_(None))) or 0

        # Opening collection moves the period backwards, so it must never happen by
        # accident. "blast ke dosen" once did exactly that to a period with 13 approved
        # sittings: the status silently returned to collection, and the lecturer bot
        # began asking for availability for a schedule that already existed.
        if p.status in (StatusPeriode.dijadwalkan, StatusPeriode.disetujui,
                        StatusPeriode.final):
            return (f"Periode {p.nama} sudah berstatus '{p.status.value}', "
                    "jadwalnya sudah disusun.\n\n"
                    "Membuka pengumpulan ketersediaan lagi akan mengembalikan periode "
                    "ke tahap awal, jadi saya tidak melakukannya sendiri.\n\n"
                    "Bila memang jadwalnya hendak disusun ulang, batalkan jadwalnya "
                    "lebih dulu.")

        p.status = StatusPeriode.kumpul_ketersediaan
        s.add(AuditLog(aktor=aktor, aksi="buka_ketersediaan", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"terhubung": len(terhubung), "belum_terhubung": belum,
                               "dikirim": bool(kirim)}))
        s.commit()

        if not kirim:
            # Kalau NOL dosen tertaut, menawarkan pengiriman berarti menawarkan
            # tindakan yang pasti tidak mengenai siapa pun. Terjadi 20 Agustus: bot
            # menawarkannya padahal 0 dari 12 tertaut, dan alat yang benar,
            # kirim_tautan_masuk, tidak disebut sama sekali. Langkah berikutnya
            # ditentukan DI SINI, di keluaran alat, bukan diserahkan ke persona:
            # teks alat sampai apa adanya, sementara aturan persona bisa terlewat.
            kepala = (f"Pengumpulan ketersediaan dibuka untuk periode {p.nama}.\n"
                      f"- {len(terhubung)} dosen sudah menghubungkan akun Telegram\n"
                      f"- {belum} dosen belum, dan tidak dapat dihubungi bot\n\n")
            if not terhubung:
                return (kepala
                        + "TIDAK ADA satu pun dosen yang bisa dihubungi bot, jadi "
                          "mengirim sekarang tidak akan sampai ke siapa pun.\n\n"
                          "Langkah yang benar: kirim TAUTAN MASUK lewat email lebih "
                          "dulu, supaya dosen menautkan akun Telegram-nya. Sesudah "
                          "ada yang tertaut, barulah pengiriman ketersediaan berguna.")
            ekor = ("Belum ada pesan yang dikirim. Jalankan lagi dengan pengiriman "
                    "diaktifkan bila sudah siap.")
            if belum:
                ekor += (f"\n\nCatatan: {belum} dosen yang belum menautkan akun tidak "
                         "akan menerima apa pun. Kirim tautan masuk lewat email untuk "
                         "mereka.")
            return kepala + ekor

        teks = _pesan(p)
        berhasil, gagal = 0, []
        for d in terhubung:
            if _kirim(d.telegram_id, teks):
                berhasil += 1
                with SessionLocal() as s2:
                    s2.add(Blast(periode_id=p.id, jenis=JenisBlast.ketersediaan,
                                 dosen_kode=d.kode, isi=teks[:500]))
                    s2.commit()
            else:
                gagal.append(d.kode)

        b = [f"Pertanyaan ketersediaan terkirim ke {berhasil} dosen."]
        if gagal:
            b.append(f"{len(gagal)} gagal terkirim: {T.daftar(gagal)}")
        if belum:
            # Yang belum terhubung dikirimi tautan masuk lewat email, di sini, tanpa
            # diminta. Dulu bagian ini hanya melaporkan bahwa mereka tidak dapat
            # dihubungi, dan menyerahkan seluruh sisanya ke admin: 183 orang yang harus
            # dikejar satu per satu supaya mengetik kode 3 huruf.
            #
            # Bawaannya mengirim, bukan menawarkan. Membuka pengumpulan ketersediaan
            # tanpa memberi tahu orang yang belum bisa dihubungi adalah membuka pintu
            # lalu tidak memberi tahu siapa pun bahwa pintunya terbuka.
            from .tautan import kirim_banyak
            b.append("")
            b.append(kirim_banyak(hanya_belum=True, aktor=aktor))
        return "\n".join(b)


def _pesan_tambahan(nama: str, butuh: int, luang: int, mhs: list[str],
                    p: Periode) -> str:
    """C5. Ask one lecturer to open more sessions, and say exactly why.

    The case is spelled out because a bare "mohon tambah ketersediaan" reads as the
    system being fussy, and a lecturer who has already answered will reasonably ignore
    it. Their own students are named: that is the fact that makes the request theirs to
    solve rather than the admin's to nag about.

    Deliberately does not say which sessions to open. That is the lecturer's calendar,
    and proposing slots would be the bot deciding for them (principle 5).
    """
    from .dosen_bot import _sapaan
    daftar = "\n".join(f"- {x}" for x in mhs[:10])
    lagi = f"\n- ...dan {len(mhs) - 10} lagi" if len(mhs) > 10 else ""
    return (f"Mohon maaf mengganggu, {_sapaan(nama)}.\n\n"
            f"Ketersediaan Bapak/Ibu sudah kami terima, terima kasih. Hanya saja untuk "
            f"periode sidang {p.tanggal_mulai:%d %b} sampai {p.tanggal_selesai:%d %b %Y} "
            f"ada kendala yang perlu kami sampaikan.\n\n"
            f"Bapak/Ibu menjadi Pembimbing 1 untuk {butuh} mahasiswa, dan Pembimbing 1 "
            f"wajib hadir di sidang bimbingannya. Dari jawaban Bapak/Ibu, sesi yang "
            f"masih terbuka tinggal {luang}.\n\n"
            f"Artinya {butuh - luang} sidang di antaranya tidak punya waktu yang bisa "
            f"dipakai sama sekali, dan mahasiswanya belum bisa dijadwalkan:\n"
            f"{daftar}{lagi}\n\n"
            f"Mohon bantuannya membuka setidaknya {butuh - luang} sesi lagi. Balas saja "
            "dengan kalimat biasa, contoh: \"5 Agustus sesi 1 dan 2 saya bisa\".\n\n"
            "Bila memang tidak memungkinkan, mohon dibalas juga agar admin prodi bisa "
            "mencarikan jalan lain.")


def minta_tambahan(kirim: bool = False, aktor: str = "admin") -> str:
    """C5. Contact the lecturers whose availability cannot fit their own students.

    Uses the solver's own arithmetic (`kekurangan_ketersediaan`) rather than repeating
    it here, so the lecturer is never asked to open sessions the scheduler does not
    actually need. It is a floor: below it there provably is no schedule, so this
    request is never a false alarm.
    """
    init_db()
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solver"))
    from penjadwal.solver import kekurangan_ketersediaan

    from .penjadwalan import bangun_input

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        kurang = kekurangan_ketersediaan(bangun_input(p, s))
        if not kurang:
            return ("Tidak ada dosen yang ketersediaannya kurang untuk mahasiswa "
                    "bimbingannya sendiri. Aturan C5 aman.")
        dosen = {d.kode: d for d in s.scalars(select(Dosen).where(
            Dosen.kode.in_(list(kurang))))}
        nama_mhs = {m.nim: m.nama for m in s.scalars(select(Mahasiswa).where(
            Mahasiswa.periode_id == p.id))}

        urut = sorted(kurang.items(), key=lambda x: x[1][0] - x[1][1], reverse=True)
        if not kirim:
            b = [f"{len(kurang)} dosen ketersediaannya kurang untuk mahasiswa "
                 "bimbingannya sendiri (aturan C5):", ""]
            for kode, (butuh, luang, nims) in urut:
                d = dosen.get(kode)
                b.append(f"- {kode} {d.nama if d else ''}: wajib hadir di {butuh} "
                         f"sidang, sesi terbuka {luang}, kurang {butuh - luang}"
                         + ("" if d and d.telegram_id
                            else "  (belum terhubung bot, harus dihubungi admin)"))
            b.append("\nJalankan lagi dengan pengiriman diaktifkan bila sudah siap.")
            return "\n".join(b)

        berhasil, gagal, tak_terhubung = 0, [], []
        for kode, (butuh, luang, nims) in urut:
            d = dosen.get(kode)
            if not d or not d.telegram_id:
                tak_terhubung.append(kode)
                continue
            teks = _pesan_tambahan(
                d.nama, butuh, luang,
                [f"{n} {nama_mhs.get(n, '')}".strip() for n in nims], p)
            if _kirim(d.telegram_id, teks, tombol=[[("Isi sekarang", "isi")]]):
                berhasil += 1
                s.add(Blast(periode_id=p.id, jenis=JenisBlast.reminder,
                            dosen_kode=kode, isi=teks[:500]))
            else:
                gagal.append(kode)
        s.add(AuditLog(aktor=aktor, aksi="minta_tambahan_ketersediaan",
                       entitas="periode", entitas_id=str(p.id),
                       detail={"terkirim": berhasil, "gagal": len(gagal),
                               "tak_terhubung": tak_terhubung}))
        s.commit()

    b = [f"Permintaan tambahan ketersediaan terkirim ke {berhasil} dosen."]
    if gagal:
        b.append(f"{len(gagal)} gagal terkirim: {T.daftar(gagal)}")
    if tak_terhubung:
        b.append(f"\n{len(tak_terhubung)} belum terhubung bot dan harus dihubungi "
                 f"sendiri: {T.daftar(tak_terhubung)}")
    return "\n".join(b)


def _sudah_jawab(s, p: Periode) -> set[str]:
    """Every code with a confirmed answer, whatever route it arrived by.

    Route does not matter here, and that is the point: an answer the admin typed into
    the sheet for a lecturer with no Telegram counts exactly as much as one typed by the
    lecturer. Counting only linked lecturers reported zero answers on a period that had
    six.
    """
    sudah = {k for (k,) in s.execute(
        select(Ketersediaan.dosen_kode).where(
            Ketersediaan.periode_id == p.id,
            Ketersediaan.dikonfirmasi_at.is_not(None)).distinct())}
    # "bebas" leaves no Ketersediaan row at all, so it has to be read from the audit
    # trail, per period. `jawaban` holds that reading now, and it holds it for every
    # reader: this was the only one of four that remembered the period filter.
    from .jawaban import kosong
    return sudah | set(kosong(s, p))


def _belum_jawab(s, p: Periode) -> list[Dosen]:
    """Lecturers the bot can still chase: linked, and no confirmed answer yet.

    Unlinked lecturers are excluded on purpose. A reminder cannot reach them, and
    listing them here would put people on a chase list the bot has no way to chase.
    """
    sudah = _sudah_jawab(s, p)
    return [d for d in s.scalars(select(Dosen).where(
        Dosen.aktif.is_(True), Dosen.telegram_id.is_not(None))) if d.kode not in sudah]


JUMLAH_REMINDER = 3


def jadwal_reminder(s, p: Periode) -> list[date] | None:
    """The three dates a reminder is due, or None when no deadline was set.

    Bu Lathifah answered TANYA-5 on 4 August: three times, at publish, midway, and at the
    end, and "jangan seperti rentenir". Three points, not an interval, so they are
    derived rather than configured: the day collection opened, the midpoint, and the
    deadline itself. Change the deadline and all three move with it.

    The earlier H-14/H-7/H-3/H-1 proposal is dead. Four nudges is the loan shark she
    described, and it was never confirmed by anyone.
    """
    if not p.batas_ketersediaan:
        return None
    buka_at = s.scalar(select(func.min(Blast.dikirim_at)).where(
        Blast.periode_id == p.id, Blast.jenis == JenisBlast.ketersediaan))
    awal = buka_at.date() if buka_at else date.today()
    if awal >= p.batas_ketersediaan:
        return [p.batas_ketersediaan] * JUMLAH_REMINDER
    tengah = awal + (p.batas_ketersediaan - awal) / 2
    return [awal, tengah, p.batas_ketersediaan]


def reminder(kirim: bool = False, aktor: str = "admin",
             paksa: bool = False) -> str:
    """Nudge the lecturers who have not answered yet (alur-jadwal.md section 5).

    The real failure of this system is not a wrong schedule, it is a lecturer who never
    replied: nothing downstream can start without their answer, and the admin's week
    disappears into chasing people one at a time.

    Three nudges, and the third is the last (TANYA-5). Refusing the fourth is the point
    of the rule, not a side effect of it: after the deadline the answer is chased by a
    human who can ask why, not by a bot repeating itself. There is no scheduler, so the
    admin still presses the button; what is enforced is that pressing it early or a
    fourth time does not send anything.
    """
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        if p.status != StatusPeriode.kumpul_ketersediaan:
            return (f"Periode ini berstatus '{p.status.value}', pengumpulan "
                    "ketersediaan tidak sedang dibuka. Tidak ada yang perlu "
                    "diingatkan.")

        jadwal = jadwal_reminder(s, p)
        putaran = s.scalar(select(func.count(func.distinct(func.date(Blast.dikirim_at))))
                           .where(Blast.periode_id == p.id,
                                  Blast.jenis == JenisBlast.reminder)) or 0
        if jadwal and putaran >= JUMLAH_REMINDER and not paksa:
            return (f"Pengingat sudah dikirim {putaran} kali, dan {JUMLAH_REMINDER} kali "
                    "adalah batasnya (permintaan Bu Lathifah: jangan seperti rentenir).\n\n"
                    "Yang belum menjawab sekarang dikejar admin satu per satu. "
                    "Minta saya mengekspor daftarnya beserta email dan nomor HP-nya.")
        if jadwal and kirim and not paksa:
            jatuh = jadwal[putaran]
            if date.today() < jatuh:
                from .dosen_bot import tgl_id
                return (f"Belum waktunya. Pengingat ke-{putaran + 1} dijadwalkan "
                        f"{tgl_id(jatuh, False)}, mengikuti batas pengisian "
                        f"{tgl_id(p.batas_ketersediaan, False)}.\n\n"
                        "Tiga kali saja, dan jaraknya dijaga supaya tidak terasa "
                        "menyepam. Kalau memang mendesak, saya bisa kirim sekarang bila "
                        "diminta tegas.")
        belum = _belum_jawab(s, p)
        tak_terhubung = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(True), Dosen.telegram_id.is_(None))) or 0
        # How many times each has already been nudged, so the message can say so and
        # the admin can see she is not sending the same first reminder five times.
        sudah_kali = {k: n for k, n in s.execute(
            select(Blast.dosen_kode, func.count()).where(
                Blast.periode_id == p.id,
                Blast.jenis == JenisBlast.reminder).group_by(Blast.dosen_kode))}

        if not belum:
            return ("Semua dosen yang sudah menghubungkan akun telah menjawab. "
                    "Tidak ada yang perlu diingatkan."
                    + (f"\n\n{tak_terhubung} dosen masih belum menghubungkan akun dan "
                       "tidak bisa dihubungi bot." if tak_terhubung else ""))

        if not kirim:
            b = [f"{len(belum)} dosen belum menjawab dan akan diingatkan:"]
            b += [f"- {d.kode} {d.nama}"
                  + (f" (sudah {sudah_kali[d.kode]} kali diingatkan)"
                     if sudah_kali.get(d.kode) else "")
                  for d in belum[:20]]
            if len(belum) > 20:
                b.append(f"- ...dan {len(belum) - 20} lagi")
            if jadwal:
                from .dosen_bot import tgl_id
                b.append(f"\nIni pengingat ke-{putaran + 1} dari {JUMLAH_REMINDER}. "
                         "Jadwalnya, mengikuti batas pengisian:")
                b += [f"- ke-{i}: {tgl_id(t, False)}"
                      + ("  <- sekarang" if i == putaran + 1 else "")
                      for i, t in enumerate(jadwal, start=1)]
            else:
                b.append("\nBatas pengisian belum ditentukan, jadi saya tidak bisa "
                         "menjadwalkan pengingatnya. Sebutkan batasnya kalau mau saya "
                         "jaga jaraknya.")
            b.append("\nJalankan lagi dengan pengiriman diaktifkan bila sudah siap.")
            return "\n".join(b)

        berhasil, gagal = 0, []
        for d in belum:
            teks = _pesan_reminder(p, d, sudah_kali.get(d.kode, 0))
            if _kirim(d.telegram_id, teks,
                      tombol=[[("Isi sekarang", "isi")], [("Bantuan", "bantuan")]]):
                berhasil += 1
                s.add(Blast(periode_id=p.id, jenis=JenisBlast.reminder,
                            dosen_kode=d.kode, isi=teks[:500]))
            else:
                gagal.append(d.kode)
        s.add(AuditLog(aktor=aktor, aksi="reminder_ketersediaan", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"terkirim": berhasil, "gagal": len(gagal)}))
        s.commit()

    b = [f"Pengingat terkirim ke {berhasil} dosen."]
    if jadwal:
        sisa = JUMLAH_REMINDER - (putaran + 1)
        from .dosen_bot import tgl_id
        b.append(f"Ini pengingat ke-{putaran + 1} dari {JUMLAH_REMINDER}."
                 + (f" Berikutnya {tgl_id(jadwal[putaran + 1], False)}." if sisa > 0
                    else " Ini yang terakhir; sesudah ini dikejar manual, "
                         "dan saya bisa mengekspor daftarnya."))
    if gagal:
        b.append(f"{len(gagal)} gagal terkirim: {T.daftar(gagal)}")
    if tak_terhubung:
        b.append(f"\n{tak_terhubung} dosen belum menghubungkan akun, jadi tidak "
                 "terjangkau bot. Ketersediaan mereka perlu diisi lewat sheet.")
    return "\n".join(b)


def _pesan_reminder(p: Periode, d: Dosen, sudah: int) -> str:
    """Politer the first time, plainer later. Never scolding: they are colleagues.

    The deadline is still not invented here. It is stated only when the admin set one on
    the period (TANYA-28); with none set the sentence simply does not appear, because
    "batas hari ini" out of nowhere is a claim about system state no tool can back.
    """
    pembuka = ("Mohon maaf mengingatkan kembali." if sudah
               else "Assalamualaikum, mohon maaf mengganggu.")
    return (f"{pembuka}\n\n"
            f"Ketersediaan Bapak/Ibu untuk sidang tugas akhir "
            f"{p.tanggal_mulai:%d %b} sampai {p.tanggal_selesai:%d %b %Y} "
            "belum kami terima.\n\n"
            f"{_batas(p)}"
            "Jadwal belum dapat disusun sebelum jawaban Bapak/Ibu masuk, jadi mohon "
            "bantuannya.\n\n"
            "Cukup dibalas kapan Bapak/Ibu TIDAK dapat hadir, dengan kalimat biasa. "
            "Bila tidak ada kendala sama sekali, cukup dibalas: bebas")


def status() -> str:
    """Who has answered, who has not, and who cannot be reached at all."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."

        aktif = s.scalars(select(Dosen).where(Dosen.aktif.is_(True))).all()
        terhubung = [d for d in aktif if d.telegram_id]
        tak_terhubung = [d for d in aktif if not d.telegram_id]
        # One definition of "has not answered", shared with reminder(). Two copies of
        # this rule would eventually disagree, and the disagreement would show up as
        # chasing someone who already replied.
        belum_jawab = _belum_jawab(s, p)
        sudah = _sudah_jawab(s, p)

    b = [f"Status ketersediaan, periode {p.nama} ({p.status.value}):",
         f"- {len(aktif)} dosen aktif",
         f"- {len(terhubung)} sudah menghubungkan akun",
         f"- {len(sudah)} sudah punya ketersediaan terkonfirmasi "
         f"(lewat bot maupun diisi admin di sheet)",
         f"- {len(belum_jawab)} sudah terhubung tapi belum menjawab"]
    if belum_jawab:
        b.append("Belum menjawab: " + T.daftar([d.kode for d in belum_jawab], batas=20))
    if tak_terhubung:
        b.append(f"\n{len(tak_terhubung)} dosen belum menghubungkan akun sama sekali. "
                 "Bot tidak dapat menghubungi mereka lebih dulu, jadi hanya admin "
                 "yang bisa menjangkau.")
        b.append(T.daftar([f"{d.kode} ({d.email or 'tanpa email'})"
                      for d in tak_terhubung], batas=8))
    return "\n".join(b)


if __name__ == "__main__":
    # Jadwal pengingat (TANYA-5), diuji tanpa menyentuh basis data sungguhan maupun
    # Telegram. Yang diperiksa cuma penanggalannya, karena di situ salahnya akan berupa
    # dosen dikirimi pesan pada hari yang salah.
    from .db import init_db as _init, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('blast')}")
    _init()
    with SessionLocal() as s:
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7),
                    batas_ketersediaan=date(2026, 7, 21))
        s.add(p)
        s.commit()

        # Tanpa blast pembuka, hari ini yang jadi titik awal.
        j = jadwal_reminder(s, p)
        assert j and len(j) == JUMLAH_REMINDER and j[-1] == date(2026, 7, 21), j

        s.add(Dosen(kode="AAA", nama="A", aktif=True))
        s.commit()
        s.add(Blast(periode_id=p.id, jenis=JenisBlast.ketersediaan, dosen_kode="AAA",
                    dikirim_at=datetime(2026, 7, 1, 9, 0)))
        s.commit()
        j = jadwal_reminder(s, p)
        # 1 Juli sampai 21 Juli: tengahnya 11 Juli, dan itu yang beliau maksud dengan
        # "tengah deadline". Bukan jarak tetap, karena rentangnya berbeda tiap semester.
        assert j == [date(2026, 7, 1), date(2026, 7, 11), date(2026, 7, 21)], j

        # Batas yang sudah telanjur lewat tidak boleh menghasilkan tanggal mundur.
        p.batas_ketersediaan = date(2026, 6, 1)
        s.commit()
        j = jadwal_reminder(s, p)
        assert j == [date(2026, 6, 1)] * JUMLAH_REMINDER, j

        # Tanpa batas, tidak ada jadwal sama sekali, dan itu bukan kegagalan.
        p.batas_ketersediaan = None
        s.commit()
        assert jadwal_reminder(s, p) is None
    print("OK, jadwal pengingat mengikuti batas pengisian, tiga kali, tidak mundur")

    # C5. Satu dosen membimbing tiga mahasiswa tapi menutup hampir seluruh periode, jadi
    # ketersediaannya sendiri yang membuat bimbingannya tidak bisa dijadwalkan.
    from .models import CalonPenguji, Ruang, SumberKetersediaan
    with SessionLocal() as s:
        p = s.scalar(select(Periode))
        s.add(Ruang(nama="R1", aktif=True))
        for k in ("BBB", "CCC", "DDD"):
            s.add(Dosen(kode=k, nama=f"Dosen {k}", aktif=True, jfa="Lektor"))
        s.commit()
        for i in range(1, 4):
            m = Mahasiswa(periode_id=p.id, nim=f"130122000{i}", nama=f"Mahasiswa {i}",
                          pemb1="AAA", layak_dijadwalkan=True)
            s.add(m)
            s.commit()
            for u, k in enumerate(("BBB", "CCC")):
                s.add(CalonPenguji(mahasiswa_id=m.id, dosen_kode=k, urutan=u))
        # Menutup 3 Agustus sampai 6 Agustus penuh: tersisa 4 sesi di 7 Agustus, tapi
        # cuma... justru cukup. Jadi ditutup sampai 7 Agustus sesi 1-2 juga.
        for hari in (3, 4, 5, 6):
            s.add(Ketersediaan(periode_id=p.id, dosen_kode="AAA",
                               tanggal=date(2026, 8, hari), sesi=None, bisa=False,
                               sumber=SumberKetersediaan.telegram,
                               dikonfirmasi_at=datetime.now()))
        for sesi in (1, 2, 3):
            s.add(Ketersediaan(periode_id=p.id, dosen_kode="AAA",
                               tanggal=date(2026, 8, 7), sesi=sesi, bisa=False,
                               sumber=SumberKetersediaan.telegram,
                               dikonfirmasi_at=datetime.now()))
        s.commit()

    pratinjau = minta_tambahan(kirim=False, aktor="uji")
    assert "wajib hadir di 3 sidang" in pratinjau, pratinjau
    assert "sesi terbuka 1" in pratinjau and "kurang 2" in pratinjau, pratinjau
    # Kalimat ke dosennya harus menyebut mahasiswanya, bukan cuma angka.
    with SessionLocal() as s:
        pp = s.scalar(select(Periode))
        teks = _pesan_tambahan("Dosen A", 3, 1, ["1301220001 Mahasiswa 1"], pp)
    assert "Pembimbing 1 untuk 3 mahasiswa" in teks and "1301220001" in teks, teks
    assert "membuka setidaknya 2 sesi" in teks, teks
    print("OK, C5 menghitung kekurangan dan menyebut mahasiswa yang tertahan")
    print()
    print(status())
