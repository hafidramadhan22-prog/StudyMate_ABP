"""
Tahap 3b langkah 0: apakah riwayat saja sudah cukup menebak penguji?

Ini dijalankan SEBELUM membangun pencocokan topik, karena hasilnya bisa
membatalkan seluruh pekerjaan itu. Pertanyaannya: seberapa sering peringkat
frekuensi dalam KK — yang `riwayat.cadangan` sudah pakai hari ini, tanpa satu
baris pemrosesan teks — sudah menempatkan penguji yang sebenarnya di atas?

BENTUK UJINYA LEAVE-ONE-OUT, DAN ITU TERPAKSA. Berkas 2425 cuma berisi kolom
CALON penguji, bukan siapa yang akhirnya menguji, jadi kita hanya punya satu
semester penugasan nyata (`publish-s1if`) — dan itu juga sumber tabel riwayat
kita sendiri. Menguji riwayat terhadap dirinya sendiri akan memberi angka
bagus yang tidak berarti apa-apa. Maka untuk tiap mahasiswa, peringkatnya
dihitung ulang dari SELURUH mahasiswa lain di KK yang sama, tanpa barisnya
sendiri.

Yang tidak bisa dijawab uji ini: apakah pola satu semester bertahan ke
semester berikutnya. Itu baru terjawab setelah SiTa menjalankan periode
keduanya sendiri.

Jalankan: python -m scripts.ukur_cadangan
"""
from __future__ import annotations

import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import REPO_ROOT          # noqa: E402
from app.riwayat import sah               # noqa: E402

BERKAS = REPO_ROOT / "2526-1_Proses Penjadwalan Sidang.xlsx"
TAB_UJI, TAB_KK = "publish-s1if", "PENGUJI 2526-1"
BATAS = (2, 4, 6, 10)                     # cadangan() memakai 4 sebagai bawaan


def _hdr(ws) -> dict[str, int]:
    baris = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    return {str(c or "").strip().lower(): i for i, c in enumerate(baris)}


def muat(berkas: Path = BERKAS) -> list[dict]:
    """Sidang dengan penguji sungguhan, plus KK-nya dari tab masukan admin."""
    wb = openpyxl.load_workbook(berkas, read_only=True, data_only=True)

    ws = wb[TAB_KK]
    h = _hdr(ws)
    kk_of = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        nim = str(r[h["nim"]] or "").strip()
        if nim:
            kk_of[nim] = str(r[h["kk"]] or "").strip().upper() or None

    ws = wb[TAB_UJI]
    h = _hdr(ws)
    keluar = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        nim = str(r[h["nim"]] or "").strip()
        p1, p2 = sah(r[h["penguji 1"]]), sah(r[h["penguji 2"]])
        if not (nim and p1 and p2):
            continue
        keluar.append({
            "nim": nim, "kk": kk_of.get(nim),
            "pemb": {x for x in (sah(r[h["pembimbing 1"]]), sah(r[h["pembimbing 2"]])) if x},
            "penguji": {p1, p2},
        })
    return keluar


def peringkat(sidang: list[dict], kk: str, kecuali_nim: str, kecuali: set[str]) -> list[str]:
    """Dosen di KK ini, terurut seberapa sering menguji — TANPA baris kecuali_nim.

    Peringkatnya sengaja dihitung persis seperti riwayat.cadangan: hitung tiap
    kemunculan sebagai penguji di dalam KK, urutkan menurun, buang pembimbingnya
    sendiri (C11). Kesamaannya diperiksa di bagian __main__ di bawah, supaya yang
    diukur di sini tidak diam-diam menyimpang dari yang dipakai produksi.
    """
    hit: Counter = Counter()
    for s in sidang:
        if s["kk"] != kk or s["nim"] == kecuali_nim:
            continue
        for d in s["penguji"]:
            hit[d] += 1
    return [d for d, _ in hit.most_common() if d not in kecuali]


def ukur(sidang: list[dict]) -> dict:
    per_kk = defaultdict(list)
    for s in sidang:
        if s["kk"]:
            per_kk[s["kk"]].append(s)

    hasil = {b: {"satu": 0, "dua": 0} for b in BATAS}
    acak = {b: 0.0 for b in BATAS}
    dipakai = 0
    rnd = random.Random(7)

    for s in sidang:
        if not s["kk"]:
            continue
        urut = peringkat(sidang, s["kk"], s["nim"], s["pemb"])
        if not urut:
            continue
        dipakai += 1
        for b in BATAS:
            atas = set(urut[:b])
            kena = len(s["penguji"] & atas)
            hasil[b]["satu"] += kena >= 1
            hasil[b]["dua"] += kena == 2
            # Pembanding: ambil b nama acak dari KK yang sama. Tanpa ini angka
            # apa pun terdengar bagus, padahal KK kecil membuat tebakan asal
            # sering benar dengan sendirinya.
            contoh = set(rnd.sample(urut, k=min(b, len(urut))))
            acak[b] += len(s["penguji"] & contoh) >= 1

    return {"n": dipakai, "hasil": hasil, "acak": acak,
            "kk": {k: len(v) for k, v in sorted(per_kk.items())}}


def kontrol(berkas: Path = BERKAS) -> dict:
    """Seberapa sering penguji sungguhan datang dari kolom calon yang ADMIN isi.

    Ini pembanding yang menentukan cara membaca angka di atas. Kalau daftar calon
    buatan manusia — yang tahu topik, beban, dan kesediaan tiap orang — pun tidak
    menentukan siapa akhirnya menguji, maka "menebak penguji yang tepat" memang
    bukan sasaran yang bisa dikejar metode apa pun, dan angka rendah di atas bukan
    kegagalan riwayat.
    """
    wb = openpyxl.load_workbook(berkas, read_only=True, data_only=True)
    ws = wb[TAB_KK]
    h = _hdr(ws)
    kol = [i for k, i in h.items() if k.startswith("calon")]
    calon = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        nim = str(r[h["nim"]] or "").strip()
        if nim:
            calon[nim] = {sah(r[i]) for i in kol if i < len(r) and sah(r[i])}

    ws = wb[TAB_UJI]
    h = _hdr(ws)
    n = satu = dua = terisi = 0
    for r in ws.iter_rows(min_row=2, values_only=True):
        nim = str(r[h["nim"]] or "").strip()
        p1, p2 = sah(r[h["penguji 1"]]), sah(r[h["penguji 2"]])
        if not (nim and p1 and p2 and nim in calon):
            continue
        n += 1
        c = calon[nim]
        terisi += bool(c)
        kena = len({p1, p2} & c)
        satu += kena >= 1
        dua += kena == 2
    return {"n": n, "terisi": terisi, "satu": satu, "dua": dua}


STOP = set("""dan atau untuk pada dengan yang di ke dari dalam berbasis menggunakan
penerapan analisis sistem studi kasus terhadap secara serta the of and for using based
a an on in to with topik data model metode implementasi rancang bangun aplikasi""".split())


def _kata(s) -> set[str]:
    import re
    return {w for w in re.findall(r"[a-z]+", str(s or "").lower())
            if len(w) > 3 and w not in STOP}


def ukur_topik_vs_diuji(berkas: Path = BERKAS) -> dict:
    """Apakah dosen menguji judul yang sesuai topik yang dia NYATAKAN sendiri?

    Ini menguji anggapan yang menopang C2 dan C6: bahwa "pernah menguji" adalah
    petunjuk keahlian. Kalau seorang dosen menguji apa saja yang kebetulan jatuh
    ke KK-nya, maka riwayat bukan pengganti data topik, dan tidak boleh dibaca
    seolah begitu.

    Pembandingnya judul acak dari korpus yang sama. Tanpa itu angka apa pun
    terdengar meyakinkan, karena judul TA satu fakultas memang berbagi banyak
    kata.
    """
    import random
    from collections import defaultdict

    topik = {}
    wb = openpyxl.load_workbook(REPO_ROOT / "Data Sipprop.xlsx",
                                read_only=True, data_only=True)
    for ws in wb.worksheets:
        h = _hdr(ws)
        for r in ws.iter_rows(min_row=2, values_only=True):
            k = str(r[h["kode_dosen"]] or "").strip().upper()
            t = _kata(r[h["topik"]])
            if k and t:
                topik[k] = t

    ws = openpyxl.load_workbook(berkas, read_only=True, data_only=True)[TAB_UJI]
    h = _hdr(ws)
    diuji, semua = defaultdict(list), []
    for r in ws.iter_rows(min_row=2, values_only=True):
        j = _kata(r[h["judul"]])
        if not j:
            continue
        semua.append(j)
        for kol in ("penguji 1", "penguji 2"):
            d = sah(r[h[kol]])
            if d:
                diuji[d].append(j)

    rnd = random.Random(7)
    punya = [d for d in diuji if d in topik and len(diuji[d]) >= 2]
    obs = [len(topik[d] & j) for d in punya for j in diuji[d]]
    acak = [len(topik[d] & rnd.choice(semua)) for d in punya for _ in diuji[d]]
    return {"dosen": len(punya), "n": len(obs),
            "rata": sum(obs) / max(len(obs), 1), "rata_acak": sum(acak) / max(len(acak), 1),
            "satu": sum(x > 0 for x in obs), "satu_acak": sum(x > 0 for x in acak)}


if __name__ == "__main__":
    sidang = muat()
    r = ukur(sidang)

    print(f"Uji  : {r['n']} sidang berpenguji lengkap, KK {r['kk']}")
    print(f"Cara : leave-one-out, peringkat frekuensi menguji dalam KK\n")
    print(f"{'top-N':>6} {'>=1 penguji benar':>19} {'kedua benar':>13} {'acak (>=1)':>12}")
    for b in BATAS:
        h, n = r["hasil"][b], r["n"]
        print(f"{b:>6} {h['satu']*100/n:>17.0f}% {h['dua']*100/n:>12.0f}% "
              f"{r['acak'][b]*100/n:>11.0f}%")

    k = kontrol()
    print(f"\nPembanding: daftar calon yang ADMIN isi sendiri ({k['n']} sidang, "
          f"{k['terisi']*100//k['n']}% terisi)")
    print(f"  >=1 penguji dari daftar calon : {k['satu']*100//k['n']}%")
    print(f"  KEDUA penguji dari daftar     : {k['dua']*100//k['n']}%")
    print("  -> manusia yang tahu topik, beban, dan kesediaan pun hanya menentukan "
          f"{k['dua']*100//k['n']}% pasangan.")

    t = ukur_topik_vs_diuji()
    print(f"\nApakah 'pernah menguji' menandakan keahlian? ({t['dosen']} dosen, "
          f"{t['n']} pasangan topik-judul)")
    print(f"  rata kata beririsan : {t['rata']:.2f} asli | {t['rata_acak']:.2f} acak")
    print(f"  >=1 kata sama       : {t['satu']*100//t['n']}% asli | "
          f"{t['satu_acak']*100//t['n']}% acak")
    print(f"  -> {100 - t['satu']*100//t['n']}% judul yang dia uji tidak berbagi "
          "satu kata pun dengan topiknya sendiri.")

    # Yang diukur di sini harus benda yang sama dengan yang dipakai produksi.
    # Dengan riwayat penuh (tanpa leave-one-out) peringkatnya wajib identik
    # dengan riwayat.cadangan pada masukan yang sama.
    from app.db import SessionLocal, init_db, pakai_db_uji
    from app.models import Riwayat
    from app.riwayat import cadangan, impor
    from sqlalchemy import delete
    pakai_db_uji("ukur_cadangan")
    init_db()
    with SessionLocal() as s:
        s.execute(delete(Riwayat))
        s.commit()
        impor(s, "uji", [{"nim": x["nim"], "kk": x["kk"], "pemb1": None, "pemb2": None,
                          "penguji1": list(x["penguji"])[0],
                          "penguji2": list(x["penguji"])[1], "tanggal": None}
                         for x in sidang if x["kk"]])
        s.commit()
        kk = max(r["kk"], key=r["kk"].get)
        dikenal = {d for x in sidang for d in x["penguji"]}
        prod = cadangan(s, kk, kecuali=set(), dikenal=dikenal, batas=6)
        mine = peringkat(sidang, kk, kecuali_nim="", kecuali=set())[:6]
        assert prod == mine, f"menyimpang dari produksi:\n  cadangan={prod}\n  ukur={mine}"
    print(f"\nOK: peringkat di skrip ini identik dengan riwayat.cadangan (KK {kk}).")
