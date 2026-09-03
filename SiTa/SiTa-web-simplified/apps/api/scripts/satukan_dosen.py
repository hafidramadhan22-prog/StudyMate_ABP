"""
Consolidate the lecturer master out of the files it is scattered across (item 2.15).

Bu Lathifah, 4 August (36:37): do the consolidating yourselves first, then come back and
ask only for what is genuinely missing. The official headcount is 183 (35:10).

Five sources today, and no two of them agree on what a lecturer record contains:

  Dosen FIF 2025.xlsx                 nama, kode, email, HP
  2526-1 ... .xlsx / Dosen FIF25725   kode, nama, prodi, pendidikan, KK, JFA
  Data Plotting ... .xlsx / Data Dosen        + STATUS SAAT INI, STATUS KEPEGAWAIAN
  Data Plotting ... .xlsx / Dosen ALL KK      kode, nama, KK  (the widest list)
  Data Sipprop.xlsx                   kode, nama, kontak, TOPIK keahlian

Nothing here writes to the database. It reads, merges, and reports, so the merge can be
argued with before it becomes fact. Two outputs: a summary on screen, and
`kekurangan_dosen.csv`, which is the file that goes to Bu Lathifah with only the holes in
it.

Conflicts are reported, never resolved. When two files disagree about someone's KK, the
useful output is the disagreement itself: guessing a winner would bury exactly the thing
she needs to settle.

Run:  python -m scripts.satukan_dosen
"""
from __future__ import annotations

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[3]
KODE_RE = re.compile(r"^[A-Z]{3}$")

# (file, tab, {field: header}) — headers matched case-insensitively after collapsing
# whitespace, because the same column is spelled three ways across these files.
SUMBER = [
    ("Dosen FIF 2025.xlsx", "Sheet1", {
        "nama": "nama pegawai full gelar", "kode": "kode", "email": "e-mail tel-u",
        "hp": "hp utama (+62)"}),
    ("2526-1_Proses Penjadwalan Sidang.xlsx", "Dosen FIF25725", {
        "kode": "kode", "nama": "nama pegawai full gelar", "prodi": "program studi",
        "kk": "kelompok keahlian baru", "jfa": "jfa"}),
    ("Data Plotting Calon Dosen Penguji Mahasiswa TA Ganjil 2425.xlsx", "Data Dosen", {
        "kode": "kode", "nama": "nama pegawai full gelar",
        "prodi": "program studi homebased", "kk": "kelompok keahlian baru", "jfa": "jfa",
        "status": "status saat ini", "kepegawaian": "status kepegawaian"}),
    ("Data Plotting Calon Dosen Penguji Mahasiswa TA Ganjil 2425.xlsx", "Dosen ALL KK", {
        "kode": "kode dosen", "nama": "nama lengkap", "kk": "kk"}),
    ("Data Sipprop.xlsx", ("CITI", "DSIS", "SEAL"), {
        "kode": "kode_dosen", "nama": "nama_dosen", "topik": "topik"}),
]

MEDAN = ["nama", "kode", "email", "hp", "kk", "prodi", "jfa", "status", "kepegawaian",
         "topik"]


def _norm(x) -> str:
    return " ".join(str(x or "").lower().split())


def baca(berkas: Path, tab, peta: dict) -> list[dict]:
    if not berkas.exists():
        return []
    wb = openpyxl.load_workbook(berkas, data_only=True, read_only=True)
    tabs = [tab] if isinstance(tab, str) else list(tab)
    keluar = []
    for nama_tab in tabs:
        if nama_tab not in wb.sheetnames:
            continue
        it = wb[nama_tab].iter_rows(values_only=True)
        try:
            hdr = [_norm(h) for h in next(it)]
        except StopIteration:
            continue
        idx = {f: hdr.index(h) for f, h in peta.items() if h in hdr}
        if "kode" not in idx:
            continue
        for r in it:
            kode = str(r[idx["kode"]] or "").strip().upper()
            if not KODE_RE.match(kode):
                continue
            baris = {"kode": kode, "_tab": nama_tab}
            for f, i in idx.items():
                if f == "kode" or i >= len(r):
                    continue
                nilai = str(r[i] or "").strip()
                if nilai and nilai.lower() not in ("-", "n/a", "#n/a", "none"):
                    baris[f] = nilai
            keluar.append(baris)
    wb.close()
    return keluar


def main() -> None:
    gabung: dict[str, dict] = defaultdict(dict)
    asal: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    per_sumber = []

    for nama_berkas, tab, peta in SUMBER:
        baris = baca(ROOT / nama_berkas, tab, peta)
        label = f"{nama_berkas.split('.')[0][:38]} / {tab if isinstance(tab, str) else 'CITI+DSIS+SEAL'}"
        per_sumber.append((label, len(baris), len({b['kode'] for b in baris})))
        for b in baris:
            kode = b["kode"]
            for f, v in b.items():
                if f in ("kode", "_tab"):
                    continue
                # First writer wins; the rest are recorded as alternatives rather than
                # overwriting. Which file to trust is Bu Lathifah's call, not ours.
                gabung[kode].setdefault(f, v)
                asal[kode][f].add(v)

    print(f"Sumber yang terbaca ({len(per_sumber)}):")
    for label, n, unik in per_sumber:
        print(f"  {label:58} {n:4} baris, {unik:4} kode unik")

    print(f"\nHASIL SATUAN: {len(gabung)} kode dosen unik "
          f"(jumlah resmi menurut Bu Lathifah: 183)")
    print("\nKelengkapan per medan:")
    for f in MEDAN[2:]:
        ada = sum(1 for e in gabung.values() if e.get(f))
        print(f"  {f:12} terisi {ada:4} dari {len(gabung)}  "
              f"({'-' * (ada * 30 // max(len(gabung), 1))}")

    # Disagreements. Only fields where being wrong changes a schedule are worth listing:
    # KK decides who may examine whom, JFA decides who may be Examiner 1.
    #
    # Names are compared with titles and punctuation removed. Compared raw, 170 of 235
    # lecturers "disagree" purely because one file shouts the name and another spells the
    # degree "S.ST." instead of "S.St.", and a report that long is one nobody reads.
    def _inti(nama: str) -> str:
        tanpa = re.sub(r"\b(?:prof|dr|drs|ir|s\.?[a-z]{1,4}|m\.?[a-z]{1,4}|ph\.?d|"
                       r"eng|se|mm)\b\.?", " ", nama.lower())
        return " ".join(re.split(r"[^a-z]+", tanpa)).strip()

    for f in ("kk", "jfa", "nama"):
        if f == "nama":
            daftar = [(k, sorted(v[f])) for k, v in asal.items()
                      if len({_inti(x) for x in v.get(f, ())}) > 1]
        else:
            daftar = [(k, sorted(v[f])) for k, v in asal.items()
                      if len(v.get(f, ())) > 1]
        if not daftar:
            print(f"\nTidak ada {f.upper()} yang berbeda antar berkas.")
            continue
        print(f"\n{len(daftar)} kode dengan {f.upper()} berbeda antar berkas"
              + (" (INI YANG MENENTUKAN SIAPA BOLEH JADI PENGUJI 1)"
                 if f == "jfa" else
                 " (INI YANG MENENTUKAN SIAPA BOLEH MENGUJI SIAPA)" if f == "kk" else "")
              + ":")
        for kode, nilai in daftar[:10]:
            print(f"  {kode}: {' | '.join(nilai)}")
        if len(daftar) > 10:
            print(f"  ...dan {len(daftar) - 10} lagi")

    # Codes that exist in the working files but not in the official contact list. Either
    # the official list is short, or these are people who have left and whose codes are
    # still being typed into plotting sheets. Both matter and only she can say which.
    resmi = {b["kode"] for b in baca(ROOT / SUMBER[0][0], SUMBER[0][1], SUMBER[0][2])}
    asing = sorted(set(gabung) - resmi)
    if asing:
        print(f"\n{len(asing)} kode muncul di berkas kerja tapi TIDAK ada di "
              f"'Dosen FIF 2025.xlsx' ({len(resmi)} orang, daftar resmi):")
        print("  " + ", ".join(asing[:30]) + ("  ..." if len(asing) > 30 else ""))
        print("  Entah daftar resminya yang kurang, entah mereka sudah tidak di FIF "
              "tapi kodenya masih dipakai di sheet plotting. Hanya beliau yang tahu.")

    # The file for Bu Lathifah: only the holes, one row per lecturer, blanks to fill.
    wajib = ("jfa", "kk", "email")
    kurang = sorted(k for k, e in gabung.items() if any(not e.get(f) for f in wajib))
    out = Path("kekurangan_dosen.csv")
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Kode", "Nama", "KK", "JFA", "Email", "HP",
                    "KK yang benar (isi)", "JFA yang benar (isi)",
                    "Email yang benar (isi)", "Masih aktif? (isi)"])
        for kode in kurang:
            e = gabung[kode]
            w.writerow([kode, e.get("nama", ""), e.get("kk", "") or "KOSONG",
                        e.get("jfa", "") or "KOSONG", e.get("email", "") or "KOSONG",
                        e.get("hp", ""), "", "", "", ""])

    print(f"\n{len(kurang)} dosen masih bolong di salah satu dari {wajib}.")
    print(f"Ditulis: {out} (gitignored, aman dikirim ke Bu Lathifah)")

    punya_topik = sum(1 for e in gabung.values() if e.get("topik"))
    print(f"\nCATATAN TANYA-39: topik keahlian ADA untuk {punya_topik} dosen, dari "
          "Data Sipprop.xlsx. Dokumen kita menyebut data ini belum kita punya sama "
          "sekali, dan itu tidak benar. Yang belum ada tempat menyimpannya: tabel "
          "topik_proposal yang dituju app/sipprop_import.py sudah tidak ada di skema "
          "sejak pivot v4.0.")


if __name__ == "__main__":
    main()
