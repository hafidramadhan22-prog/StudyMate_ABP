"""
Build the .ics a lecturer receives when they accept a sitting.

Written by hand rather than with a library. The format is a dozen lines of text, the
whole file is under a kilobyte, and adding a dependency to produce it would cost more to
audit than to write. What it does need is care about three details that make calendar
files fail quietly:

Line endings must be CRLF and lines must be folded at 75 octets (RFC 5545). Outlook is
strict about both, and a file it refuses looks to the lecturer like the bot sent nothing.

The UID must be stable per sitting. Sending a corrected version later has to update the
existing entry rather than add a second one beside it, and the UID is the only thing that
decides which happens.

Times are written in local time with an explicit VTIMEZONE for Asia/Jakarta rather than
converted to UTC. A lecturer opening the file should see 08.00 because the sidang is at
08.00, not because a conversion happened to work out.

Run:  python -m app.kalender
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

# WIB has no daylight saving and has not changed offset since 1988, so a fixed block is
# honest here rather than a simplification.
TZID = "Asia/Jakarta"
VTIMEZONE = [
    "BEGIN:VTIMEZONE",
    f"TZID:{TZID}",
    "BEGIN:STANDARD",
    "DTSTART:19880101T000000",
    "TZOFFSETFROM:+0700",
    "TZOFFSETTO:+0700",
    "TZNAME:WIB",
    "END:STANDARD",
    "END:VTIMEZONE",
]


def _lipat(baris: str) -> list[str]:
    """Fold to 75 octets, continuation lines starting with one space (RFC 5545)."""
    b = baris.encode("utf-8")
    if len(b) <= 75:
        return [baris]
    keluar, sisa = [], b
    potong = 75
    while len(sisa) > potong:
        # Never split inside a multi-byte character: back off until the tail decodes.
        n = potong
        while n > 1:
            try:
                bagian = sisa[:n].decode("utf-8")
                break
            except UnicodeDecodeError:
                n -= 1
        keluar.append(bagian)
        sisa = sisa[n:]
        potong = 74                     # continuation lines carry a leading space
    keluar.append(sisa.decode("utf-8"))
    return [keluar[0]] + [" " + x for x in keluar[1:]]


def _lolos(teks: str) -> str:
    """Escape the four characters RFC 5545 reserves inside a value."""
    return (str(teks or "").replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _cap(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


def ics(*, uid: str, mulai: datetime, selesai: datetime, judul: str,
        lokasi: str, keterangan: str, dibuat: datetime | None = None,
        metode: str | None = "PUBLISH", urutan: int = 0) -> str:
    """One VEVENT, ready to send. Returns the file contents as text.

    PUBLISH is the default because it was tested and works: Android, iOS, and Outlook
    all import the file correctly.

    It briefly looked broken on Outlook desktop, and the diagnosis was wrong. Tapping
    the file from the Mail view does not switch Outlook to Calendar, so nothing appears
    to happen; opening Calendar shows the import dialog with the file already loaded.
    That is Outlook's navigation, not the file. `metode=None` stays available because
    the experiment is worth keeping reachable, but the default follows the evidence.

    REQUEST is never used. It would put Accept and Decline buttons inside the calendar
    entry, and those mail a reply to an organiser address nobody runs, so the lecturer
    would press them and nothing would ever arrive.
    """
    return _bungkus([_vevent(uid=uid, mulai=mulai, selesai=selesai, judul=judul,
                            lokasi=lokasi, keterangan=keterangan, dibuat=dibuat,
                            urutan=urutan)], metode)


def _vevent(*, uid: str, mulai: datetime, selesai: datetime, judul: str,
            lokasi: str, keterangan: str, dibuat: datetime | None = None,
            urutan: int = 0) -> list[str]:
    """Baris VEVENT untuk SATU sidang, tanpa pembungkus VCALENDAR.

    Dipisah supaya banyak sidang bisa masuk ke SATU berkas. Standarnya memang
    mengizinkan: satu VCALENDAR boleh memuat berapa pun VEVENT, dan tiap acara tetap
    punya UID sendiri sehingga kalender tetap bisa memperbarui acara yang benar.
    """
    dibuat = dibuat or datetime.now()
    return [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        # SEQUENCE is what lets a later file MOVE the event instead of adding a second
        # one. A calendar that already holds this UID ignores an update whose sequence
        # is not higher, so sending 0 twice is the same as sending it once.
        f"SEQUENCE:{int(urutan)}",
        f"DTSTAMP:{_cap(dibuat)}",
        f"DTSTART;TZID={TZID}:{_cap(mulai)}",
        f"DTEND;TZID={TZID}:{_cap(selesai)}",
        f"SUMMARY:{_lolos(judul)}",
        f"LOCATION:{_lolos(lokasi)}",
        f"DESCRIPTION:{_lolos(keterangan)}",
        "STATUS:CONFIRMED",
        "TRANSP:OPAQUE",
        # A reminder the lecturer did not ask for is still better than one they needed
        # and did not get, and 30 minutes is the walk plus the room.
        "BEGIN:VALARM",
        "TRIGGER:-PT30M",
        "ACTION:DISPLAY",
        "DESCRIPTION:Sidang tugas akhir 30 menit lagi",
        "END:VALARM",
        "END:VEVENT",
    ]


def _bungkus(acara: list[list[str]], metode: str | None = "PUBLISH") -> str:
    """Satu berkas .ics dari satu ATAU BANYAK VEVENT.

    Standar iCalendar memang mengizinkan satu VCALENDAR memuat berapa pun VEVENT, dan
    tiap acara tetap memegang UID-nya sendiri, jadi kalender tetap memperbarui acara
    yang benar alih-alih menumpuk duplikat.

    Ada karena temuan demo 16 Agustus: dosen yang menerima lima sidang menerima lima
    lampiran terpisah, dan Pak Rifki menyebutnya langsung. Lima berkas berarti lima kali
    ketuk, dan di Outlook desktop lima kali dialog impor.
    """
    baris = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SiTa//Sidang TA FIF Telkom University//ID",
        "CALSCALE:GREGORIAN",
        *([f"METHOD:{metode}"] if metode else []),
        *VTIMEZONE,
        *[x for satu in acara for x in satu],
        "END:VCALENDAR",
    ]
    dilipat = [x for b in baris for x in _lipat(b)]
    return "\r\n".join(dilipat) + "\r\n"


def untuk_sidang(j, m, peran: str, mulai: time, selesai: time,
                 nama_dosen: str = "") -> tuple[str, str]:
    """Build the file for one sitting. Returns (filename, contents)."""
    awal = datetime.combine(j.tanggal, mulai)
    akhir = datetime.combine(j.tanggal, selesai)
    judul = f"Sidang TA: {m.nama} ({m.nim})"
    ket = "\n".join([
        f"Mahasiswa: {m.nama} ({m.nim})",
        f"Judul: {m.judul or 'belum tercatat'}",
        f"Peran Bapak/Ibu: {peran}",
        f"Pembimbing: {m.pemb1 or '-'} dan {m.pemb2 or '-'}",
        f"Penguji: {j.penguji1} dan {j.penguji2}",
        "",
        "Dikirim otomatis oleh bot penjadwalan sidang FIF Telkom University.",
    ])
    # Built from period, student and lecturer, NOT from j.id. Re-solving deletes every
    # Jadwal row and inserts new ones, so a UID keyed on j.id changes every time the
    # schedule is rebuilt, and the lecturer ends up with the old sitting still sitting in
    # their calendar next to the new one. Period plus NIM plus lecturer survives that:
    # it is the same defence, so it is the same calendar entry.
    #
    # The lecturer is part of the key because two people at one sitting must not share a
    # UID, or the second file would overwrite the first in a shared calendar.
    #
    # Domainnya berubah dari @sijadwal.fif ke @sita.fif pada 12 Agustus, dan itu memutus
    # kesinambungan yang paragraf di atas justru menjaga: berkas .ics yang dikirim sesudah
    # ini dianggap ACARA BARU oleh kalender, bukan pembaruan acara lama.
    #
    # Aman dilakukan HARI ITU dan tidak akan aman lagi sesudahnya. Yang pernah memasukkan
    # .ics ke kalender waktu itu cuma satu orang, dengan data dummy, di demo. Begitu
    # produksi jalan, 183 dosen memegang acara ber-UID lama, dan perubahan seperti ini
    # akan meninggalkan dua acara di kalender tiap orang tanpa ada yang tahu sebabnya.
    #
    # Kalau nama sistem ini berubah lagi, domain di sini JANGAN ikut diganti.
    uid = (f"sidang-{j.periode_id}-{m.nim}-"
           f"{(nama_dosen or peran).replace(' ', '')}@sita.fif")
    # versi already counts re-solves, so it is exactly the sequence number a calendar
    # needs. No extra bookkeeping, and it cannot drift out of step with the schedule.
    berkas = f"sidang-{m.nim}-{j.tanggal:%Y%m%d}.ics"
    return berkas, ics(uid=uid, mulai=awal, selesai=akhir, judul=judul,
                       lokasi=f"Ruang {j.ruang}", keterangan=ket,
                       urutan=getattr(j, "versi", 0) or 0)


def untuk_banyak(sidang: list, kode_dosen: str) -> tuple[str, str]:
    """SATU berkas untuk seluruh sidang seorang dosen. Returns (nama berkas, isi).

    `sidang` berisi tuple `(jadwal, mahasiswa, peran, mulai, selesai)`, urutan yang sama
    dengan argumen `untuk_sidang`.

    Temuan demo 16 Agustus. Dosen yang menerima lima sidang sekaligus menerima lima
    lampiran, dan tiap satunya harus diketuk sendiri. UID tiap acara tetap dihitung
    dengan cara yang sama persis seperti berkas tunggal, jadi dosen yang sudah pernah
    memasukkan berkas tunggal tidak mendapat acara ganda: kalendernya mengenali UID yang
    sama lalu memperbaruinya.

    Berkas tunggal TIDAK dihapus. Ia masih dipakai waktu dosen menerima satu sidang, dan
    di situ satu berkas memang lebih tepat daripada bundel berisi satu.
    """
    acara = []
    for j, m, peran, mulai, selesai in sidang:
        satu = untuk_sidang(j, m, peran, mulai, selesai, kode_dosen)[1]
        # VEVENT dipetik kembali dari berkas tunggalnya, bukan dibangun ulang di sini.
        # Dua jalur pembangunan akan berbeda diam-diam suatu hari, dan yang berbeda
        # justru UID, yang akibatnya baru terlihat sebagai acara ganda di kalender 183
        # orang.
        baris = satu.split("\r\n")
        i, k = baris.index("BEGIN:VEVENT"), baris.index("END:VEVENT")
        acara.append(baris[i:k + 1])
    return f"jadwal-sidang-{kode_dosen}.ics", _bungkus(acara)


if __name__ == "__main__":
    class J:
        id, tanggal, sesi, ruang = 7, date(2026, 8, 5), 1, "TULT 0501"
        periode_id, versi = 1, 1
        penguji1, penguji2 = "BBB", "CCC"

    class M:
        nim, nama = "1301220001", "Ahmad Fauzi"
        judul = ("Deteksi Anomali Jaringan Menggunakan Pendekatan Pembelajaran Mesin "
                 "dengan Studi Kasus Trafik Kampus, sebuah judul yang sengaja panjang")
        pemb1, pemb2 = "AAA", "DDD"

    nama, isi = untuk_sidang(J(), M(), "Penguji 1", time(8, 0), time(9, 30), "BBB")

    assert nama == "sidang-1301220001-20260805.ics", nama
    assert isi.endswith("\r\n") and "\n" not in isi.replace("\r\n", "")
    for baris in isi.split("\r\n"):
        assert len(baris.encode()) <= 75, f"baris {len(baris.encode())} oktet: {baris[:40]}"
    assert "DTSTART;TZID=Asia/Jakarta:20260805T080000" in isi
    assert "DTEND;TZID=Asia/Jakarta:20260805T093000" in isi
    # PUBLISH by default, and never REQUEST: REQUEST would put Accept and Decline
    # inside the calendar entry, mailing a reply to an organiser nobody runs.
    assert "METHOD:PUBLISH" in isi and "METHOD:REQUEST" not in isi
    # The whole point of the UID change: re-solving replaces every Jadwal row, so a UID
    # built from j.id would change and the lecturer would collect one calendar entry per
    # re-solve. Rule TANYA-18 made re-solving common, which is what turned this from
    # theoretical into something a lecturer would actually see.
    class J2:                       # same sitting after a re-solve: new id, new slot
        id, tanggal, sesi, ruang = 91, date(2026, 8, 6), 3, "TULT 0502"
        periode_id, versi = 1, 2
        penguji1, penguji2 = "AAA", "BBB"
    _, lama = untuk_sidang(J(), M(), "Penguji 1", time(8, 0), time(9, 30), "AAA")
    _, baru = untuk_sidang(J2(), M(), "Penguji 1", time(13, 0), time(14, 30), "AAA")
    uid_lama = [x for x in lama.splitlines() if x.startswith("UID:")][0]
    uid_baru = [x for x in baru.splitlines() if x.startswith("UID:")][0]
    assert uid_lama == uid_baru, f"UID berubah setelah susun ulang: {uid_lama} vs {uid_baru}"
    assert "SEQUENCE:1" in lama and "SEQUENCE:2" in baru, "sequence tidak naik"
    print("OK, susun ulang memindahkan acara yang sama, bukan menambah acara kedua")

    # Two lecturers at one sitting must still differ, or the second file overwrites the
    # first in a shared calendar.
    _, b = untuk_sidang(J(), M(), "Penguji 2", time(8, 0), time(9, 30), "BBB")
    assert [x for x in b.splitlines() if x.startswith("UID:")][0] != uid_lama

    assert "METHOD:" not in ics(uid="x", mulai=datetime(2026, 8, 5, 8),
                                selesai=datetime(2026, 8, 5, 9), judul="a",
                                lokasi="b", keterangan="c", metode=None)
    # The long title must be folded, and folding must be reversible.
    kembali = isi.replace("\r\n ", "")
    assert "Pembelajaran Mesin" in kembali, "lipatan merusak isi"
    assert isi.count("UID:") == 1
    # Two lecturers at the same sitting must not collide.
    _n1, i1 = untuk_sidang(J(), M(), "Penguji 1", time(8, 0), time(9, 30), "BBB")
    _n2, i2 = untuk_sidang(J(), M(), "Penguji 2", time(8, 0), time(9, 30), "CCC")
    assert i1.split("UID:")[1] != i2.split("UID:")[1], "UID harus beda per dosen"

    # SATU berkas untuk banyak sidang, temuan demo 16 Agustus.
    class J3:
        id, tanggal, sesi, ruang = 9, date(2026, 8, 6), 3, "TULT 0503"
        periode_id, versi = 1, 1
        penguji1, penguji2 = "BBB", "EEE"

    class M3:
        nim, nama = "1301220002", "Siti Rahma"
        judul, pemb1, pemb2 = "Judul lain", "AAA", None

    nama_b, bundel = untuk_banyak(
        [(J(), M(), "Penguji 1", time(8, 0), time(9, 30)),
         (J3(), M3(), "Penguji 2", time(13, 0), time(14, 30))], "BBB")
    assert nama_b == "jadwal-sidang-BBB.ics", nama_b
    assert bundel.count("BEGIN:VEVENT") == 2, bundel.count("BEGIN:VEVENT")
    assert bundel.count("BEGIN:VCALENDAR") == 1, "bundel harus satu VCALENDAR"
    assert bundel.count("END:VCALENDAR") == 1
    # UID-nya HARUS sama persis dengan berkas tunggal, atau dosen yang sudah memasukkan
    # berkas tunggal mendapat acara kedua alih-alih pembaruan.
    assert "UID:sidang-1-1301220001-BBB@sita.fif" in bundel, "UID bundel bergeser"
    assert "UID:sidang-1-1301220002-BBB@sita.fif" in bundel
    for baris in bundel.split("\r\n"):
        assert len(baris.encode()) <= 75, f"baris {len(baris.encode())} oktet"
    print(f"OK, {bundel.count('BEGIN:VEVENT')} sidang dalam satu berkas, "
          "UID-nya sama dengan berkas tunggal")

    print("OK, uji ics lulus")
    print()
    print(isi.replace("\r\n", "\n"))
