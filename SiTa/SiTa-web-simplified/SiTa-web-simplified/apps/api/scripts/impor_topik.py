"""
Impor topik keahlian dosen dari Data Sipprop.xlsx ke tabel topik_dosen.

Prinsip 6 di CLAUDE.md: SiPProp satu-satunya sumber untuk data topik, tanpa
pengetikan ulang. Berkasnya satu tab per KK (CITI, DSIS, SEAL).

Dua hal yang membuat skrip ini tidak sesederhana kelihatannya:

1. URUTAN KOLOMNYA BERBEDA ANTAR TAB. CITI menaruh kontak sebelum topik, DSIS
   sebaliknya. Membaca berdasarkan posisi akan menukar topik dengan nomor HP
   tanpa error. Jadi kolom dicari lewat nama header.

2. DATANYA TIDAK LENGKAP, dan laporannya harus mengatakan itu keras-keras.
   110 dari 183 dosen resmi punya topik. Yang 73 bukan salah impor, memang
   tidak ada di berkasnya, dan siapa pun yang memakai tabel ini nanti harus
   tahu bahwa menyaring dengan kolom ini melenyapkan mereka.

Jalankan: python -m scripts.impor_topik [--berkas "Data Sipprop.xlsx"]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import REPO_ROOT           # noqa: E402
from app.db import SessionLocal, init_db   # noqa: E402
from app.models import Dosen, TopikDosen   # noqa: E402

BAWAAN = REPO_ROOT / "Data Sipprop.xlsx"


def _kolom(ws) -> dict[str, int]:
    """Peta nama header -> indeks, supaya urutan kolom tidak jadi soal."""
    baris = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    return {str(c or "").strip().lower(): i for i, c in enumerate(baris)}


def baca(berkas: Path) -> tuple[list[dict], list[str]]:
    """Baris topik dari seluruh tab, plus kode yang tabnya ada tapi topiknya kosong."""
    wb = openpyxl.load_workbook(berkas, read_only=True, data_only=True)
    baris, tanpa_topik = [], []
    for ws in wb.worksheets:
        kol = _kolom(ws)
        for wajib in ("kode_dosen", "topik"):
            if wajib not in kol:
                raise SystemExit(f"Tab '{ws.title}' tidak punya kolom '{wajib}'. "
                                 f"Header yang ada: {sorted(kol)}")
        for r in ws.iter_rows(min_row=2, values_only=True):
            kode = str(r[kol["kode_dosen"]] or "").strip().upper()
            if not kode:
                continue
            topik = str(r[kol["topik"]] or "").strip()
            if not topik:
                tanpa_topik.append(kode)
                continue
            desk = kol.get("deskripsi")
            baris.append({"dosen_kode": kode, "kk": ws.title.strip().upper(),
                          "topik": topik,
                          "deskripsi": (str(r[desk]).strip()
                                        if desk is not None and r[desk] else None)})
    return baris, tanpa_topik


def impor(berkas: Path = BAWAAN) -> dict:
    if not berkas.exists():
        raise SystemExit(f"Berkas tidak ada: {berkas}")
    baris, tanpa_topik = baca(berkas)
    init_db()
    with SessionLocal() as s:
        for b in baris:
            s.merge(TopikDosen(**b))        # merge, supaya impor ulang tidak menggandakan
        s.commit()
        dikenal = {k for (k,) in s.query(Dosen.kode).all()}
    kode = {b["dosen_kode"] for b in baris}
    return {"baris": len(baris), "kode": len(kode), "tanpa_topik": sorted(set(tanpa_topik)),
            "asing": sorted(kode - dikenal) if dikenal else [], "dikenal": len(dikenal)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--berkas", default=str(BAWAAN))
    a = p.parse_args()

    h = impor(Path(a.berkas))
    print(f"Masuk    : {h['baris']} baris, {h['kode']} kode dosen unik")
    if h["tanpa_topik"]:
        print(f"Kosong   : {len(h['tanpa_topik'])} baris ada di berkas tapi kolom "
              f"topiknya kosong -> {', '.join(h['tanpa_topik'])}")
    # Bukan hiasan: yang memakai tabel ini harus tahu cakupannya sebelum
    # memperlakukannya seolah lengkap.
    if h["dikenal"]:
        punya = h["kode"] - len(h["asing"])
        print(f"Cakupan  : {punya} dari {h['dikenal']} dosen di basis data punya topik, "
              f"{h['dikenal'] - punya} TIDAK")
        if h["asing"]:
            print(f"Asing    : {len(h['asing'])} kode punya topik tapi tidak ada di "
                  f"tabel dosen -> {', '.join(h['asing'][:10])}"
                  f"{' ...' if len(h['asing']) > 10 else ''}")
    print("\nCatatan: topik TIDAK boleh dipakai untuk menggugurkan calon penguji. "
          "Dosen tanpa topik akan lenyap tanpa suara. Pakai sebagai pengurut saja.")
