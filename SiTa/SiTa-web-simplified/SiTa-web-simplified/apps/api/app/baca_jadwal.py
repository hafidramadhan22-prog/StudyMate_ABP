"""
Read the admin's hand edits to the schedule back out of her sheet, and verify them.

Import cannot do this, and never will. Import reads the four source tabs, not
publish-s1if, so editing the schedule tab has no effect on the database no matter how
many times it is run. The two operations look similar from the outside and are not
related at all: one loads the inputs, this one collects an edit to the output.

She will edit that tab. She has scheduled sittings by hand in it for years, and a
system that forbids it would be worked around rather than used. So the edit is
accepted, but never blindly: a hand edit can put one lecturer in two rooms at once,
and no amount of admin authority makes that physically possible. Every proposed edit
goes through the same independent checker the solver's own output goes through, and a
hard-rule violation is refused with the precise reason.

Rows are matched by NIM rather than by sheet row. `sheet_row` shifts the moment she
inserts or sorts a row, and a schedule that reattaches itself to the wrong student is
worse than one that refuses to load.

Run:  python -m app.baca_jadwal
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select

from . import sheet_format as F
from .periode import sheet_aktif
from . import teks as T
from .db import SessionLocal, init_db
from .models import AuditLog, Jadwal, Mahasiswa, Periode, Ruang, StatusJadwal
from .penjadwalan import bangun_input

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solver"))
from penjadwal.pemeriksa import periksa  # noqa: E402

# 0-indexed positions in PUBLISH_HEADER. Read by position, like every other tab: the
# two session columns have empty header text and cannot be found by name.
KOL_NIM = 0
KOL_PENGUJI1 = 5
KOL_PENGUJI2 = 6
KOL_HARI = F.PUBLISH_COL_HARI - 1
KOL_SESI = F.PUBLISH_COL_SESI - 1
KOL_RUANG = 11


def _tanggal_dari_hari(hari: int, p: Periode):
    """Resolve a day-of-month against the period. She writes 4, not 4 August 2026.

    Walking the period is both shorter and safer than arithmetic on months: it cannot
    produce a date outside the period, and a period crossing a month boundary needs no
    special case. Ambiguity returns None rather than a guess, which only happens for a
    period longer than a month.
    """
    d, cocok = p.tanggal_mulai, []
    while d <= p.tanggal_selesai:
        if d.day == hari:
            cocok.append(d)
        d += timedelta(days=1)
    return cocok[0] if len(cocok) == 1 else None


def baca(sheet_id: str | None = None, konfirmasi: bool = False,
         aktor: str = "admin") -> str:
    """Compare the schedule tab to the database. Applies nothing unless confirmed."""
    init_db()
    sid = sheet_aktif(sheet_id)
    if not sid:
        return "Belum ada Google Sheet yang ditentukan."

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        lama = {j.mahasiswa_id: j for j in s.scalars(
            select(Jadwal).where(Jadwal.periode_id == p.id))}
        if not lama:
            return ("Belum ada jadwal di database, jadi tidak ada yang bisa "
                    "dibandingkan. Susun jadwal dulu.")
        per_nim = {m.nim: m for m in s.scalars(
            select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}
        ruang_sah = {n for (n,) in s.execute(
            select(Ruang.nama).where(Ruang.aktif.is_(True)))}

        from .sheets import open_sheet
        try:
            sh = open_sheet(sid)
            ws = F.cari_tab(sh, F.AWALAN_PENJADWALAN)
            tab_jadwal, nilai = ws.title, ws.get_all_values()
        except Exception as e:
            return f"Gagal membaca sheet: {e}"

        usul, tolak, ubah = {}, [], []
        for baris in nilai[1:]:
            if not baris or not str(baris[KOL_NIM]).strip():
                continue
            nim = str(baris[KOL_NIM]).strip()
            m = per_nim.get(nim)
            if not m:
                tolak.append(f"NIM {nim} ada di tab jadwal tapi tidak ada di data "
                             "mahasiswa periode ini")
                continue
            j = lama.get(m.id)
            if not j:
                tolak.append(f"NIM {nim} ada di tab jadwal tapi belum punya jadwal "
                             "di database")
                continue

            def sel(i):
                return str(baris[i]).strip() if i < len(baris) else ""

            try:
                hari, sesi = int(sel(KOL_HARI)), int(sel(KOL_SESI))
            except ValueError:
                tolak.append(f"{nim}: kolom hari atau sesi bukan angka "
                             f"('{sel(KOL_HARI)}', '{sel(KOL_SESI)}')")
                continue
            tgl = _tanggal_dari_hari(hari, p)
            if not tgl:
                tolak.append(f"{nim}: tanggal {hari} di luar periode sidang, atau "
                             "tidak bisa ditentukan bulannya")
                continue
            if sesi not in (1, 2, 3, 4):
                tolak.append(f"{nim}: sesi {sesi} tidak ada, hanya 1 sampai 4")
                continue
            ruang, p1, p2 = sel(KOL_RUANG), sel(KOL_PENGUJI1), sel(KOL_PENGUJI2)
            if ruang not in ruang_sah:
                tolak.append(f"{nim}: ruang '{ruang}' bukan ruang aktif")
                continue

            usul[nim] = {"nim": nim, "tanggal": tgl.isoformat(), "sesi": sesi,
                         "ruang": ruang, "penguji1": p1, "penguji2": p2}
            beda = []
            if tgl != j.tanggal:
                beda.append(f"tanggal {j.tanggal.day} jadi {tgl.day}")
            if sesi != j.sesi:
                beda.append(f"sesi {j.sesi} jadi {sesi}")
            if ruang != j.ruang:
                beda.append(f"ruang {j.ruang} jadi {ruang}")
            if p1 != j.penguji1 or p2 != j.penguji2:
                beda.append(f"penguji {j.penguji1}+{j.penguji2} jadi {p1}+{p2}")
            if beda:
                ubah.append((nim, m.nama, "; ".join(beda)))

        nim_dari_id = {m.id: m.nim for m in per_nim.values()}
        hilang = [nim_dari_id[mid] for mid in lama
                  if mid in nim_dari_id and nim_dari_id[mid] not in usul]

        if tolak:
            return ("Tab jadwal tidak bisa dibaca, tidak ada yang diubah:\n"
                    + "\n".join(T.baris(tolak, batas=15))
                    + "\n\nPerbaiki barisnya di sheet lalu coba lagi.")
        if hilang:
            return (f"{len(hilang)} sidang hilang dari tab jadwal: "
                    f"{T.daftar(hilang, batas=8)}.\n\n"
                    "Menghapus baris di sheet tidak saya artikan sebagai membatalkan "
                    "sidang, karena baris yang terhapus tidak bisa dibedakan dari "
                    "baris yang tergeser. Bila sidangnya memang hendak dibatalkan, "
                    "batalkan jadwalnya lewat perintah tersendiri.")
        if not ubah:
            return ("Tab jadwal sama dengan yang ada di database. Tidak ada yang "
                    "perlu diubah.")

        # The same independent checker the solver's own output must pass. A hand edit
        # gets no easier test than the machine's.
        data = bangun_input(p, s)
        salah = periksa(data, list(usul.values()))
        if salah:
            return (f"{len(ubah)} perubahan terbaca, tapi hasilnya melanggar aturan "
                    "sidang, jadi tidak saya simpan:\n"
                    + "\n".join(T.baris(salah, batas=12))
                    + "\n\nAturan ini bukan soal kewenangan. Satu dosen tidak bisa "
                      "berada di dua ruang pada waktu yang sama, sebanyak apa pun "
                      "yang menyetujuinya. Perbaiki di sheet lalu coba lagi.")

        if not konfirmasi:
            return (f"{len(ubah)} perubahan terbaca dari tab {tab_jadwal}, "
                    "dan semuanya lolos pemeriksaan aturan:\n"
                    + "\n".join(T.baris(
                        [f"{n} {na}: {d}" for n, na, d in ubah], batas=15))
                    + "\n\nJalankan lagi dengan konfirmasi untuk menyimpannya.")

        n = 0
        for nim, u in usul.items():
            j = lama[per_nim[nim].id]
            baru_tgl = date.fromisoformat(u["tanggal"])
            if (j.tanggal, j.sesi, j.ruang, j.penguji1, j.penguji2) != (
                    baru_tgl, u["sesi"], u["ruang"], u["penguji1"], u["penguji2"]):
                j.tanggal, j.sesi, j.ruang = baru_tgl, u["sesi"], u["ruang"]
                j.penguji1, j.penguji2 = u["penguji1"], u["penguji2"]
                # Back to draft: an edited sitting is no longer the one that was
                # approved, and letting it keep the approved stamp would make the
                # approval mean nothing.
                j.status = StatusJadwal.draft
                n += 1
        s.add(AuditLog(aktor=aktor, aksi="baca_jadwal_dari_sheet", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"diubah": n, "rincian": [x[0] for x in ubah]}))
        s.commit()

    return (f"{n} sidang diperbarui dari sheet, dan semuanya sudah diperiksa "
            "terhadap aturan sidang.\n\n"
            "Sidang yang diubah kembali berstatus draft, karena yang disetujui tadi "
            "bukan lagi jadwal yang sama. Setujui lagi bila sudah benar.")


if __name__ == "__main__":
    # The day-of-month resolver is the only piece here with logic worth a check: the
    # sheet writes 4, and the period decides whether that means 4 August or 4 September.
    class P:
        tanggal_mulai = date(2026, 8, 3)
        tanggal_selesai = date(2026, 8, 7)

    assert _tanggal_dari_hari(4, P) == date(2026, 8, 4)
    assert _tanggal_dari_hari(9, P) is None, "di luar periode harus ditolak"

    class Q:                                  # period crossing a month boundary
        tanggal_mulai = date(2026, 8, 28)
        tanggal_selesai = date(2026, 9, 4)

    assert _tanggal_dari_hari(30, Q) == date(2026, 8, 30)
    assert _tanggal_dari_hari(2, Q) == date(2026, 9, 2)
    assert _tanggal_dari_hari(15, Q) is None
    print("OK, uji tanggal dari hari lulus")
    print()
    print(baca())
