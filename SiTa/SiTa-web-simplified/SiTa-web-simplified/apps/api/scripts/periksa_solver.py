"""
Memeriksa solver menyeluruh, dan mengatakan apa yang TIDAK diperiksanya.

Temuan demo butir 15. Pengamatan Iqbal: "jadwalnya tersusun dengan oke", dan dia benar,
tapi pengamatan bukan pemeriksaan. Solver yang salah tidak menghasilkan error, ia
menghasilkan jadwal yang kelihatan wajar dan menempatkan satu dosen di dua ruangan pada
jam yang sama. Yang membuat kesalahan itu terlihat cuma pemeriksa yang menghitung ulang
dari awal.

`penjadwal/pemeriksa.py` sudah ada dan ditulis tanpa berbagi kode dengan solver, dan itu
seluruh nilainya: pemeriksa yang mengimpor logika solver akan menyetujui kesalahan solver
dan tidak ada yang belajar apa pun. Yang belum ada, sampai berkas ini, pemeriksaan yang
dijalankan pada data sungguhan lalu hasilnya dicatat.

TIGA HAL YANG DILAPORKAN, dan yang kedua yang paling sering disalahpahami:

  1. Setiap aturan keras yang ADA di model, dihitung ulang dari jadwal jadinya
  2. Setiap aturan yang TIDAK ada di model, disebut namanya. Sebelas dari delapan belas
     aturan ada di CP-SAT; tujuh sisanya dijaga bot, importir, atau data. Membaca "0
     pelanggaran" lalu menyimpulkan seluruh C1 sampai C18 aman adalah kesimpulan yang
     salah, dan hanya daftar ini yang mencegahnya
  3. Bentuk hasilnya: beban per dosen, pemakaian ruang, dan siapa yang tidak terjadwal

Jalankan:

    python -m scripts.periksa_solver              # periode berjalan di basis data
    python -m scripts.periksa_solver --skala 437  # instans sintetis seukuran data asli
    python -m scripts.periksa_solver --simpan     # tulis hasilnya ke docs/bukti/
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "apps" / "solver"))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Periode  # noqa: E402
from app.penjadwalan import WORKER, bangun_input  # noqa: E402
from penjadwal.pemeriksa import periksa  # noqa: E402
from penjadwal.solver import selesaikan  # noqa: E402

# Aturan yang TIDAK ditegakkan model, beserta siapa yang menjaganya. Angka 11 dari 18
# sering dikutip tanpa daftar ini, dan tanpa daftarnya angka itu tidak berarti apa-apa.
DI_LUAR_MODEL = {
    "C5": "peringatan ketersediaan kurang, dihitung bot lalu disampaikan ke dosennya",
    "C8": "beban 0 harus diperiksa manusia, dilaporkan bot, bukan dipaksa solver",
    "C12": "sesi 1 sampai 4 saja, dijaga data tabel sesi",
    "C14": "satu sidang satu jam setengah, dijaga data tabel sesi",
    "C15": "mahasiswa 'pengganti sidang' tidak dijadwalkan, disaring importir",
    "C17": "dosen menunjuk penggantinya sendiri, tindakan admin lewat ganti_penguji",
    "C18": "berkas SIPETA hanya untuk sidang yang sudah diterima, dijaga ekspor",
}


def _laporkan(data: dict, h, detik: float) -> dict:
    salah = periksa(data, [j.__dict__ if hasattr(j, "__dict__") else j
                           for j in h.jadwal],
                    tak_terjadwal=set(h.tak_terjadwal))
    n_mhs = len(data["mahasiswa"])
    terjadwal = len(h.jadwal)
    beban = Counter(h.beban or {})
    slot = (len(data["periode"]["tanggal"]) * len(data["periode"]["sesi"])
            * len(set(data["ruang"])))

    print(f"\nstatus solver      : {h.status}")
    print(f"waktu              : {detik:.1f} detik")
    print(f"mahasiswa          : {terjadwal} dari {n_mhs} terjadwal")
    print(f"kapasitas slot     : {slot} (hari x sesi x ruang), terpakai "
          f"{terjadwal / slot * 100:.1f}%" if slot else "kapasitas slot     : 0")

    print("\nPEMERIKSA MANDIRI (ditulis tanpa berbagi kode dengan solver)")
    if salah:
        print(f"  {len(salah)} PELANGGARAN ATURAN KERAS:")
        for x in salah[:20]:
            print(f"  - {x}")
        if len(salah) > 20:
            print(f"  - dan {len(salah) - 20} lagi")
    else:
        print("  0 pelanggaran pada C1, C2, C3, C8, C9, C10, C11, C13, C16")

    # C8 muncul di kedua daftar, dan itu bukan salah cetak. Ada DUA aturan bernomor C8
    # di dua dokumen yang berbeda: SCHEDULING_RULES memakainya untuk "semua orang
    # terjadwal tepat sekali", alur-jadwal memakainya untuk "beban 0 harus dicek
    # manusia". Yang pertama ada di model, yang kedua tidak.
    print("\nTIDAK DIPERIKSA DI SINI, karena tidak ada di model:")
    for k, v in DI_LUAR_MODEL.items():
        print(f"  {k}: {v}")

    if beban:
        ringan, berat = min(beban.values()), max(beban.values())
        print(f"\nbeban dosen        : {ringan} sampai {berat} sidang, "
              f"rata-rata {sum(beban.values()) / len(beban):.1f}")
        # Selisih beban bukan pelanggaran, C7 itu preferensi. Dilaporkan karena inilah
        # yang paling sering ditanyakan dosen, dan angkanya harus datang dari hitungan.
        paling = beban.most_common(3)
        print("  paling berat     : "
              + ", ".join(f"{k} ({v})" for k, v in paling))

    tak_terjadwal = ({m["nim"] for m in data["mahasiswa"]}
                     - {getattr(j, "nim", None) or j["nim"] for j in h.jadwal})
    if tak_terjadwal:
        print(f"\n{len(tak_terjadwal)} mahasiswa TIDAK terjadwal: "
              + ", ".join(sorted(tak_terjadwal)[:10]))
        for sebab in (h.sebab or [])[:5]:
            print(f"  sebab: {sebab}")

    return {"status": h.status, "detik": round(detik, 2), "mahasiswa": n_mhs,
            "terjadwal": terjadwal, "pelanggaran": salah,
            "di_luar_model": sorted(DI_LUAR_MODEL),
            "beban_min": min(beban.values()) if beban else 0,
            "beban_maks": max(beban.values()) if beban else 0,
            "tak_terjadwal": sorted(tak_terjadwal)}


def main() -> None:
    skala = 0
    for i, a in enumerate(sys.argv):
        if a == "--skala" and i + 1 < len(sys.argv):
            skala = int(sys.argv[i + 1])

    if skala:
        from penjadwal.bench import instans
        print(f"Instans sintetis, {skala} mahasiswa, rasio data asli.")
        data = instans(skala)
    else:
        init_db()
        with SessionLocal() as s:
            p = s.scalar(select(Periode).order_by(Periode.id.desc()))
            if not p:
                raise SystemExit("Belum ada periode di basis data. "
                                 "Pakai --skala N untuk instans sintetis.")
            print(f"Periode {p.nama}: {p.tanggal_mulai} sampai {p.tanggal_selesai}")
            data = bangun_input(p, s)
        if not data["mahasiswa"]:
            raise SystemExit("Periode ini belum punya mahasiswa yang layak dijadwalkan.")

    # Jumlah worker diambil dari jalur produksi, bukan dibiarkan memakai bawaan solver.
    #
    # Sebelum ini baris di bawah berbunyi `selesaikan(data)`, jadi ia memakai bawaan 8
    # sementara `penjadwalan.py` memakai 2. Alat ukurnya mengukur sesuatu yang sistem ini
    # tidak pernah lakukan, dan bedanya bukan kosmetik: 8 worker memuncak di 3.510 MB dan
    # 2 worker di 1.520 MB. Dijalankan di VM bot admin 14 Agustus, versi lama DIBUNUH
    # kehabisan memori, exit 137, dan itu nyaris terbaca sebagai "mesinnya kurang besar".
    #
    # Aturannya: yang diukur harus jalur yang dipakai, atau angkanya tidak meramalkan
    # apa pun.
    t0 = time.time()
    h = selesaikan(data, worker=WORKER)
    detik = time.time() - t0
    hasil = _laporkan(data, h, detik)

    if "--simpan" in sys.argv:
        tujuan = (Path(__file__).resolve().parents[3] / "docs" / "bukti"
                  / f"periksa-solver-{datetime.now():%Y%m%d-%H%M}.json")
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        tujuan.write_text(json.dumps(hasil, indent=2, ensure_ascii=False),
                          encoding="utf-8")
        print(f"\nHasil disimpan: {tujuan}")

    # Keluar tidak nol bila ada pelanggaran, supaya berkas ini bisa dipakai sebagai
    # gerbang, bukan cuma laporan yang dibaca kalau sempat.
    if hasil["pelanggaran"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
