"""
Stage 7: export the finished schedule as the file SIPETA takes (alur-jadwal.md section 10).

Bu Lathifah settled the shape of this on 4 August, and one sentence decided the whole
design: **there is no API to SIPETA and none is planned** (45:06). The export is forever a
file that a human uploads. So this is where our part of the process ends, and `final`
here can only ever mean "the file was produced", never "SIPETA has it". The message says
so out loud, because a status that quietly claims more than it knows is how an admin ends
up believing a semester is filed when it is not.

The layout comes from `Template_Jadwal_Sidang.xlsx`, eleven columns. Her own published
tab carries the same eleven plus two working columns, which is the useful confirmation
that we are not inventing a format.

Refuses by default when any sitting is still unsettled. Exporting a schedule that half
the lecturers have not accepted produces a file that looks authoritative and is not, and
that file goes on to be uploaded. `paksa=True` is there for when the admin knows better,
and it says in the file's own message which sittings went out unsettled.
"""
from __future__ import annotations

import os
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import func, select

from .config import REPO_ROOT
from .db import SessionLocal
from .models import (AuditLog, Dosen, Jadwal, Mahasiswa, Periode, Sesi, StatusJadwal)

# Everything this module produces is a file the admin will look for later, so it lands in
# one folder instead of scattered beside the source spreadsheets. It also keeps the real
# exports, which DO carry student and lecturer names, in a single place to guard.
KELUARAN_DIR = REPO_ROOT / "keluaran"


def _disk_bisa_diambil() -> str | None:
    """Alasan berkas di disk tidak akan sampai ke admin, atau None kalau aman.

    Di laptop, admin tinggal membuka `keluaran/`. Di Cloud Run folder itu ikut mati
    saat kontainernya tidur, dan tidak ada satu pun cara mengambilnya kembali. Yang
    membuatnya berbahaya bukan berkasnya hilang, melainkan modul ini tetap menjawab
    "berhasil" sambil menyebutkan nama berkas yang sudah tidak ada, dan ini
    **langkah terakhir seluruh proses**: jadwalnya selesai, lalu hasilnya menguap.

    K_SERVICE hanya diisi Cloud Run sendiri, jadi ini tidak menebak.

    Penjaga sementara, bukan penyelesaian. Jalan keluarnya mengunggah hasilnya ke
    Cloud Storage lalu mengembalikan URL, dan itu dikerjakan bersama bot admin,
    karena kedua alat ini memang cuma dipanggil dari sana.
    """
    if os.environ.get("K_SERVICE"):
        return ("Ekspor belum bisa dijalankan di server. Berkasnya akan ditulis ke "
                "penyimpanan sementara yang hilang saat layanan istirahat, jadi tidak "
                "ada yang bisa mengambilnya. Untuk sekarang jalankan ekspor dari "
                "laptop. Sambungan ke penyimpanan awan menyusul bersama bot admin.")
    return None

# Template_Jadwal_Sidang.xlsx, apa adanya.
HEADER = ["NIM", "Nama", "Judul", "Pembimbing 1", "Pembimbing 2", "Penguji 1",
          "Penguji 2", "Tanggal Sidang", "Waktu Sidang", "Ruang Sidang", "Skema"]

# Only these two mean the sitting is settled. `diblast` is not: it means the message was
# sent, which says nothing about whether anyone agreed.
SIAP = (StatusJadwal.diterima, StatusJadwal.final)

# ANSWERED 10 August (Iqbal): Skema does not affect scheduling at all. It records where a
# student's paperwork came from — SIPETA, a form (usually because they were late), or HMS
# (habis masa studi). Nothing in C1-C18 reads it, and nothing should.
#
# So this is passed through, never computed. The value comes from the PENGUJI tab the
# admin fills, and THAT TAB HAS NO SKEMA COLUMN YET. Until it does, every row here is a
# guess, which is what the default below is: the same word we already write into her
# sheet, so at least our two outputs never disagree. Add the column and this stops being
# a guess without a line of code changing.
SKEMA_BAWAAN = "REGULER"

BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember")


def tanggal_panjang(d: date) -> str:
    """8 Juli 2023, the form the template's own example row uses."""
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def _jam(sesi_map: dict[int, tuple], nomor: int, dua_sesi: bool) -> str:
    """08.00 - 09.30, or 08.00 - 11.30 when the sitting occupies two sessions (C13)."""
    a, _ = sesi_map.get(nomor, (None, None))
    _, b = sesi_map.get(nomor + 1 if dua_sesi else nomor, (None, None))
    return f"{a:%H.%M} - {b:%H.%M}" if a and b else ""


def baris(periode_id: int | None = None, paksa: bool = False):
    """Rows in SIPETA order, plus what is not settled. Reads only, writes nothing."""
    with SessionLocal() as s:
        p = (s.get(Periode, periode_id) if periode_id
             else s.scalar(select(Periode).order_by(Periode.id.desc())))
        if not p:
            return None, [], Counter(), "Belum ada periode."
        pasangan = s.execute(
            select(Jadwal, Mahasiswa)
            .join(Mahasiswa, Jadwal.mahasiswa_id == Mahasiswa.id)
            .where(Jadwal.periode_id == p.id)
            .order_by(Jadwal.tanggal, Jadwal.sesi, Jadwal.ruang)).all()
        if not pasangan:
            return p, [], Counter(), "Jadwal belum disusun."

        sesi_map = {n: (a, b) for n, a, b in s.execute(
            select(Sesi.nomor, Sesi.mulai, Sesi.selesai))}
        nama = {k: n for k, n in s.execute(select(Dosen.kode, Dosen.nama))}

        belum = Counter(j.status.value for j, _ in pasangan if j.status not in SIAP)
        ambil = pasangan if paksa else [x for x in pasangan if x[0].status in SIAP]

        isi, ids = [], []
        for j, m in ambil:
            isi.append([
                m.nim, m.nama, m.judul or "",
                # Names, not codes. This file leaves our hands and is read by people who
                # never learned the three-letter codes; her published tab uses codes
                # because she reads it beside DATA DOSEN, which is a different reader.
                nama.get(m.pemb1, m.pemb1 or ""), nama.get(m.pemb2, m.pemb2 or ""),
                nama.get(j.penguji1, j.penguji1), nama.get(j.penguji2, j.penguji2),
                tanggal_panjang(j.tanggal),
                _jam(sesi_map, j.sesi, bool(m.dua_sesi)),
                j.ruang, m.skema or SKEMA_BAWAAN,
            ])
            ids.append(j.id)
        return p, list(zip(ids, isi)), belum, ""


def sipeta(periode_id: int | None = None, paksa: bool = False,
           aktor: str = "admin", berkas: str | None = None) -> str:
    """Write the export file and mark what went into it final. Returns the admin message."""
    # Diperiksa paling awal, sebelum apa pun ditandai final. Menandai lalu gagal
    # menulis meninggalkan sidang berstatus final yang tidak punya berkas.
    if alasan := _disk_bisa_diambil():
        return alasan
    p, pasangan, belum, galat = baris(periode_id, paksa)
    if galat:
        return galat
    if belum and not paksa:
        rinci = ", ".join(f"{n} {k}" for k, n in belum.most_common())
        return ("Ekspor dibatalkan, tidak ada berkas yang dibuat.\n\n"
                f"{sum(belum.values())} sidang belum beres: {rinci}.\n\n"
                "Berkas SIPETA dibaca sebagai jadwal yang sudah pasti, dan yang belum "
                "diterima dosennya masih bisa berubah. Selesaikan dulu sisanya, atau "
                "minta saya ekspor paksa kalau memang sudah diputuskan begitu.")
    if not pasangan:
        return "Tidak ada sidang yang siap diekspor."

    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(HEADER)
    for _id, row in pasangan:
        ws.append(row)

    KELUARAN_DIR.mkdir(exist_ok=True)
    tujuan = Path(berkas) if berkas else (
        KELUARAN_DIR / f"SIPETA-{p.nama}-{datetime.now():%Y%m%d-%H%M}.xlsx".replace(" ", "_"))
    try:
        wb.save(tujuan)
    except Exception as e:
        return f"Gagal menulis berkas: {e}"

    with SessionLocal() as s:
        ids = [i for i, _ in pasangan]
        for j in s.scalars(select(Jadwal).where(Jadwal.id.in_(ids))):
            j.status = StatusJadwal.final
        s.add(AuditLog(aktor=aktor, aksi="ekspor_sipeta", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"jumlah": len(ids), "berkas": str(tujuan),
                               "paksa": paksa}))
        s.commit()

    b = [f"{len(pasangan)} sidang diekspor ke format SIPETA.", "", f"Berkas: {tujuan}"]
    if belum:
        b.append("\nDiekspor paksa. Yang belum beres ikut masuk: "
                 + ", ".join(f"{n} {k}" for k, n in belum.most_common()))
    b.append("\nStatusnya sekarang final. Perlu diketahui apa artinya: final di sini "
             "berarti BERKASNYA SUDAH JADI, bukan bahwa SIPETA sudah menerimanya. "
             "Tidak ada sambungan otomatis ke SIPETA dan memang tidak direncanakan, "
             "jadi unggahannya tetap dikerjakan admin dan hanya admin yang tahu itu "
             "sudah selesai.")
    return "\n".join(b)


BELUM_HEADER = ["Kode", "Nama", "Email", "HP", "KK", "Status kepegawaian",
                "Terhubung bot", "Sudah diingatkan", "Mahasiswa dibimbing",
                "Sudah dihubungi admin", "Hasil"]


def dosen_belum_mengisi(periode_id: int | None = None, aktor: str = "admin",
                        berkas: str | None = None) -> str:
    """The chase list: everyone with no availability yet, with a way to reach them.

    Bu Lathifah's answer to TANYA-28 (22:33, 22:43): whoever has not answered by the
    deadline gets listed and chatted one by one, and while she is at it she checks
    whether they are away studying rather than merely slow. So this is a working sheet
    for a person, not a report: it carries the contacts, and it ends with two empty
    columns for her to fill in as she works down the list.

    Includes the lecturers who never linked their Telegram, which the reminder
    deliberately excludes. The reminder leaves them out because a bot cannot reach them;
    this list exists precisely because a human can, and they are the ones most likely to
    have been missed entirely.

    Supervision count is here to rank the urgency. One lecturer supervising 36 students
    blocks far more of the schedule than one supervising a single student, and nothing
    else on the row says so.
    """
    if alasan := _disk_bisa_diambil():
        return alasan
    from .blast import _sudah_jawab
    from .models import Blast, JenisBlast

    with SessionLocal() as s:
        p = (s.get(Periode, periode_id) if periode_id
             else s.scalar(select(Periode).order_by(Periode.id.desc())))
        if not p:
            return "Belum ada periode."
        sudah = _sudah_jawab(s, p)
        semua = s.scalars(select(Dosen).where(Dosen.aktif.is_(True))
                          .order_by(Dosen.kode)).all()
        belum = [d for d in semua if d.kode not in sudah]
        if not belum:
            return ("Semua dosen aktif sudah punya ketersediaan terkonfirmasi. "
                    "Tidak ada yang perlu dikejar.")

        diingatkan = {k: n for k, n in s.execute(
            select(Blast.dosen_kode, func.count()).where(
                Blast.periode_id == p.id, Blast.jenis == JenisBlast.reminder)
            .group_by(Blast.dosen_kode))}
        bimbing: dict[str, int] = {}
        for p1, p2 in s.execute(select(Mahasiswa.pemb1, Mahasiswa.pemb2).where(
                Mahasiswa.periode_id == p.id, Mahasiswa.layak_dijadwalkan.is_(True))):
            for d in (p1, p2):
                if d:
                    bimbing[d] = bimbing.get(d, 0) + 1

        # Busiest first. She will not get through 180 rows in one sitting, and the ones
        # at the top are the ones whose silence costs the most.
        belum.sort(key=lambda d: (-bimbing.get(d.kode, 0), d.kode))
        isi = [[d.kode, d.nama, d.email or "", d.hp or "", d.kk or "",
                d.status_kepegawaian or "", "ya" if d.telegram_id else "BELUM",
                diingatkan.get(d.kode, 0), bimbing.get(d.kode, 0), "", ""]
               for d in belum]

    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Belum mengisi"
    ws.append(BELUM_HEADER)
    for row in isi:
        ws.append(row)

    KELUARAN_DIR.mkdir(exist_ok=True)
    tujuan = Path(berkas) if berkas else (
        KELUARAN_DIR / f"belum-mengisi-{p.nama}-{datetime.now():%Y%m%d-%H%M}.xlsx"
        .replace(" ", "_"))
    try:
        wb.save(tujuan)
    except Exception as e:
        return f"Gagal menulis berkas: {e}"

    tak_terhubung = sum(1 for d in belum if not d.telegram_id)
    with SessionLocal() as s:
        s.add(AuditLog(aktor=aktor, aksi="ekspor_belum_mengisi", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"jumlah": len(belum), "berkas": str(tujuan)}))
        s.commit()

    from .dosen_bot import tgl_id
    b = [f"{len(belum)} dosen belum mengisi ketersediaan.", "", f"Berkas: {tujuan}"]
    if tak_terhubung:
        b.append(f"\n{tak_terhubung} di antaranya belum menghubungkan akun Telegram "
                 "sama sekali, jadi bot tidak pernah bisa menghubungi mereka. "
                 "Mereka yang paling perlu didahulukan.")
    b.append("\nDiurutkan dari yang paling banyak membimbing, karena diamnya mereka "
             "yang paling menahan jadwal. Dua kolom terakhir sengaja dikosongkan untuk "
             "diisi sambil menghubungi.")
    if p.batas_ketersediaan:
        b.append(f"\nBatas pengisian: {tgl_id(p.batas_ketersediaan, False)}.")
    return "\n".join(b)


if __name__ == "__main__":
    from .db import init_db, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('ekspor')}")
    init_db()

    from sqlalchemy import delete
    from .models import CalonPenguji, ResponsJadwal, Ruang, Undangan

    with SessionLocal() as s:
        for t in (Undangan, ResponsJadwal, Jadwal, CalonPenguji, Mahasiswa, Periode,
                  Sesi, Dosen, Ruang):
            s.execute(delete(t))
        s.add_all([Sesi(nomor=1, mulai=datetime(2026, 1, 1, 8).time(),
                        selesai=datetime(2026, 1, 1, 9, 30).time()),
                   Sesi(nomor=2, mulai=datetime(2026, 1, 1, 10).time(),
                        selesai=datetime(2026, 1, 1, 11, 30).time())])
        s.add(Ruang(nama="TULT 0501", aktif=True))
        s.add_all([Dosen(kode="AAA", nama="Prof A", aktif=True),
                   Dosen(kode="BBB", nama="Dr B", aktif=True),
                   Dosen(kode="CCC", nama="Dr C", aktif=True),
                   Dosen(kode="DDD", nama="Dr D", aktif=True)])
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7))
        s.add(p)
        s.commit()
        pid = p.id
        for i, (dua, st) in enumerate([(False, StatusJadwal.diterima),
                                       (True, StatusJadwal.diterima),
                                       (False, StatusJadwal.dispute)], start=1):
            m = Mahasiswa(periode_id=pid, nim=f"130122000{i}", nama=f"Mahasiswa {i}",
                          judul="Judul", pemb1="AAA", pemb2="BBB", dua_sesi=dua,
                          layak_dijadwalkan=True)
            s.add(m)
            s.commit()
            s.add(Jadwal(periode_id=pid, mahasiswa_id=m.id, tanggal=date(2026, 8, 3),
                         sesi=1, ruang="TULT 0501", penguji1="CCC", penguji2="DDD",
                         status=st))
        s.commit()

    # Satu sidang masih dispute, jadi ekspor harus menolak dan TIDAK membuat berkas.
    pesan = sipeta(pid, aktor="uji")
    assert "dibatalkan" in pesan and "1 dispute" in pesan, pesan
    with SessionLocal() as s:
        assert not any(j.status == StatusJadwal.final
                       for j in s.scalars(select(Jadwal))), "penolakan harus tidak mengubah apa pun"

    tujuan = REPO_ROOT / "SIPETA-uji.xlsx"
    pesan = sipeta(pid, paksa=True, aktor="uji", berkas=str(tujuan))
    assert "3 sidang diekspor" in pesan, pesan
    assert "1 dispute" in pesan, "ekspor paksa harus menyebut apa yang belum beres"
    assert "bukan bahwa SIPETA sudah menerimanya" in pesan

    import openpyxl
    wb = openpyxl.load_workbook(tujuan)
    isi = [list(r) for r in wb.active.iter_rows(values_only=True)]
    assert isi[0] == HEADER, isi[0]
    assert isi[1][3] == "Prof A" and isi[1][5] == "Dr C", isi[1]
    assert isi[1][7] == "3 Agustus 2026", isi[1][7]
    assert isi[1][8] == "08.00 - 09.30", isi[1][8]
    # C13: sidang dua sesi memakai jendela gabungan, bukan satu sesi.
    assert isi[2][8] == "08.00 - 11.30", isi[2][8]
    tujuan.unlink()

    with SessionLocal() as s:
        assert all(j.status == StatusJadwal.final for j in s.scalars(select(Jadwal)))
    print("OK, ekspor menolak jadwal yang belum beres, dan hasil paksanya benar isinya")

    # Daftar kejar (2.7). Tidak ada satu pun ketersediaan terisi di basis data uji ini,
    # jadi keempat dosen harus muncul, diurut dari yang paling banyak membimbing.
    tujuan2 = REPO_ROOT / "belum-uji.xlsx"
    pesan = dosen_belum_mengisi(pid, aktor="uji", berkas=str(tujuan2))
    assert "4 dosen belum mengisi" in pesan, pesan
    assert "belum menghubungkan akun Telegram" in pesan, pesan
    isi = [list(r) for r in openpyxl.load_workbook(tujuan2).active.iter_rows(values_only=True)]
    assert isi[0] == BELUM_HEADER, isi[0]
    # AAA dan BBB membimbing 3 mahasiswa, CCC dan DDD nol, jadi AAA/BBB di atas.
    assert {isi[1][0], isi[2][0]} == {"AAA", "BBB"}, [r[0] for r in isi[1:]]
    assert isi[1][8] == 3, isi[1]
    assert isi[1][6] == "BELUM", "dosen tanpa telegram_id harus ditandai"
    # Sel kosong terbaca None, bukan "", dan itu memang yang diinginkan: kolomnya
    # benar-benar kosong di Excel, bukan berisi teks kosong.
    assert isi[1][-1] is None and isi[1][-2] is None, isi[1]
    tujuan2.unlink()
    print("OK, daftar dosen belum mengisi keluar, terurut dari yang paling menahan")

    # Di Cloud Run kedua alat ini harus MENOLAK, bukan menulis berkas yang akan hilang
    # bersama kontainernya. Yang diuji juga bahwa penolakannya terjadi sebelum apa pun
    # berubah: sesudah ekspor dipaksa di atas, semua sidang sudah final, jadi yang
    # dibuktikan di sini penolakannya tidak ikut mengarang berkas baru.
    import os
    # Dibandingkan sebelum dan sesudah, bukan dihitung dari nol: `keluaran/` di mesin
    # ini sudah berisi hasil demo sungguhan, dan uji yang menuntutnya kosong akan gagal
    # karena berkas yang tidak ada hubungannya dengan apa yang sedang diuji.
    sebelum = set(KELUARAN_DIR.glob("*")) if KELUARAN_DIR.exists() else set()
    os.environ["K_SERVICE"] = "sita-dosen"
    try:
        for pesan in (sipeta(pid, paksa=True, aktor="uji"),
                      dosen_belum_mengisi(pid, aktor="uji")):
            assert "belum bisa dijalankan di server" in pesan, pesan
            assert "jalankan ekspor dari laptop" in pesan.lower(), pesan
        sesudah = set(KELUARAN_DIR.glob("*")) if KELUARAN_DIR.exists() else set()
        assert sesudah == sebelum, f"menolak berarti tidak menulis apa pun: {sesudah - sebelum}"
    finally:
        del os.environ["K_SERVICE"]
    print("OK, di Cloud Run ekspor menolak dengan terang, bukan menulis berkas yang hilang")
