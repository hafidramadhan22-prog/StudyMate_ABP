"""Bentuk ketersediaan dosen yang SUNGGUHAN, diukur dari korpus.

Kenapa ini ada. Instans uji solver dibuat di `apps/solver/penjadwal/bench.py`, dan
ketersediaannya satu baris:

    tutup = r.sample(slot, k=int(len(slot) * 0.15))

Acak merata, 15% slot, tiap dosen sendiri-sendiri. Ketersediaan sungguhan tidak begitu,
dan bedanya menentukan seberapa sesak instansnya:

  di dalam satu dosen   blokirnya BERURUTAN. Orang menulis "Senin sampai Rabu" atau
                        "minggu pertama saya di luar kota", bukan slot tersebar
  antar dosen           blokirnya MENUMPUK di hari yang sama. Jumat, minggu pertama,
                        minggu yang ada agenda fakultas

Instans yang lebih sesak bisa membuat solver jauh lebih berat, dan gejala kalau tidak
kuat TIDAK menunjuk sebabnya: prosesnya dibunuh kehabisan memori, atau menyerah kehabisan
waktu padahal jadwalnya sebenarnya ada.

Godaan terbesar di sini menebak bentuk yang "kira-kira bergerombol" lalu mengukur tebakan
sendiri. Itu menghasilkan angka yang terasa lebih jujur dan sama mengarangnya. Jadi
bentuknya diambil dari 951 jawaban dosen yang benar-benar ada, lewat parser aturan yang
sama dengan yang dipakai produksi.

Jawaban aslinya TIDAK dicetak dan tidak disimpan, mengikuti `ukur_korpus` yang
keluarannya sudah gitignored karena mengutip jawaban sungguhan.

Jalankan:  python -m scripts.ukur_bentuk
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from datetime import date
from calendar import monthrange
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.nlu.ketersediaan import urai  # noqa: E402
from scripts.ukur_korpus import ambil  # noqa: E402

# Jendela 30 hari, PERSIS seperti satu periode sidang, dan sengaja BUKAN jendela lebar
# yang dipakai `ukur_korpus`.
#
# `ukur_korpus` memakai 2023 sampai 2027 dengan alasan yang benar untuk pekerjaannya: ia
# mengukur apakah parser BISA membaca kalimatnya, jadi tanggal apa pun tidak boleh
# terpotong jendela. Dipakai di sini, hasilnya omong kosong: "setiap Senin" mengembang
# jadi 261 hari dan "selama periode" jadi 1.826, sehingga rata-rata hari yang diblokir
# terbaca 371 dari periode yang panjangnya 30 hari.
#
# Angka itu sempat tercetak sebelum diperiksa, dan ini kesalahan yang sudah tertulis di
# CLAUDE.md: ukur dengan periode yang cocok dengan kalimatnya.
#
# Jendela sempit ini juga yang dipakai produksi: parser selalu dipanggil dengan periode
# sidang yang sebenarnya, dan tanggal di luarnya memang dibuang. Akibatnya jawaban yang
# menyebut bulan lain tidak menyumbang apa-apa di sini, dan jumlahnya ikut dilaporkan
# supaya pembaca tahu berapa besar sampelnya.
LEBAR_MULAI, LEBAR_SELESAI = date(2023, 1, 1), date(2027, 12, 31)

KELUARAN = Path(__file__).resolve().parents[3] / "docs" / "bukti" / "bentuk-ketersediaan.json"
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]



def _rentang(tanggal: list) -> list[int]:
    """Panjang tiap rentang hari BERURUTAN dalam satu jawaban.

    Ini yang membedakan blokir sungguhan dari acak: tiga hari berturut menutup jauh
    lebih banyak kombinasi daripada tiga hari terpencar, walau jumlah slotnya sama.
    """
    if not tanggal:
        return []
    urut = sorted(set(tanggal))
    keluar, panjang = [], 1
    for a, b in zip(urut, urut[1:]):
        if (b - a).days == 1:
            panjang += 1
        else:
            keluar.append(panjang)
            panjang = 1
    keluar.append(panjang)
    return keluar


def ukur() -> dict:
    """Bentuk blokir, tiap jawaban diukur di BULANNYA SENDIRI.

    Ini yang membuat angkanya berarti, dan cara sebelumnya salah.

    Percobaan pertama memaksa seluruh korpus ke satu jendela September 2026. Korpusnya
    mencakup beberapa periode 2024 sampai 2026, jadi jawaban untuk Juli dipaksa jatuh ke
    September dan terbaca memblokir seluruh periode. Hasilnya 30% dosen terbaca tidak bisa
    sepanjang periode, dan itu mustahil: kalau benar, FIF tidak akan pernah bisa menerbitkan
    195 jadwal seperti yang nyatanya terjadi.

    Jadi tiap jawaban diurai dengan jendela lebar, lalu dinilai terhadap **bulan yang
    memuat paling banyak tanggalnya sendiri**. Jawaban berulang seperti "setiap Senin"
    otomatis wajar juga: di bulan mana pun ia menutup empat sampai lima hari.
    """
    jawaban = ambil()
    porsi: list[float] = []          # porsi hari kerja sebulan yang diblokir
    rentang: list[int] = []
    sehari_penuh = per_sesi = 0
    hari_minggu: Counter = Counter()
    bebas = tak_terurai = 0

    for teks in jawaban:
        h = urai(teks, LEBAR_MULAI, LEBAR_SELESAI)
        if h.bebas:
            bebas += 1
            continue
        if not h.tertangani or not h.entri:
            tak_terurai += 1
            continue
        blok = [(t, s) for t, s, bisa in h.entri if not bisa]
        if not blok:
            continue
        # Bulan yang paling banyak disebut jawaban ini, itulah periodenya
        bulan = Counter((t.year, t.month) for t, _ in blok).most_common(1)[0][0]
        milik = [(t, s) for t, s in blok if (t.year, t.month) == bulan]
        tanggal = sorted({t for t, _ in milik})
        # Akhir pekan tidak pernah dipakai sidang, jadi memblokirnya tidak menyesakkan
        # apa pun. Yang dihitung cuma hari kerja, supaya porsinya sebanding dengan
        # ruang cari solver yang juga hanya hari kerja.
        kerja = [t for t in tanggal if t.weekday() < 5]
        n_kerja = sum(1 for d in range(1, monthrange(*bulan)[1] + 1)
                      if date(bulan[0], bulan[1], d).weekday() < 5)
        if not kerja:
            continue
        porsi.append(len(kerja) / n_kerja)
        rentang += _rentang(kerja)
        for t, s in milik:
            if s is None:
                sehari_penuh += 1
            else:
                per_sesi += 1
            hari_minggu[t.weekday()] += 1

    n = len(porsi)
    if not n:
        raise SystemExit("Tidak ada jawaban yang terurai jadi blokir. Cek parsernya.")
    urut = sorted(porsi)
    total = sum(hari_minggu.values()) or 1
    return {
        "jawaban_dibaca": len(jawaban),
        "menyatakan_bebas": bebas,
        "tidak_terurai_aturan": tak_terurai,
        "dosen_dengan_blokir": n,
        "porsi_hari_kerja_diblokir": {
            "rata": round(sum(porsi) / n, 3),
            "tengah": round(urut[n // 2], 3),
            "p90": round(urut[int(n * 0.9) - 1], 3),
            "blokir_penuh": sum(1 for x in porsi if x > 0.95),
        },
        "panjang_rentang_berurutan": {
            "rata": round(statistics.mean(rentang), 2),
            "tengah": statistics.median(rentang),
            "maks": max(rentang),
            "sebaran": dict(sorted(Counter(rentang).items())),
        },
        "sehari_penuh_vs_per_sesi": {
            "sehari_penuh": sehari_penuh,
            "per_sesi": per_sesi,
            "porsi_sehari_penuh": round(sehari_penuh / max(sehari_penuh + per_sesi, 1), 3),
        },
        "penumpukan_hari": {
            HARI[d]: round(hari_minggu.get(d, 0) / total, 3) for d in range(5)
        },
    }


if __name__ == "__main__":
    b = ukur()
    print(f"{b['jawaban_dibaca']} jawaban dibaca, {b['dosen_dengan_blokir']} punya blokir "
          f"yang terurai, {b['menyatakan_bebas']} menyatakan bebas, "
          f"{b['tidak_terurai_aturan']} tidak terurai aturan")
    print()

    h = b["porsi_hari_kerja_diblokir"]
    print(f"PORSI HARI KERJA DIBLOKIR  rata {h['rata']:.1%}  tengah {h['tengah']:.1%}  "
          f"p90 {h['p90']:.1%}  yang memblokir hampir penuh: {h['blokir_penuh']}")
    print(f"   pembanding: bench.py sekarang memakai 15,0% rata untuk semua dosen")

    r = b["panjang_rentang_berurutan"]
    print(f"PANJANG BERURUTAN          rata {r['rata']}  tengah {r['tengah']}  maks {r['maks']}")
    print(f"   sebarannya: {r['sebaran']}")

    s_ = b["sehari_penuh_vs_per_sesi"]
    print(f"SEHARI PENUH               {s_['porsi_sehari_penuh']:.1%}")

    print("PENUMPUKAN per hari kerja:")
    for nama, porsi in b["penumpukan_hari"].items():
        print(f"   {nama:8} {porsi:6.1%} {'#' * int(porsi * 100)}")

    KELUARAN.parent.mkdir(parents=True, exist_ok=True)
    KELUARAN.write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print(f"Angkanya di {KELUARAN}. Jawaban aslinya tidak ikut disimpan.")
