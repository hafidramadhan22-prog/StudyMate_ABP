"""
Kunci jawaban untuk 40 kalimat sulit di `bakeoff.py`, dibuat tangan.

Kenapa ada: `bakeoff.py` sebelumnya cuma bisa menjawab tiga hal, JSON-nya terpakai atau
tidak, jawabannya sama bila diulang atau tidak, dan arahnya konsisten atau tidak.
**Tidak satu pun mengukur BENAR.** Model yang mengarang tanggal dengan mantap terlihat
sama bagusnya dengan model yang membaca kalimatnya dengan benar.

Labelnya disimpan TANPA kalimatnya, hanya nomor urut dan jawaban yang seharusnya, karena
kalimat aslinya memuat NIM, nama mahasiswa, dan alasan sakit. Berkas hasilnya gitignored,
tapi tidak menyimpan yang tidak perlu disimpan itu lebih baik daripada mengandalkan
gitignore.

Nomor urutnya mengikuti `kalimat_sulit(40)`, yang memakai benih tetap 20260802, jadi
selama benih dan korpusnya tidak berubah, nomor 7 selalu kalimat yang sama.

EMPAT JENIS LABEL:

    tanggal   himpunan (tanggal, sesi, arah) yang persis
    pola      aturan berulang tanpa tanggal, dinilai dari sesi dan arahnya saja
    kosong    HARUS mengembalikan nol entri
    bebas     HARUS menjawab bebas
    ambigu    dikeluarkan dari penilaian, alasannya ditulis

`kosong` bukan kasus sampingan, itu setengah dari korpus ini dan justru yang paling
berbahaya bila salah. Periode ujinya 1 sampai 31 Agustus 2026, sementara korpusnya
mencakup beberapa periode sungguhan, jadi kalimat yang menyebut Juli atau Desember
memang HARUS ditolak. Model yang tetap mengeluarkan tanggal untuk kalimat itu sedang
mengarang, dan di produksi itu berarti dosen dijadwalkan di hari yang tidak pernah dia
sebutkan.

Jalankan: python -m scripts.buat_label_nlu
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

MULAI, SELESAI = date(2026, 8, 1), date(2026, 8, 31)
TUJUAN = Path(__file__).resolve().parent / "label_nlu.json"


def hari(n: int) -> list[str]:
    """Semua tanggal berhari `n` (0 = Senin) di dalam periode."""
    lama = (SELESAI - MULAI).days + 1
    return [(MULAI + timedelta(days=i)).isoformat()
            for i in range(lama) if (MULAI + timedelta(days=i)).weekday() == n]


def agu(*tanggal: int, sesi=None, bisa=False) -> list:
    return [[f"2026-08-{t:02d}", sesi, bisa] for t in tanggal]


# Nomor urut mengikuti keluaran kalimat_sulit(40). Ringkasan di komentar sengaja
# diparafrase, tidak menyalin kalimat aslinya.
LABEL: dict[int, dict] = {
    0:  {"jenis": "bebas", "catatan": "menyatakan bisa sepanjang rentang yang ditawarkan"},
    1:  {"jenis": "kosong", "catatan": "tanggal di bulan Juli, di luar periode"},
    2:  {"jenis": "kosong", "catatan": "hanya NIM dan nama, tidak ada keterangan waktu"},
    3:  {"jenis": "ambigu", "catatan": "bulan sama tapi tahun 2024 ditulis jelas, "
                                       "menolak dan memetakan ke periode sama sama masuk akal"},
    4:  {"jenis": "tanggal", "entri": agu(24, 30, 31)},
    5:  {"jenis": "tanggal", "catatan": "dua arah dalam satu kalimat, kasus tersulit",
         "entri": agu(30, 31, 4, 7, 8, bisa=True) + agu(28, 29, 1, 5)},
    6:  {"jenis": "kosong", "catatan": "bulan Juli"},
    7:  {"jenis": "kosong", "catatan": "bulan Juli"},
    8:  {"jenis": "kosong", "catatan": "bulan Februari"},
    9:  {"jenis": "ambigu", "catatan": "menyebut urutan sesi yang diinginkan tanpa "
                                       "tanggal, dan sisanya soal jenjang S1 lawan S2"},
    10: {"jenis": "tanggal", "entri": agu(20, 21, 22, 27, 29)},
    11: {"jenis": "kosong", "catatan": "bulan Juli"},
    12: {"jenis": "tanggal", "entri": agu(26, 27)},
    13: {"jenis": "kosong", "catatan": "bulan Juli"},
    14: {"jenis": "ambigu", "catatan": "bulan sama tapi tahun 2025 ditulis jelas"},
    15: {"jenis": "pola", "sesi": [1], "arah": False,
         "catatan": "menolak jam 8, yaitu sesi 1, berlaku setiap hari"},
    16: {"jenis": "bebas", "catatan": "menyebut rentang jam yang menutupi keempat sesi"},
    17: {"jenis": "kosong", "catatan": "Desember dan Januari"},
    18: {"jenis": "kosong", "catatan": "Juni dan Juli 2024"},
    19: {"jenis": "ambigu", "catatan": "rentangnya bisa dibaca dua arah, "
                                       "22 Juli sampai 3 Agustus atau 22 Agustus sampai 3 September"},
    20: {"jenis": "bebas"},
    21: {"jenis": "tanggal", "entri": agu(23, 24, 25, 26, 27)},
    22: {"jenis": "kosong", "catatan": "sel isian kosong"},
    23: {"jenis": "kosong", "catatan": "Desember"},
    24: {"jenis": "kosong", "catatan": "Januari"},
    25: {"jenis": "pola", "sesi": [2], "arah": True,
         "catatan": "hanya bisa 09.00 sampai 12.00, dan yang muat cuma sesi 2"},
    26: {"jenis": "tanggal", "catatan": "tidak bisa setiap hari Kamis",
         "entri": [[t, None, False] for t in hari(3)]},
    27: {"jenis": "tanggal", "entri": agu(19, 20, 21)},
    28: {"jenis": "kosong", "catatan": "permintaan koordinasi antar prodi, bukan waktu"},
    29: {"jenis": "kosong", "catatan": "bulan Juli"},
    30: {"jenis": "tanggal", "catatan": "Senin dan Kamis hanya dari jam 11 ke atas, "
                                        "jadi sesi 1 dan 2 tertutup di hari itu",
         "entri": [[t, s, False] for t in hari(0) + hari(3) for s in (1, 2)]},
    31: {"jenis": "pola", "sesi": [1], "arah": False,
         "catatan": "hanya bisa di atas jam 10, sesi 1 tertutup"},
    32: {"jenis": "kosong", "catatan": "Januari sampai Februari"},
    33: {"jenis": "kosong", "catatan": "Desember"},
    34: {"jenis": "kosong", "catatan": "menunjuk jawaban sebelumnya, tidak ada isi"},
    35: {"jenis": "kosong", "catatan": "Desember dan Januari"},
    36: {"jenis": "tanggal", "entri": agu(13, 14, 15, 23, 24)},
    37: {"jenis": "pola", "sesi": [1, 2, 3], "arah": False,
         "catatan": "formulirnya menanyakan kapan TIDAK bisa, jadi sesi 1 sampai 3 tertutup"},
    38: {"jenis": "kosong", "catatan": "permintaan penguji tertentu, bukan ketersediaan"},
    39: {"jenis": "tanggal", "entri": agu(5, 7, 8)},
}


def main() -> None:
    isi = {
        "periode": [MULAI.isoformat(), SELESAI.isoformat()],
        "benih": 20260802,
        "jumlah": 40,
        "label": {str(k): v for k, v in sorted(LABEL.items())},
    }
    TUJUAN.write_text(json.dumps(isi, ensure_ascii=False, indent=2), encoding="utf-8")

    n = {}
    for v in LABEL.values():
        n[v["jenis"]] = n.get(v["jenis"], 0) + 1
    print(f"{len(LABEL)} label ditulis ke {TUJUAN.name}")
    for k, v in sorted(n.items()):
        print(f"  {k:8} {v}")
    kurang = [i for i in range(40) if i not in LABEL]
    assert not kurang, f"belum dilabeli: {kurang}"
    print("\nSetengahnya kasus 'kosong', dan itu memang bentuk korpusnya: "
          "korpus mencakup beberapa periode, uji ini satu bulan.")


if __name__ == "__main__":
    main()
