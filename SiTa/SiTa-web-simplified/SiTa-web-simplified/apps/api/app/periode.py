"""
Stage 1: the admin starts a period (alur-jadwal.md section 4).

The bot is only alive about four months a year, two per semester. So the first thing it
has to do on waking is establish the two facts nothing else can work without: which
spreadsheet, and which dates. Neither can be inferred. The sheet link is new every
semester and the sidang dates exist nowhere in the file.

Everything downstream depended on those two and nobody supplied them. The period used
to be created with `tanggal_mulai = date.today()` for both ends, a one-day period, and
the 3 to 7 August range that made testing look fine came from a hardcoded line in an
old script. The solver, the question put to lecturers, and every parsed date read from
that placeholder.

Both inputs are echoed before they are stored, for the same reason a lecturer's parsed
availability is echoed: a misread date range would not fail loudly, it would quietly
schedule the wrong week.

Run:  python -m app.periode
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import func, select

from .config import SHEET_ID
from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Jadwal, Ketersediaan, Mahasiswa, Periode,
                     Permintaan, Ruang, StatusPeriode)
from .nlu.ketersediaan import BULAN

# The id is the long run between /d/ and the next slash. Accepting a bare id too,
# because the admin may well paste just that.
ID_DARI_URL = re.compile(r"/spreadsheets/d/([a-zA-Z0-9_-]{20,})")
ID_TELANJANG = re.compile(r"^[a-zA-Z0-9_-]{20,}$")

# "3 sampai 7 Agustus 2026", "3-7 Agustus 2026", "3 Agustus sampai 7 Agustus 2026",
# "03/08/2026 sampai 07/08/2026". One month named, or two, or none at all.
PEMISAH = r"(?:s/?d|sd|sampai(?:\s+dengan)?|hingga|[-–—]|s\.d\.)"
RENTANG_SATU_BULAN = re.compile(
    rf"(?<!\d)(\d{{1,2}})\s*{PEMISAH}\s*(\d{{1,2}})\s+([a-z]+)\s*(\d{{4}})?", re.I)
RENTANG_DUA_BULAN = re.compile(
    rf"(?<!\d)(\d{{1,2}})\s+([a-z]+)\s*(\d{{4}})?\s*{PEMISAH}\s*"
    rf"(\d{{1,2}})\s+([a-z]+)\s*(\d{{4}})?", re.I)
RENTANG_ANGKA = re.compile(
    rf"(?<!\d)(\d{{1,2}})[/-](\d{{1,2}})[/-](\d{{4}})\s*{PEMISAH}\s*"
    rf"(\d{{1,2}})[/-](\d{{1,2}})[/-](\d{{4}})")

# The availability deadline (TANYA-28), a SINGLE date and therefore the dangerous one to
# read. It only ever counts when a word announces it, because a lone date in the same
# message is far more likely to be part of the sidang range. The whole matched phrase is
# then cut out before the range is parsed, so the two can never read each other's dates.
# The filler between the keyword and the date is letters only, never \w. With \w the
# words "batas pengisian 20 Juli" let the filler swallow the "2" of "20" and the deadline
# came back as the 0th of July.
# Jatah kata pengisi berlaku untuk SEMUA kata kuncinya, bukan cuma "batas". Sampai 20
# Agustus 2026 jatah itu menempel di "batas" saja, jadi "batas pengisian 23 Agustus"
# terbaca sementara "deadline pengisian 23 Agustus" tidak, dan bot meminta ulang batas
# yang admin sudah tulis di kalimat yang sama. Ketahuan waktu Iqbal menguji di produksi.
BATAS_KATA = (r"(?:batas(?:\s+akhir)?|deadline|tenggat|"
              r"paling\s+lambat|selambat[- ]lambatnya|terakhir)(?:\s+[a-z]+){0,2}")
BATAS_RE = re.compile(
    rf"{BATAS_KATA}\s*:?\s*(?:pada\s+|tanggal\s+|tgl\s+)?"
    r"(\d{1,2})\s*(?:[/-]\s*(\d{1,2})\s*[/-]\s*(\d{4})|([a-z]+)\s*(\d{4})?)", re.I)
TANPA_BATAS = re.compile(
    r"\b(?:tanpa\s+batas|belum\s+ada\s+(?:batas|deadline)|batas(?:nya)?\s+"
    r"(?:belum|menyusul|nanti)|tidak\s+ada\s+(?:batas|deadline))\b", re.I)


def sheet_aktif(sheet_id: str | None = None) -> str:
    """Which spreadsheet to work on, resolved in one place.

    Three sources, in this order: what the caller passed, what the running period
    stores, and only then SHEET_ID from .env.

    The period has to win over .env, and it did not. `mulai periode` stored the new
    link on the period while every other module kept reading the environment, so a new
    semester's link was saved and then ignored: the bot would have written the new
    schedule into the previous semester's file. .env stays as the fallback for the very
    first run, before any period exists.
    """
    if sheet_id and sheet_id.strip():
        return sheet_id.strip()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if p and p.sheet_id:
            return p.sheet_id
    return (SHEET_ID or "").strip()


def id_sheet(teks: str) -> str | None:
    """Pull a spreadsheet id out of whatever the admin pasted."""
    teks = (teks or "").strip()
    m = ID_DARI_URL.search(teks)
    if m:
        return m.group(1)
    for kata in teks.split():
        if ID_TELANJANG.match(kata):
            return kata
    return None


def urai_rentang(teks: str, tahun_default: int | None = None
                 ) -> tuple[date, date] | None:
    """Parse a sidang date range. Returns None rather than guessing.

    None is the important half. A range the bot half-understood is worse than one it
    refuses, because the refusal gets corrected in the next message and the guess gets
    scheduled.
    """
    t = " ".join((teks or "").lower().split())
    thn = tahun_default or date.today().year

    m = RENTANG_ANGKA.search(t)
    if m:
        d1, b1, t1, d2, b2, t2 = (int(x) for x in m.groups())
        try:
            return date(t1, b1, d1), date(t2, b2, d2)
        except ValueError:
            return None

    m = RENTANG_DUA_BULAN.search(t)
    if m:
        d1, nb1, t1, d2, nb2, t2 = m.groups()
        b1, b2 = BULAN.get(nb1), BULAN.get(nb2)
        if b1 and b2:
            try:
                # A year written only at the end applies to both, which is how people
                # write it: "28 Agustus sampai 4 September 2026".
                return (date(int(t1 or t2 or thn), b1, int(d1)),
                        date(int(t2 or t1 or thn), b2, int(d2)))
            except ValueError:
                return None

    m = RENTANG_SATU_BULAN.search(t)
    if m:
        d1, d2, nb, th = m.groups()
        b = BULAN.get(nb)
        if b:
            try:
                return (date(int(th or thn), b, int(d1)),
                        date(int(th or thn), b, int(d2)))
            except ValueError:
                return None
    return None


def urai_batas(teks: str, tahun_default: int | None = None) -> tuple[date | None, str]:
    """Pull the availability deadline out, and return the text with it removed.

    Returning the leftover text is the point. "batas pengisian 20 Juli, sidang 3 sampai
    7 Agustus 2026" holds three dates and only two of them are a range; cutting the
    deadline phrase out first is what stops the range parser from ever seeing 20 Juli.
    """
    t = " ".join((teks or "").split())
    thn = tahun_default or date.today().year
    m = BATAS_RE.search(t)
    if not m:
        return None, t
    hari, bln_angka, thn_angka, nama_bulan, thn_nama = m.groups()
    try:
        if bln_angka:
            tgl = date(int(thn_angka), int(bln_angka), int(hari))
        else:
            b = BULAN.get((nama_bulan or "").lower())
            if not b:
                return None, t
            tgl = date(int(thn_nama or thn), b, int(hari))
    except ValueError:
        return None, t
    return tgl, (t[:m.start()] + " " + t[m.end():]).strip()


def periksa_batas(batas: date, mulai: date) -> str | None:
    """Reasons to refuse a deadline. None when it is usable."""
    if batas >= mulai:
        return (f"Batas pengisian ({batas:%d-%m-%Y}) jatuh pada atau sesudah hari "
                f"sidang pertama ({mulai:%d-%m-%Y}). Jadwal harus sudah tersusun "
                "sebelum sidang dimulai, jadi batasnya perlu lebih awal.")
    if batas < date.today():
        return (f"Batas pengisian ({batas:%d-%m-%Y}) sudah lewat hari ini. "
                "Mohon dipastikan tanggalnya, atau sebutkan yang baru.")
    return None


def periksa_rentang(a: date, b: date) -> str | None:
    """Reasons to refuse a range outright. Returns None when it is usable."""
    if b < a:
        return "Tanggal selesai lebih awal daripada tanggal mulai."
    hari = (b - a).days + 1
    if hari > 60:
        return (f"Rentangnya {hari} hari. Periode sidang biasanya satu sampai dua "
                "pekan, jadi ini kelihatan seperti salah ketik.")
    if all((a + timedelta(days=i)).weekday() >= 5 for i in range(hari)):
        return "Rentang itu seluruhnya akhir pekan, tidak ada hari kerja di dalamnya."
    return None


def _hari_kerja(a: date, b: date) -> int:
    return sum(1 for i in range((b - a).days + 1)
               if (a + timedelta(days=i)).weekday() < 5)


def terpakai(s, p: Periode) -> dict[str, int]:
    """What a period already holds. Empty dict means nothing has happened in it yet.

    This is what decides whether restating the dates corrects a typo or starts a new
    semester. Counting rows rather than reading `status`, because status only advances
    when someone reaches the step that sets it, while a single confirmed availability
    answer already makes the period real to the lecturer who gave it.
    """
    isi = {
        "ketersediaan": s.scalar(select(func.count()).select_from(Ketersediaan)
                                 .where(Ketersediaan.periode_id == p.id)) or 0,
        "permintaan": s.scalar(select(func.count()).select_from(Permintaan)
                               .where(Permintaan.periode_id == p.id)) or 0,
        "sidang": s.scalar(select(func.count()).select_from(Jadwal)
                           .where(Jadwal.periode_id == p.id)) or 0,
    }
    return {k: v for k, v in isi.items() if v}


def mulai(teks: str, konfirmasi: bool = False, aktor: str = "admin") -> str:
    """Read a sheet link and a date range out of one admin message.

    Both may arrive in the same sentence or in separate ones, so whatever is present is
    used and whatever is missing is named. Naming what is missing is the whole job here:
    the admin cannot supply what she is not told is absent.
    """
    init_db()
    sid = id_sheet(teks)
    # Deadline first, and the range from what is left. Three dates in one sentence is
    # the normal case now, and this is what keeps them apart.
    batas, sisa = urai_batas(teks)
    tanpa_batas = bool(TANPA_BATAS.search(teks or ""))
    rentang = urai_rentang(sisa)

    if not sid and not rentang:
        return ("Untuk memulai periode sidang, saya perlu tiga hal dalam satu pesan:\n\n"
                "1. Link Google Sheet-nya, yang sudah dibagikan ke service account "
                "bot.\n"
                "2. Rentang tanggal sidangnya.\n"
                "3. Batas akhir dosen mengisi ketersediaan.\n\n"
                "Contoh:\n"
                "\"https://docs.google.com/spreadsheets/d/1AbC.../edit "
                "sidang 3 sampai 7 Agustus 2026, batas pengisian 20 Juli\"\n\n"
                "Bila batasnya memang belum ditentukan, sebutkan \"tanpa batas\".")
    if not sid:
        return ("Rentang tanggalnya sudah saya terima, tapi link Google Sheet-nya "
                "belum ada.\n\n"
                "Mohon dikirimkan link sheet-nya, dan pastikan sudah dibagikan ke "
                "service account bot sebagai Editor.")
    if not rentang:
        return ("Link sheet-nya sudah saya terima, tapi rentang tanggal sidangnya "
                "belum ada.\n\n"
                "Mohon disebutkan, contoh: \"sidang 3 sampai 7 Agustus 2026\".")

    a, b = rentang
    if keluhan := periksa_rentang(a, b):
        return f"{keluhan}\n\nMohon dikirimkan ulang rentang tanggalnya."
    if batas and (keluhan := periksa_batas(batas, a)):
        return f"{keluhan}"
    if not batas and not tanpa_batas:
        return ("Link dan rentang tanggalnya sudah saya terima. Satu lagi yang belum: "
                "batas akhir dosen mengisi ketersediaan.\n\n"
                "Ini yang menentukan kapan daftar dosen yang belum menjawab saya "
                "keluarkan untuk dikejar satu per satu.\n\n"
                "Contoh: \"batas pengisian 20 Juli\". "
                "Bila memang belum ditentukan, sebutkan \"tanpa batas\".")

    from .dosen_bot import tgl_id
    baris_batas = (f"Batas pengisian ketersediaan:\n{tgl_id(batas)}" if batas
                   else "Batas pengisian ketersediaan:\nbelum ditentukan")
    if not konfirmasi:
        # A used period is about to be archived, and the admin has to see that BEFORE
        # confirming. Iqbal found the old behaviour by accident: the previous period was
        # silently reused and last semester's answers carried into the new one. Naming
        # what is at stake is the whole difference between an archive and a loss.
        peringatan = ""
        with SessionLocal() as s_:
            lama_ = s_.scalar(select(Periode).where(Periode.sheet_id == sid)
                              .order_by(Periode.id.desc()))
            isi_ = terpakai(s_, lama_) if lama_ else {}
            if isi_:
                rinci = ", ".join(f"{v} {k}" for k, v in isi_.items())
                peringatan = (
                    f"PERHATIAN: sheet ini sudah dipakai periode \"{lama_.nama}\" "
                    f"({lama_.tanggal_mulai:%d-%m-%Y} sampai "
                    f"{lama_.tanggal_selesai:%d-%m-%Y}), berisi {rinci}.\n\n"
                    "Melanjutkan berarti periode itu DITUTUP dan menjadi riwayat, lalu "
                    "periode baru dimulai dari nol: ketersediaan dosen kosong lagi dan "
                    "semua dosen perlu ditanya ulang. Jadwal lamanya tetap tersimpan dan "
                    "dipakai sebagai riwayat plotting.\n\n"
                    "Bila yang Ibu maksud hanya membetulkan tanggal periode yang sedang "
                    "berjalan, jangan lanjutkan: sebutkan saja koreksinya.\n\n")
        return (peringatan
                + f"Sebelum saya simpan, mohon dipastikan dulu.\n\n"
                f"Periode sidang:\n"
                f"{tgl_id(a)}\n"
                f"sampai {tgl_id(b)}\n"
                f"{_hari_kerja(a, b)} hari kerja, 4 sesi per hari\n\n"
                f"{baris_batas}\n\n"
                f"Google Sheet:\n{sid}\n\n"
                f"Sudah benar? Bila ya, saya akan membaca sheet-nya dan mengimpor "
                f"datanya sekarang.")

    # Access is proven before anything is stored. A period pointing at a sheet the bot
    # cannot open is a dead end the admin would only discover several steps later.
    try:
        from .sheets import open_sheet
        sh = open_sheet(sid)
        judul = sh.title
    except Exception as e:
        return (f"Saya tidak bisa membuka sheet itu: {e}\n\n"
                "Yang paling sering terlewat: sheet-nya belum dibagikan ke service "
                "account bot. Buka Share di Google Sheet, tempel alamat email service "
                "account, beri akses Editor, lalu coba lagi.")

    with SessionLocal() as s:
        lama = s.scalar(select(Periode).where(Periode.sheet_id == sid)
                        .order_by(Periode.id.desc()))
        # A period that has been USED is never reused: it is archived and a new row
        # begins. This is the bug Iqbal called fatal. The row was keyed on sheet_id, so
        # starting a fresh semester on the same spreadsheet silently kept last semester's
        # availability, requests and schedule, and the new period opened holding answers
        # no lecturer had given for it.
        #
        # The old comment here feared that two periods on one sheet would make "the
        # latest period" ambiguous. It does not: every reader orders by id, so the newest
        # row wins.
        #
        # An UNUSED period is still reused, because the common reason to restate the
        # dates is a typo, and minting an empty row per correction litters the table and
        # the history with periods that never happened.
        p = lama if (lama is not None and not terpakai(s, lama)) else None
        baru = p is None
        if baru:
            p = Periode(nama=judul, sheet_id=sid, tanggal_mulai=a, tanggal_selesai=b,
                        batas_ketersediaan=batas)
            s.add(p)
            if lama is not None:
                # The finished period becomes its own history with nothing copied:
                # `riwayat` reads past sittings straight from `jadwal`.
                lama.status = StatusPeriode.final
        else:
            p.nama, p.tanggal_mulai, p.tanggal_selesai = judul, a, b
            # An explicit "tanpa batas" clears a deadline set earlier; silence leaves it
            # alone, so restating the dates does not quietly drop a date already agreed.
            if batas or tanpa_batas:
                p.batas_ketersediaan = batas
        s.add(AuditLog(aktor=aktor, aksi="mulai_periode", entitas="periode",
                       entitas_id=str(p.id) if p.id else "baru",
                       detail={"sheet": sid, "mulai": a.isoformat(),
                               "selesai": b.isoformat(), "baru": baru,
                               "batas": batas.isoformat() if batas else None}))
        s.commit()
        pid = p.id

    from .importer import impor_dari_sheet
    with SessionLocal() as s:
        p = s.get(Periode, pid)
        try:
            r = impor_dari_sheet(sid, p, aktor=aktor)
        except Exception as e:
            return (f"Periode sudah tersimpan, tapi impor datanya gagal: {e}\n\n"
                    "Perbaiki di sheet lalu ketik \"impor ulang sheet\".")

    kepala = ("Periode sidang tersimpan." if baru
              else "Periode sidang diperbarui (sheet ini sudah pernah dipakai).")
    ekor = (f"\nBatas pengisian ketersediaan: {tgl_id(batas, False)}." if batas
            else "\nBatas pengisian belum ditentukan, jadi saya tidak bisa menyebutkan "
                 "tenggat apa pun ke dosen maupun mengeluarkan daftar yang belum "
                 "menjawab tepat waktu.")
    # Tanggal merah disebut DI SINI, bukan dijadikan syarat keempat sebelum periode boleh
    # dibuka. Alasannya dua: pesan pembuka sudah menuntut tiga hal sekaligus dan menolak
    # sampai ketiganya ada, dan tanggal merah sering belum diketahui saat periode dibuka.
    # Solver baru membutuhkannya saat menyusun, bukan saat membuka.
    #
    # Disebut sebagai kalimat, bukan pertanyaan yang menunggu jawaban, karena periode yang
    # tidak memuat satu pun tanggal merah adalah keadaan yang lumrah dan tidak boleh
    # menahan langkah berikutnya.
    libur = ("\n\nKalau ada tanggal merah atau hari yang tidak dipakai sidang di rentang "
             "itu, sebutkan sekarang, contohnya \"tutup 25 dan 26 Desember\". Akhir pekan "
             "sudah otomatis dilewati.")
    return (f"{kepala}\n"
            f"{tgl_id(a, False)} sampai {tgl_id(b, False)}, "
            f"{_hari_kerja(a, b)} hari kerja.{ekor}{libur}\n\n{r.pesan()}")


def ringkas(aktor: str = "admin") -> str:
    """What is set up and what is still missing. The answer to "sudah siap belum"."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return ("Belum ada periode sidang. Kirimkan link Google Sheet dan rentang "
                    "tanggal sidangnya untuk memulai.")
        n = {
            "dosen": s.scalar(select(func.count()).select_from(Dosen).where(
                Dosen.aktif.is_(True))) or 0,
            "ruang": s.scalar(select(func.count()).select_from(Ruang).where(
                Ruang.aktif.is_(True))) or 0,
            "mhs": s.scalar(select(func.count()).select_from(Mahasiswa).where(
                Mahasiswa.periode_id == p.id,
                Mahasiswa.layak_dijadwalkan.is_(True))) or 0,
            "jadwal": s.scalar(select(func.count()).select_from(Jadwal).where(
                Jadwal.periode_id == p.id)) or 0,
        }
        from .dosen_bot import tgl_id
        b = [f"Periode: {p.nama}",
             f"Tanggal: {tgl_id(p.tanggal_mulai, False)} sampai "
             f"{tgl_id(p.tanggal_selesai, False)} "
             f"({_hari_kerja(p.tanggal_mulai, p.tanggal_selesai)} hari kerja)",
             ("Batas pengisian ketersediaan: "
              + (tgl_id(p.batas_ketersediaan, False) if p.batas_ketersediaan
                 else "belum ditentukan")),
             f"Tahap: {p.status.value}", "",
             f"- {n['dosen']} dosen, {n['ruang']} ruang, "
             f"{n['mhs']} mahasiswa siap dijadwalkan"]

        kurang = []
        if p.tanggal_mulai == p.tanggal_selesai:
            kurang.append("rentang tanggal sidang masih satu hari, kemungkinan belum "
                          "diisi dengan benar")
        if not n["mhs"]:
            kurang.append("belum ada mahasiswa yang siap dijadwalkan")
        if not n["ruang"]:
            kurang.append("belum ada ruang")
        if p.status == StatusPeriode.impor:
            kurang.append("pengumpulan ketersediaan belum dibuka")
        if not p.batas_ketersediaan:
            # Named as missing, not enforced. Without it the bot cannot state a deadline
            # to any lecturer and cannot say when the non-responder list is due, which is
            # the whole point of TANYA-28.
            kurang.append("batas pengisian ketersediaan belum ditentukan, jadi tidak "
                          "ada tenggat yang bisa saya sebutkan ke dosen")
        if kurang:
            b += ["", "Yang masih kurang:"] + [f"- {x}" for x in kurang]
        elif n["jadwal"]:
            b += ["", f"Data lengkap, {n['jadwal']} sidang sudah tersusun."]
        else:
            b += ["", "Data lengkap, jadwal belum disusun. "
                      "Ketik \"susun jadwal\" bila ketersediaan dosen sudah masuk."]
        return "\n".join(b)


if __name__ == "__main__":
    # Both parsers, and above all the cases that must return None. A wrong range does
    # not fail loudly later, it schedules the wrong week.
    assert id_sheet("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit#gid=0") \
        == "1AbCdEfGhIjKlMnOpQrStUvWxYz"
    assert id_sheet("1AbCdEfGhIjKlMnOpQrStUvWxYz") == "1AbCdEfGhIjKlMnOpQrStUvWxYz"
    assert id_sheet("sidang 3 sampai 7 agustus") is None, "jangan mengira kata biasa id"

    assert urai_rentang("sidang 3 sampai 7 agustus 2026") == (date(2026, 8, 3), date(2026, 8, 7))
    assert urai_rentang("3-7 Agustus 2026") == (date(2026, 8, 3), date(2026, 8, 7))
    assert urai_rentang("28 agustus sampai 4 september 2026") == (date(2026, 8, 28), date(2026, 9, 4))
    assert urai_rentang("03/08/2026 s/d 07/08/2026") == (date(2026, 8, 3), date(2026, 8, 7))
    assert urai_rentang("3 sampai 7 agustus", 2027) == (date(2027, 8, 3), date(2027, 8, 7))
    assert urai_rentang("minggu depan") is None
    assert urai_rentang("30 februari sampai 3 maret 2026") is None, "tanggal mustahil"
    assert urai_rentang("") is None

    assert periksa_rentang(date(2026, 8, 7), date(2026, 8, 3)), "terbalik harus ditolak"
    assert periksa_rentang(date(2026, 8, 3), date(2026, 12, 3)), "4 bulan harus ditolak"
    assert periksa_rentang(date(2026, 8, 8), date(2026, 8, 9)), "sabtu-minggu saja ditolak"
    assert periksa_rentang(date(2026, 8, 3), date(2026, 8, 7)) is None
    assert _hari_kerja(date(2026, 8, 3), date(2026, 8, 9)) == 5

    # Batas pengisian (TANYA-28). Yang paling penting bukan bahwa tanggalnya terbaca,
    # tapi bahwa ia TIDAK ikut terbaca sebagai rentang sidang, dan sebaliknya.
    penuh = ("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit "
             "sidang 3 sampai 7 Agustus 2026, batas pengisian 20 Juli")
    batas, sisa = urai_batas(penuh)
    assert batas == date(2026, 7, 20), batas
    assert urai_rentang(sisa) == (date(2026, 8, 3), date(2026, 8, 7)), urai_rentang(sisa)
    assert "20 juli" not in sisa.lower(), sisa

    assert urai_batas("deadline 20/07/2026")[0] == date(2026, 7, 20)
    assert urai_batas("paling lambat 20 Juli 2026")[0] == date(2026, 7, 20)
    assert urai_batas("batas akhir pengisian tanggal 5 Agustus 2026")[0] == date(2026, 8, 5)

    # Regresi 20 Agustus 2026. Jatah kata pengisi dulu cuma menempel di "batas", jadi
    # keempat baris berikut mengembalikan None dan bot meminta ulang batas yang admin
    # sudah tulis di kalimat yang sama. Ketahuan di produksi, bukan di sini, karena tidak
    # satu pun kasus uji memakai kata "deadline" bersama kata pengisi.
    for kalimat in ("deadline pengisian 23 Agustus 2026",
                    "tenggat pengisian 23 Agustus 2026",
                    "dengan deadline pengisian 23 Agustus 2026",
                    "terakhir mengisi 23 Agustus 2026"):
        assert urai_batas(kalimat)[0] == date(2026, 8, 23), kalimat

    # Jebakan yang komentar di atas BATAS_KATA peringatkan: kata pengisi tidak boleh
    # menelan angka pertama tanggalnya. Kalau ini jadi 2026-07-00, filler-nya \w lagi.
    assert urai_batas("batas pengisian 20 Juli 2026")[0] == date(2026, 7, 20)
    # Tanpa kata penanda, sebuah tanggal tunggal BUKAN batas. Ini yang menjaga rentang
    # sidang tidak tercuri jadi batas.
    assert urai_batas("sidang 3 sampai 7 Agustus 2026")[0] is None
    assert urai_rentang(urai_batas("sidang 3 sampai 7 Agustus 2026")[1]) == \
        (date(2026, 8, 3), date(2026, 8, 7))
    assert TANPA_BATAS.search("batasnya belum ada, tanpa batas dulu")
    assert not TANPA_BATAS.search("batas pengisian 20 Juli")

    assert periksa_batas(date(2026, 8, 3), date(2026, 8, 3)), "batas di hari sidang ditolak"
    assert periksa_batas(date(2026, 9, 1), date(2026, 8, 3)), "batas sesudah sidang ditolak"
    assert periksa_batas(date(2000, 1, 1), date(2026, 8, 3)), "batas yang sudah lewat ditolak"

    # B1, temuan demo Iqbal 11 Agustus, dan yang dia sebut fatal. Periode dicari lewat
    # sheet_id, jadi memulai semester baru di spreadsheet yang sama memakai ULANG baris
    # periode lama: ketersediaan, permintaan, dan jadwal semester lalu tetap menempel.
    from .db import SessionLocal, init_db, pakai_db_uji
    from sqlalchemy import delete
    from .models import Dosen, Ketersediaan, Periode, SumberKetersediaan
    pakai_db_uji("periode")
    init_db()

    with SessionLocal() as s_:
        for t_ in (Ketersediaan, Periode, Dosen):
            s_.execute(delete(t_))
        s_.add(Dosen(kode="AAA", nama="A", aktif=True))
        p_ = Periode(nama="lama", sheet_id="SHEET-UJI", tanggal_mulai=date(2026, 8, 3),
                     tanggal_selesai=date(2026, 8, 7))
        s_.add(p_)
        s_.flush()
        # Periode yang belum dipakai TETAP dipakai ulang: membetulkan tanggal yang salah
        # ketik tidak boleh meninggalkan baris periode kosong di riwayat.
        assert not terpakai(s_, p_), terpakai(s_, p_)

        s_.add(Ketersediaan(periode_id=p_.id, dosen_kode="AAA",
                            tanggal=date(2026, 8, 4), sesi=1, bisa=False,
                            sumber=SumberKetersediaan.telegram))
        s_.commit()
        # Satu jawaban dosen saja sudah membuat periode itu nyata bagi yang menjawabnya,
        # jadi sejak titik ini ia harus diarsipkan, bukan ditimpa.
        assert terpakai(s_, p_) == {"ketersediaan": 1}, terpakai(s_, p_)
    print("OK, periode yang sudah dipakai tidak akan ditimpa oleh periode berikutnya")

    print("OK, uji id sheet, rentang tanggal, dan batas pengisian lulus")
    print()
    print(ringkas())
