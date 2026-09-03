"""
Run stage 1 against the real .xlsx files, locally.

Nothing here writes to the repo. The database is gitignored and the source files are
gitignored, so the real lecturer and student data never leaves the machine.

This is also how the JFA gap list for SDM gets produced (meeting 28 July, 39:12, where
Pak Rifki offered to facilitate direct access). Output goes to laporan_impor.txt and
kekurangan_dosen.csv, both gitignored, both safe to attach to an email by hand.

Run:  python -m scripts.impor_xlsx
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app import sheet_format as F  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.importer import impor  # noqa: E402
from app.models import Dosen, Periode  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WB_UTAMA = ROOT / "2526-1_Proses Penjadwalan Sidang.xlsx"
WB_KONTAK = ROOT / "Dosen FIF 2025.xlsx"

# Data pegawai dari SDM, sumber kolam penguji menurut C21: SiPProp itu data MEMBIMBING,
# data pegawai itu data MENGUJI (Pak Rifki, 19 Agustus, 13:43).
#
# Dipakai kalau ada, dan tab lama dipakai kalau tidak. Bukan kemalasan: mesin lain tidak
# punya berkas ini, dan skrip yang mati karena satu berkas opsional membuat orang
# berhenti memakainya.
#
# Diukur sebelum dipilih, bukan diduga. SDM punya 183 kode, tab lama 161, irisan 159.
# SDM menambah 24 dosen dan kehilangan dua, MUI dan UIN, yang NOL KALI dipakai di 483
# baris mahasiswa. Jadi memindah sumber tidak mengubah satu jadwal pun, dan itu diperiksa
# lebih dulu justru karena `impor` MENONAKTIFKAN dosen yang hilang dari sumbernya.
WB_PEGAWAI = ROOT / "Data Pegawai FIF per 19 Agustus 2026.xlsx"
TAB_PEGAWAI = "Sheet1"

# Named exactly, not by prefix. The prefix lookup used everywhere else cannot be used on
# THIS workbook: it keeps last year's "Penguji2223-2" beside this year's "PENGUJI 2526-1"
# and both answer to the same prefix. The Google Sheet the admin actually works in holds
# one semester at a time, which is why prefixes are safe there and not here.
TAB_DOSEN = "Dosen FIF25725"
TAB_RUANG = "Ruangan"
TAB_MAHASISWA = "PENGUJI 2526-1"


def rows_as_dicts(ws) -> list[dict]:
    it = ws.iter_rows(values_only=True)
    header = next(it)
    return [dict(zip(header, r)) for r in it if any(x is not None for x in r)]


def main() -> None:
    for f in (WB_UTAMA, WB_KONTAK):
        if not f.exists():
            raise SystemExit(f"File tidak ada: {f}")

    wb = openpyxl.load_workbook(WB_UTAMA, read_only=True, data_only=True)
    if WB_PEGAWAI.exists():
        wbp = openpyxl.load_workbook(WB_PEGAWAI, read_only=True, data_only=True)
        dosen_jfa = rows_as_dicts(wbp[TAB_PEGAWAI])
        wbp.close()
        sumber_dosen = f"data pegawai SDM ({WB_PEGAWAI.name})"
    else:
        dosen_jfa = rows_as_dicts(wb[TAB_DOSEN])
        sumber_dosen = f"tab {TAB_DOSEN}, berkas SDM tidak ada di {ROOT}"
    ruang_rows = [list(r) for r in wb[TAB_RUANG].iter_rows(values_only=True)]
    ws_m = wb[TAB_MAHASISWA]
    it = ws_m.iter_rows(values_only=True)
    mhs_header = list(next(it))
    mhs_rows = [list(r) for r in it if r[1] is not None]
    wb.close()

    wb2 = openpyxl.load_workbook(WB_KONTAK, read_only=True, data_only=True)
    dosen_kontak = rows_as_dicts(wb2["Sheet1"])
    wb2.close()

    print(f"sumber dosen: {sumber_dosen}")
    print(f"terbaca: {len(dosen_jfa)} baris JFA, {len(dosen_kontak)} baris kontak, "
          f"{len(ruang_rows)} baris ruang, {len(mhs_rows)} baris mahasiswa\n")

    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).where(Periode.nama == "2526-1"))
        if not p:
            p = Periode(nama="2526-1", tanggal_mulai=date(2026, 1, 1),
                        tanggal_selesai=date(2026, 12, 31))
            s.add(p)
            s.commit()
        p = s.get(Periode, p.id)
        r = impor(dosen_jfa, dosen_kontak, ruang_rows, mhs_header, mhs_rows, p, aktor="xlsx")

    print(r.pesan())

    out = Path("laporan_impor.txt")
    out.write_text(r.pesan() + "\n\nSEMUA PERINGATAN:\n" + "\n".join(r.peringatan)
                   + "\n\nSEMUA BARIS DITOLAK:\n"
                   + "\n".join(f"{n}: {a}" for n, a in r.mahasiswa_ditolak),
                   encoding="utf-8")

    # The sheet for SDM: exactly the codes that are missing something, one row each,
    # with a blank column to fill in. A specific ask gets answered; "send us the
    # complete lecturer master" gets postponed.
    with SessionLocal() as s:
        kurang = s.scalars(select(Dosen).where(
            (Dosen.jfa.is_(None)) | (Dosen.email.is_(None))).order_by(Dosen.kode)).all()
        with open("kekurangan_dosen.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Kode", "Nama", "KK", "JFA sekarang", "Email sekarang",
                        "JFA yang benar (isi)", "Email yang benar (isi)", "Masih aktif?"])
            for d in kurang:
                w.writerow([d.kode, d.nama, d.kk or "", d.jfa or "KOSONG",
                            d.email or "KOSONG", "", "", ""])

    print(f"\nDitulis: {out} dan kekurangan_dosen.csv ({len(kurang)} dosen perlu dilengkapi)")
    print("Dua file itu gitignored. Aman dikirim manual ke Pak Rifki untuk diteruskan ke SDM.")


if __name__ == "__main__":
    main()
