"""Audit berkas plotting dan jadwal terbit FIF, satu baris untuk tiap masalah.

Kenapa ini ada, dan kenapa TERPISAH dari importir. Importir memeriksa apa yang perlu
diperiksa **untuk bisa menjadwalkan**, lalu menolak baris yang tidak layak. Berkas ini
memeriksa hal yang berbeda: apakah sheet-nya sendiri konsisten, dan apakah jadwal yang
SUDAH TERBIT memenuhi aturan yang sama yang kita tegakkan ke solver.

Yang kedua itu yang mengejutkan waktu pertama dijalankan 16 Agustus, dan sebabnya layak
ditulis. Kami menegakkan C2 (penguji diambil dari daftar calon) dan C3 (Penguji 1 minimal
Asisten Ahli) sebagai aturan KERAS di solver. Jadwal yang benar-benar terbit tidak selalu
begitu. Sebelum memperketat atau melonggarkan apa pun, angkanya harus ada, dan angkanya
harus bisa ditunjuk barisnya satu per satu, karena "31% tidak sesuai" akan dibantah dan
memang pantas dibantah kalau tidak bisa ditunjukkan yang mana.

Alat ini TIDAK menghakimi. Jadwal yang tidak cocok dengan aturan kita belum tentu salah;
mungkin aturannya yang kami tuliskan terlalu ketat. Itu keputusan Bu Lathifah, dan berkas
ini menyiapkan bahannya.

Keluarannya memuat NIM, nama, dan kode dosen, jadi ia ditulis ke `laporan_sheet.txt` yang
gitignored, BUKAN ke `docs/bukti/`.

Jalankan:  python -m scripts.periksa_sheet
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import sheet_format as F  # noqa: E402
from app.dosen_bot import BULAN_ID  # noqa: E402

NIM_RE = re.compile(r"^\d{9,12}$")
# Sama dengan importir. Sel yang kosong di sheet ini ditulis "0" atau "-", bukan
# dikosongkan, dan tanpa saringan ini keduanya terbaca sebagai satu dosen yang hadir di
# setiap sidang: percobaan pertama melaporkan 30 bentrok yang seluruhnya dosen bernama
# "0" bertabrakan dengan dirinya sendiri.
KODE_RE = re.compile(r"^[A-Z]{3}$")
TANGGAL_RE = re.compile(r"^\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\s*$")


def _tanggal(nilai) -> str:
    """"5 Januari 2026" jadi "2026-01-05", dan apa pun yang lain jadi kosong.

    Kolomnya berisi TEKS, bukan tanggal Excel, dan cuma sebagian baris punya. Itu yang
    membuat pemeriksaan bentrok harus memakainya alih-alih kolom hari: kolom hari cuma
    tanggal dalam bulan, dan tab ini memuat lebih dari satu bulan. Dipakai apa adanya,
    sidang 5 Januari dan 5 bulan lain terbaca bentrok, dan laporan ini sempat menuduh
    46 bentrok yang sebagian besar cuma dua bulan berbeda.
    """
    m = TANGGAL_RE.match(str(nilai or ""))
    if not m:
        return ""
    try:
        bulan = [b.lower() for b in BULAN_ID].index(m.group(2).lower())
    except ValueError:
        return ""
    return f"{int(m.group(3))}-{bulan:02d}-{int(m.group(1)):02d}"

ROOT = Path(__file__).resolve().parents[3]
WB = ROOT / "2526-1_Proses Penjadwalan Sidang.xlsx"
TAB_MHS, TAB_DOSEN, TAB_TERBIT = "PENGUJI 2526-1", "Dosen FIF25725", "publish-s1if"
KELUARAN = Path("laporan_sheet.txt")

# Sama persis dengan `penjadwal.solver.JFA_URUT`. Disalin, dan itu disengaja: berkas ini
# alat audit yang dijalankan sendiri di laptop, bukan bagian jalur produksi, dan ia harus
# tetap jalan tanpa OR-Tools terpasang. Kalau tabelnya berubah, yang berubah ada dua
# tempat, dan uji mandiri di bawah yang mengingatkan.
JFA_URUT = {"njad": 0, "asisten ahli": 1, "lektor": 2, "lektor kepala": 3, "guru besar": 4}
MIN_P1 = JFA_URUT["asisten ahli"]
EXCEL_ERROR = ("#N/A", "#REF!", "#VALUE!", "#NAME?", "#DIV/0!", "#NULL!", "#NUM!")


def _teks(x) -> str:
    return str(x).strip() if x not in (None, "") else ""


def _kode(x) -> str:
    return _teks(x).upper()


def baca():
    wb = openpyxl.load_workbook(WB, read_only=True, data_only=True)

    ws = wb[TAB_DOSEN]
    it = ws.iter_rows(values_only=True)
    h = [_teks(x) for x in next(it)]
    i_kode = h.index("KODE") if "KODE" in h else 0
    i_jfa = next(i for i, x in enumerate(h) if "JFA" in x.upper())
    i_nama = next((i for i, x in enumerate(h) if "NAMA" in x.upper()), None)
    jfa, nama_dosen = {}, {}
    for r in it:
        k = _kode(r[i_kode]) if len(r) > i_kode else ""
        if not k:
            continue
        jfa[k] = _teks(r[i_jfa]) if len(r) > i_jfa else ""
        if i_nama is not None and len(r) > i_nama:
            nama_dosen[k] = _teks(r[i_nama])

    ws = wb[TAB_MHS]
    it = ws.iter_rows(values_only=True)
    h = [_teks(x) for x in next(it)]
    kol = {n: h.index(n) for n in ("NIM", "Nama", "KK", "Pemb 1", "Pemb 2") if n in h}
    i_calon = [i for i, x in enumerate(h)
               if x.lower().startswith(("calon penguji", "calon dosen penguji"))]
    mhs = []
    for n, r in enumerate(it, start=2):
        if len(r) < 2 or r[1] in (None, ""):
            continue
        sel = [r[i] if i < len(r) else None for i in i_calon]
        mhs.append({
            "baris": n,
            "nim": _teks(r[kol["NIM"]]),
            "nama": _teks(r[kol["Nama"]]) if "Nama" in kol else "",
            "kk": _teks(r[kol["KK"]]) if "KK" in kol else "",
            "p1": _kode(r[kol["Pemb 1"]]) if "Pemb 1" in kol else "",
            "p2": _kode(r[kol["Pemb 2"]]) if "Pemb 2" in kol else "",
            "calon": [_kode(x) for x in sel
                      if _teks(x) and _teks(x).upper() not in EXCEL_ERROR],
            "rumus_error": any(_teks(x).upper() in EXCEL_ERROR for x in sel),
        })

    ws = wb[TAB_TERBIT]
    it = ws.iter_rows(values_only=True)
    h = [_teks(x) for x in next(it)]
    k = {n: h.index(n) for n in
         ("NIM", "Pembimbing 1", "Pembimbing 2", "Penguji 1", "Penguji 2",
          "Tanggal Sidang", "Waktu Sidang", "Ruang Sidang") if n in h}
    terbit = []
    for n, r in enumerate(it, start=2):
        if len(r) <= max(k.values()):
            continue
        nim = _teks(r[k["NIM"]])
        # Tab ini punya ratusan baris pengisi yang SETIAP selnya berisi angka 0, sisa
        # rumus yang menarik dari tabel lain. Dibaca apa adanya, tiap baris itu terbaca
        # sebagai sidang dengan penguji "0" yang merangkap pembimbing "0", dan laporan
        # audit ini sempat melaporkan 247 pelanggaran C3 yang seluruhnya baris kosong.
        # NIM sungguhan sepuluh angka, jadi itu yang jadi saringannya.
        if not NIM_RE.match(nim):
            continue
        terbit.append({
            "baris": n, "nim": nim,
            "pemb1": _kode(r[k["Pembimbing 1"]]), "pemb2": _kode(r[k["Pembimbing 2"]]),
            "uji1": _kode(r[k["Penguji 1"]]), "uji2": _kode(r[k["Penguji 2"]]),
            # Hari dan sesi dibaca dari POSISI, lewat tetapan yang sudah dipakai penulis
            # jadwal. Kolom "Tanggal Sidang" tidak dipakai: isinya rumus, dan `data_only`
            # mengembalikan None untuk seluruh baris yang sebenarnya sudah terjadwal.
            # Percobaan pertama memakainya dan menyimpulkan "cuma 98 dari 432 punya
            # tanggal", padahal barisnya bertanggal, cuma tidak di kolom itu.
            "hari": _teks(r[F.PUBLISH_COL_HARI - 1]) if len(r) >= F.PUBLISH_COL_HARI else "",
            "sesi": _teks(r[F.PUBLISH_COL_SESI - 1]) if len(r) >= F.PUBLISH_COL_SESI else "",
            "tanggal": _tanggal(r[k["Tanggal Sidang"]]),
            "waktu": _teks(r[k["Waktu Sidang"]]), "ruang": _teks(r[k["Ruang Sidang"]]),
        })
    wb.close()
    return jfa, nama_dosen, mhs, terbit


def _rank(jfa: dict, kode: str) -> int:
    """-1 berarti TIDAK TAHU, dan itu bukan sama dengan NJAD.

    Dibedakan karena yang memperbaikinya orang yang berbeda: JFA kosong dilengkapi SDM,
    NJAD diperbaiki dengan mengganti orangnya.
    """
    return JFA_URUT.get(jfa.get(kode, "").lower(), -1)


def audit(jfa, nama_dosen, mhs, terbit) -> dict[str, list[str]]:
    dikenal = set(jfa)
    per_nim = {m["nim"]: m for m in mhs}
    t: dict[str, list[str]] = defaultdict(list)

    # ---------- sheet plotting
    lihat: dict[str, int] = {}
    for m in mhs:
        n, nim = m["baris"], m["nim"]
        label = f"baris {n:>4} NIM {nim} {m['nama'][:28]:28} KK {m['kk'][:20]:20}"

        if nim in lihat:
            t["NIM ganda"].append(f"{label} sudah ada di baris {lihat[nim]}")
        else:
            lihat[nim] = n

        if m["rumus_error"]:
            t["sel calon penguji berisi error rumus (#N/A)"].append(label)

        for peran, kode in (("Pemb 1", m["p1"]), ("Pemb 2", m["p2"])):
            if kode and kode not in dikenal:
                t["kode pembimbing tidak ada di master dosen"].append(
                    f"{label} {peran} = '{kode}'")
        if m["p1"] and m["p1"] == m["p2"]:
            t["pembimbing 1 dan 2 orang yang sama"].append(f"{label} {m['p1']}")
        if not m["p1"]:
            t["pembimbing 1 kosong"].append(label)

        for kode in m["calon"]:
            if kode not in dikenal:
                t["kode calon penguji tidak ada di master dosen"].append(
                    f"{label} calon '{kode}'")

        sah = [c for c in m["calon"] if c in dikenal and c not in {m["p1"], m["p2"]}]
        if len(sah) < 2:
            t["calon penguji sah kurang dari 2"].append(
                f"{label} calon sah: {', '.join(sah) or 'tidak ada'}")
        elif not any(_rank(jfa, c) >= MIN_P1 for c in sah):
            rinci = ", ".join(f"{c}={jfa.get(c) or 'JFA KOSONG'}" for c in sah)
            t["tidak ada calon yang boleh jadi Penguji 1 (C3)"].append(
                f"{label} {rinci}")

        for c in m["calon"]:
            if c in {m["p1"], m["p2"]}:
                t["calon penguji adalah pembimbingnya sendiri (C11)"].append(
                    f"{label} {c}")

        for c in m["calon"]:
            if c in dikenal and not jfa.get(c):
                t["calon penguji yang JFA-nya belum tercatat"].append(
                    f"{label} {c} {nama_dosen.get(c, '')[:24]}")

    # ---------- jadwal yang sudah terbit
    pakai_orang: dict[tuple, list[str]] = defaultdict(list)
    pakai_ruang: dict[tuple, list[str]] = defaultdict(list)
    for j in terbit:
        nim = j["nim"]
        label = (f"baris {j['baris']:>4} NIM {nim} {j['tanggal'] or 'tgl ' + (j['hari'] or '-')} "
                 f"sesi {j['sesi'] or '-'} {j['waktu'][:13]:13} {j['ruang'][:12]:12}")
        orang = [x for x in (j["pemb1"], j["pemb2"], j["uji1"], j["uji2"])
                 if KODE_RE.match(x)]

        if KODE_RE.match(j["uji1"]) and j["uji1"] == j["uji2"]:
            t["penguji 1 dan 2 orang yang sama"].append(f"{label} {j['uji1']}")
        for u in (j["uji1"], j["uji2"]):
            if KODE_RE.match(u) and u in {j["pemb1"], j["pemb2"]}:
                t["penguji merangkap pembimbing mahasiswa itu (C11)"].append(
                    f"{label} {u}")

        # Kode yang tidak ada di tab JFA dipisahkan lebih dulu, dan itu bukan kerapian.
        # Digabung, dosen yang JFA-nya cuma tidak ada di tab ini terbaca sebagai
        # pelanggaran C3, dan angkanya membengkak jadi tuduhan yang salah alamat.
        for peran, u in (("Penguji 1", j["uji1"]), ("Penguji 2", j["uji2"])):
            if KODE_RE.match(u) and u not in jfa:
                t[f"kode penguji di jadwal terbit tidak ada di tab {TAB_DOSEN}"].append(
                    f"{label} {peran} = '{u}'")

        r1, r2 = _rank(jfa, j["uji1"]), _rank(jfa, j["uji2"])
        if j["uji1"] in jfa and r1 < MIN_P1:
            kunci = ("jadwal terbit: Penguji 1 di bawah Asisten Ahli, TAPI Penguji 2 memenuhi (kemungkinan urutan kolom)"
                     if r2 >= MIN_P1 else
                     "jadwal terbit: TIDAK ADA penguji yang memenuhi syarat Penguji 1 (C3)")
            t[kunci].append(
                f"{label} P1 {j['uji1']}={jfa.get(j['uji1']) or 'JFA KOSONG'} "
                f"P2 {j['uji2']}={jfa.get(j['uji2'], 'TIDAK DI TAB JFA') or 'JFA KOSONG'}")

        m = per_nim.get(nim)
        if m and m["calon"]:
            cocok = {j["uji1"], j["uji2"]} & set(m["calon"])
            if not cocok:
                t["jadwal terbit: kedua penguji TIDAK ada di daftar calon (C2)"].append(
                    f"{label} terbit {j['uji1']}+{j['uji2']} vs calon {', '.join(m['calon'])}")
        elif m is None:
            t["jadwal terbit: NIM tidak ada di sheet plotting"].append(label)

        # Bentrok hanya dihitung bila hari DAN sesi terisi. Tanpa itu semua baris yang
        # belum dijadwalkan akan terbaca bentrok satu sama lain, dan laporannya jadi
        # sampah yang menutupi bentrok sungguhan.
        if j["tanggal"] and j["sesi"]:
            for o in orang:
                pakai_orang[(o, j["tanggal"], j["sesi"])].append(f"{label} ({o})")
            if j["ruang"]:
                pakai_ruang[(j["ruang"], j["tanggal"], j["sesi"])].append(label)
        elif j["sesi"]:
            t["jadwal terbit: bentroknya TIDAK bisa diperiksa, kolom Tanggal Sidang kosong"].append(label)

    for (o, tg, wk), baris in pakai_orang.items():
        if len(baris) > 1:
            t["jadwal terbit: satu dosen di dua sidang pada jam yang sama (C10)"].append(
                f"{o} tgl {tg} sesi {wk}: " + " | ".join(x.split(" (")[0] for x in baris))
    for (rg, tg, wk), baris in pakai_ruang.items():
        if len(baris) > 1:
            t["jadwal terbit: satu ruang dipakai dua sidang pada jam yang sama (C9)"].append(
                f"{rg} tgl {tg} sesi {wk}: " + " | ".join(baris))

    return t


def main() -> None:
    if not WB.exists():
        raise SystemExit(f"Berkas tidak ada: {WB}")
    jfa, nama_dosen, mhs, terbit = baca()
    t = audit(jfa, nama_dosen, mhs, terbit)

    n_terbit_berjadwal = sum(1 for j in terbit if j["hari"] and j["sesi"])
    n_bertanggal = sum(1 for j in terbit if j["tanggal"])
    kepala = [
        f"Audit {WB.name}",
        f"  {TAB_MHS}: {len(mhs)} baris mahasiswa",
        f"  {TAB_TERBIT}: {len(terbit)} baris ber-NIM sungguhan, "
        f"{n_terbit_berjadwal} sudah punya hari dan sesi, "
        f"{n_bertanggal} punya tanggal penuh (hanya ini yang bisa dicek bentroknya)",
        f"  {TAB_DOSEN}: {len(jfa)} dosen, "
        f"{sum(1 for v in jfa.values() if not v)} tanpa JFA tercatat",
        "",
        "Temuan ini BUKAN vonis. Jadwal terbit yang tidak cocok dengan C2 atau C3 bisa",
        "berarti aturannya yang kami tuliskan terlalu ketat, dan itu keputusan fakultas.",
        "",
    ]

    print("\n".join(kepala))
    baris_keluar = list(kepala)
    for judul in sorted(t, key=lambda k: -len(t[k])):
        isi = t[judul]
        print(f"{len(isi):>5}  {judul}")
        baris_keluar += [f"{'=' * 78}", f"{judul}  ({len(isi)})", "=" * 78]
        baris_keluar += [f"  {x}" for x in isi]
        baris_keluar.append("")

    if not t:
        print("Tidak ada temuan.")
    KELUARAN.write_text("\n".join(baris_keluar) + "\n", encoding="utf-8")
    print(f"\nSemua barisnya di {KELUARAN.resolve()}")
    print("Berkas itu memuat NIM dan nama, dan gitignored. Jangan dimasukkan ke repo.")


def _uji() -> None:
    """Uji mandiri dengan sheet karangan, supaya tiap pemeriksaan pernah gagal sekali."""
    jfa = {"AAA": "Lektor", "BBB": "Asisten Ahli", "CCC": "NJAD", "DDD": "NJAD", "EEE": ""}
    mhs = [
        {"baris": 2, "nim": "1", "nama": "Bersih", "kk": "CITI", "p1": "AAA", "p2": "BBB",
         "calon": ["CCC", "DDD", "EEE"], "rumus_error": False},        # C3: tak ada yang layak
        {"baris": 3, "nim": "2", "nama": "Kembar", "kk": "CITI", "p1": "AAA", "p2": "AAA",
         "calon": ["BBB", "CCC"], "rumus_error": False},
        {"baris": 4, "nim": "2", "nama": "NimGanda", "kk": "CITI", "p1": "AAA", "p2": "",
         "calon": ["BBB", "ZZZ"], "rumus_error": True},
    ]
    terbit = [
        {"baris": 2, "nim": "1", "pemb1": "AAA", "pemb2": "BBB", "uji1": "CCC",
         "uji2": "DDD", "hari": "24", "tanggal": "2026-01-24", "sesi": "1",
         "waktu": "08.00", "ruang": "R1"},
        {"baris": 3, "nim": "2", "pemb1": "AAA", "pemb2": "", "uji1": "CCC",
         "uji2": "BBB", "hari": "24", "tanggal": "2026-01-24", "sesi": "1",
         "waktu": "08.00", "ruang": "R1"},
    ]
    t = audit(jfa, {}, mhs, terbit)
    ada = lambda frasa: any(frasa in k for k in t)  # noqa: E731
    assert ada("NIM ganda"), t.keys()
    assert ada("error rumus"), t.keys()
    assert ada("pembimbing 1 dan 2 orang yang sama"), t.keys()
    assert ada("kode calon penguji tidak ada di master"), t.keys()
    assert ada("tidak ada calon yang boleh jadi Penguji 1"), t.keys()
    assert ada("JFA-nya belum tercatat"), t.keys()
    # CCC dan DDD dua-duanya NJAD, jadi ini sungguhan, bukan soal urutan kolom
    assert ada("TIDAK ADA penguji yang memenuhi syarat"), t.keys()
    # Baris kedua: P1 CCC NJAD tapi P2 BBB Asisten Ahli, jadi cukup ditukar
    assert ada("kemungkinan urutan kolom"), t.keys()
    # CCC ada di dua sidang pada jam yang sama, dan R1 dipakai dua kali
    assert ada("satu dosen di dua sidang"), t.keys()
    assert ada("satu ruang dipakai dua sidang"), t.keys()
    # Angka JFA harus sama dengan solver, atau audit ini memvonis dengan tabel lain
    from penjadwal.solver import JFA_URUT as ASLI
    assert JFA_URUT == ASLI, (JFA_URUT, ASLI)
    print("OK, sepuluh pemeriksaan menangkap cacat yang disuntikkan, "
          "dan tabel JFA masih sama dengan solver")


if __name__ == "__main__":
    if "--uji" in sys.argv:
        sys.path.insert(0, str(ROOT / "apps" / "solver"))
        _uji()
    else:
        main()
