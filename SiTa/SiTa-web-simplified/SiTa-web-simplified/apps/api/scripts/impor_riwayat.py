"""
Load past plotting from a real .xlsx into `riwayat` (TANYA-23, item 2.3).

This is the "sekali pakai" half of Bu Lathifah's answer. The first semester has no
history the system made itself, so it comes from the spreadsheet; after that a finished
period is its own history and nobody runs this again.

Reads EVERY tab that has the columns it needs, in workbook order, and lets a later tab
correct an earlier one. That is not cleverness, it is the shape of the real file:
`2526-1_Proses Penjadwalan Sidang.xlsx` keeps three passes at the same schedule
(`Plotting Ruangan`, then `Plotting Ruangan NEW`, then the published `publish-s1if`), and
the published one is the one that happened. Deduplication is by NIM, in the database, so
importing all three does not triple a single pair.

Nothing here writes to the repo. Both the source file and the database are gitignored.

Run:  python -m scripts.impor_riwayat ["Nama Semester"] [berkas.xlsx]
"""
from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal, init_db  # noqa: E402
from app.riwayat import cadangan, impor, pasangan  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
BERKAS = ROOT / "2526-1_Proses Penjadwalan Sidang.xlsx"

# Header text to look for, most specific first. The three tabs write the same column
# three ways ("PENG 1", "Penguji 1", "Calon Penguji 1" is a DIFFERENT column and must not
# match), so "calon" disqualifies a header outright.
KOLOM = {
    "nim": ("nim",),
    "kk": ("kk", "kelompok keahlian"),
    "pemb1": ("pembimbing 1", "pemb 1", "p1"),
    "pemb2": ("pembimbing 2", "pemb 2", "p2"),
    "penguji1": ("penguji 1", "peng 1"),
    "penguji2": ("penguji 2", "peng 2"),
    "tanggal": ("tanggal sidang", "tgl"),
}


def _norm(h) -> str:
    return " ".join(str(h or "").lower().replace("\n", " ").split())


def petakan(header: list) -> dict[str, int]:
    """Which column index holds each field, for one tab. Empty when the tab is not one."""
    bersih = [_norm(h) for h in header]
    out: dict[str, int] = {}
    for medan, kandidat in KOLOM.items():
        for teks in kandidat:
            cocok = [i for i, h in enumerate(bersih)
                     if h == teks and "calon" not in h]
            if cocok:
                out[medan] = cocok[0]
                break
    return out if {"nim", "penguji1", "penguji2"} <= set(out) else {}


def baca(ws) -> list[dict]:
    it = ws.iter_rows(values_only=True)
    try:
        peta = petakan(list(next(it)))
    except StopIteration:
        return []
    if not peta:
        return []
    keluar = []
    for r in it:
        b = {k: (r[i] if i < len(r) else None) for k, i in peta.items()}
        if b.get("tanggal") is not None:
            t = b["tanggal"]
            b["tanggal"] = (t.date() if isinstance(t, datetime)
                            else t if isinstance(t, date) else None)
        keluar.append(b)
    return keluar


def main() -> None:
    sumber = sys.argv[1] if len(sys.argv) > 1 else "Ganjil 2425"
    berkas = Path(sys.argv[2]) if len(sys.argv) > 2 else BERKAS
    if not berkas.exists():
        raise SystemExit(f"File tidak ada: {berkas}")

    init_db()
    wb = openpyxl.load_workbook(berkas, data_only=True, read_only=True)
    total_masuk = total_lewat = 0
    with SessionLocal() as s:
        for ws in wb.worksheets:
            baris = baca(ws)
            if not baris:
                continue
            masuk, lewat = impor(s, sumber, baris)
            total_masuk += masuk
            total_lewat += lewat
            print(f"{ws.title:24} {len(baris):5} baris -> {masuk} baru, {lewat} dilewati")
        s.commit()

        pas = pasangan(s)
        ulang = sum(1 for n in pas.values() if n >= 2)
        print(f"\n{total_masuk} sidang riwayat tersimpan, {total_lewat} baris dilewati "
              "(penguji belum terisi).")
        print(f"{len(pas)} pasangan penguji unik, {ulang} "
              f"({ulang / max(len(pas), 1) * 100:.0f} persen) berulang minimal 2 kali.")
        print("Pasangan tersering: " +
              ", ".join(f"{a}+{b} {n}x" for (a, b), n in pas.most_common(5)))

        # Buktikan gunanya, bukan cuma jumlah barisnya: C2 butuh cadangan yang benar-benar
        # keluar untuk KK yang ada.
        from sqlalchemy import select

        from app.models import Riwayat
        kk = [k for (k,) in s.execute(select(Riwayat.kk).distinct()) if k][:5]
        semua = {r.penguji1 for r in s.scalars(select(Riwayat))} | \
                {r.penguji2 for r in s.scalars(select(Riwayat))}
        for k in kk:
            print(f"cadangan C2 untuk KK {k}: "
                  f"{', '.join(cadangan(s, k, set(), semua)) or '(kosong)'}")


if __name__ == "__main__":
    main()
