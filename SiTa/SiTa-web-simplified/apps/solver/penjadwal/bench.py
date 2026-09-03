"""
Berapa lama CP-SAT menyusun jadwal, diukur pada beberapa ukuran masalah.

Ditulis untuk proposal penelitian: angka waktu tanpa status solver tidak berarti
apa-apa, karena INFEASIBLE selalu lebih cepat daripada OPTIMAL dan akan terbaca
seperti prestasi. Setiap baris di sini karena itu melaporkan keduanya.

DIKALIBRASI ULANG 16 Agustus 2026, dan yang lama salah pada tiga hal sekaligus.

Docstring ini dulu berbunyi "bentuk instansnya mengikuti data 2526-1 yang asli" dengan
angka 198 dosen : 437 mahasiswa, 25 ruang x 30 hari. Tidak satu pun benar sebagai bentuk
SATU PERIODE SIDANG, karena angkanya diambil dari kolam plotting satu semester, bukan dari
periode. Diperiksa ke `Proses Penjadwalan` dan `Plotting Ruangan NEW` di berkas aslinya:

                        dulu di sini      periode 2526-1 sungguhan
    mahasiswa               437               ~200 sampai 227
    dosen                   198 (1:2,2)       184 (hampir 1:1)
    hari                    30 kalender       12 hari kerja, 22 Des sampai 9 Jan
    akhir pekan             ikut terpakai     tidak pernah dipakai
    ruang                   25 selalu         25 tersedia, 2 sampai 15 dipakai per hari

Yang ketiga paling mahal. Karena `bench` memulai periodenya 1 September dan tidak ada yang
memeriksa hari apa yang terpakai, cacat di `bangun_input` yang menyerahkan Sabtu dan Minggu
ke solver hidup berbulan-bulan tanpa terlihat. Alat ukur yang bentuknya tidak mungkin
terjadi tidak akan pernah menemukan cacat yang cuma muncul pada bentuk yang mungkin.

Jadi bawaannya sekarang bentuk periode yang sungguhan. `ukur_memori` dan kawan-kawan tetap
bisa diberi N besar untuk menekan mesin, dan itu memang gunanya; yang berubah cuma bahwa
angka bawaannya kini meramalkan sesuatu.

    ~1 dosen per mahasiswa
    25 ruang x 12 hari kerja x 4 sesi  ->  1200 kursi untuk ~200 sidang
    ~10% TA Capstone (dua sesi)
    ketersediaan dari sebaran terukur, lihat PORSI_DIBLOKIR

Jalankan: python -m penjadwal.bench
"""
from __future__ import annotations

import random
import time
from datetime import date, timedelta
from pathlib import Path

from .solver import selesaikan

JFA = ["Lektor Kepala", "Lektor", "Asisten Ahli", "Asisten Ahli", "NJAD"]


# Bentuk ketersediaan yang DIUKUR dari 951 jawaban dosen sungguhan, 14 Agustus 2026,
# lewat `apps/api/scripts/ukur_bentuk.py`. Angkanya bisa dihitung ulang dari korpusnya.
#
# Yang penting bukan rata-ratanya, melainkan EKORNYA. `bench` lama memberi setiap dosen
# 15% slot tertutup, rata untuk semua. Kenyataannya:
#
#     tengah   14,3% hari kerja       mirip 15% yang dipakai selama ini
#     rata     31,7%                  jauh lebih tinggi, ditarik ekornya
#     p90      100%
#     83 dari 512 dosen memblokir hampir seluruh bulan
#
# Jadi dosen yang di tengah memang seperti dugaan lama, tapi ada kelompok yang nyaris
# tidak bisa sama sekali, dan merekalah yang menyesakkan jadwal karena setiap mahasiswa
# yang menempel pada mereka kehilangan hampir semua pilihannya.
#
# Satu dugaan yang TERBANTAH dan sengaja dicatat: kami menyangka blokir menumpuk di hari
# yang sama antar dosen, misalnya Jumat. Tidak. Sebarannya 14% sampai 18% per hari kerja,
# nyaris rata. Yang menumpuk justru di dalam satu dosen: 367 dari 1.533 blokir panjangnya
# tepat 5 hari, yaitu satu minggu kerja penuh.
PORSI_DIBLOKIR = [0.0, 0.03, 0.07, 0.10, 0.14, 0.19, 0.29, 0.48, 0.86, 1.0]
PANJANG_BLOKIR = [1] * 720 + [2] * 299 + [3] * 119 + [4] * 28 + [5] * 367
PORSI_SEHARI_PENUH = 0.306

# STRUKTURNYA MASIH DIKARANG, DAN LEBIH LONGGAR DARIPADA KENYATAAN. Diukur 15 Agustus
# 2026 lewat `apps/api/scripts/ukur_struktur.py` pada 240 mahasiswa sungguhan dari
# `PENGUJI 2526-1`, dengan ketersediaan dari sebaran di atas untuk kedua sisi:
#
#                             asli        di sini
#     calon penguji sah        2             6
#     pasangan yang mungkin    1            15        <- comb(calon, 2)
#     bimbingan terberat      19            10
#     calon layak Penguji 1   tidak dijamin  dijamin  <- lihat `layak` di bawah
#
#     hasilnya            OPTIMAL 6,1 detik  OPTIMAL 30,6 detik
#                             299 MB           1.084 MB
#
# Baris "pasangan" yang menerangkan sisanya. `solver.py` memilih TEPAT DUA penguji dari
# daftar calon, jadi dua calon berarti pasangannya terpaksa dan yang tersisa hanya soal
# waktu dan ruang. Ruang carinya runtuh, dan instans asli jadi LIMA KALI lebih cepat dan
# TIGA SETENGAH KALI lebih ringan daripada yang dibuat di sini.
#
# Jadi angka dari berkas ini adalah BATAS ATAS, bukan ramalan, dan itu sebabnya
# strukturnya sengaja tidak diganti: mesin yang dipesan berdasarkan angka di sini akan
# kebesaran, bukan kekecilan, dan sheet FIF memang berniat memakai enam kolom calon
# (kolom 3 sampai 6 ada, cuma sedang kosong).
#
# Yang TIDAK boleh disimpulkan dari sini: bahwa data asli lebih mudah. Ia lebih ringan
# justru karena tidak punya pilihan, dan harganya 17 dari 240 mahasiswa yang tidak bisa
# dijadwalkan sama sekali, yang membuat solver menolak SELURUH periode. Kelenturan yang
# hilang tidak muncul di angka waktu; ia muncul sebagai penolakan.


def blokir(r: random.Random, kerja: list[str], sesi: list[int],
           porsi: float | None = None) -> list[tuple[str, int]]:
    """Slot yang ditutup SATU dosen, mengikuti sebaran terukur di atas.

    Dipisah dari `instans` supaya `scripts/ukur_struktur.py` memakai persis kode yang
    sama waktu menempelkan ketersediaan pada struktur pembimbing yang sungguhan. Dua
    salinan akan berbeda diam-diam suatu hari, dan angka kedua alat ukur berhenti bisa
    dibandingkan tanpa ada yang sadar.
    """
    if porsi is None:
        porsi = r.choice(PORSI_DIBLOKIR)
    butuh = round(len(kerja) * porsi)
    hari_tutup: set[str] = set()
    while len(hari_tutup) < butuh:
        panjang = min(r.choice(PANJANG_BLOKIR), butuh - len(hari_tutup))
        awal = r.randrange(max(1, len(kerja) - panjang + 1))
        hari_tutup.update(kerja[awal:awal + panjang])
    tutup = []
    # `sorted`, dan itu bukan kerapian. Set berisi teks diiterasi mengikuti hash, dan
    # Python mengacak benih hash tiap proses. Tanpa ini, dua proses dengan benih yang
    # SAMA memilih hari sehari-penuh yang berbeda, jadi instansnya tidak sama dan
    # janji "deterministik lewat benih" di docstring `instans` tidak benar. Ditemukan
    # 15 Agustus waktu blok ini dipisah; berlaku sejak bentuk `asli` ada, 14 Agustus.
    for t in sorted(hari_tutup):
        if r.random() < PORSI_SEHARI_PENUH:
            tutup += [(t, s) for s in sesi]          # sehari penuh, empat sesi
        else:
            tutup.append((t, r.choice(sesi)))
    return tutup


def instans(n_mhs: int, benih: int = 7, n_hari: int = 18, bentuk: str = "asli") -> dict:
    """Satu instans sintetis dengan rasio data asli, deterministik lewat benih.

    `bentuk` menentukan ketersediaan dosennya:

        asli   sebaran yang diukur dari korpus sungguhan, dengan ekornya. BAWAAN
        acak   15% slot acak merata untuk semua, seperti sebelum 14 Agustus 2026

    Bawaannya `asli` karena alat ukur yang bawaannya mengukur keadaan yang tidak pernah
    terjadi akan terus dikutip orang. `acak` tetap ada supaya seluruh angka yang sudah
    tercatat di changelog masih bisa direproduksi apa adanya.
    """
    r = random.Random(benih)
    # 184 dosen untuk 201 mahasiswa di periode 2526-1 yang sungguhan. Angka lama, 1 dosen
    # per 2,2 mahasiswa, diambil dari kolam plotting satu semester: 198 dosen dibagi 437
    # baris SKTA. Itu bukan bentuk periode, dan bedanya bukan kosmetik, karena jumlah
    # dosen menentukan berapa banyak kalender yang harus dicocokkan serentak.
    n_dosen = max(6, round(n_mhs * 0.92))
    n_ruang = max(1, round(n_mhs / 8.0))     # 25 ruang untuk 201 mahasiswa

    kode = [f"D{i:03d}" for i in range(n_dosen)]
    sesi = [1, 2, 3, 4]

    # HARI KERJA SAJA, dan itu yang paling penting dari kalibrasi ini. Versi lama
    # menyerahkan seluruh hari kalender ke solver, termasuk Sabtu dan Minggu, sehingga
    # cacat yang sama di `bangun_input` tidak pernah terlihat oleh alat ukur mana pun.
    # FIF tidak pernah menyidangkan di akhir pekan; diperiksa ke 220 sidang terbit.
    mulai = date(2026, 9, 1)
    tanggal = [t for t in
               ((mulai + timedelta(days=i)).isoformat() for i in range(n_hari))
               if date.fromisoformat(t).weekday() < 5]
    slot = [(t, s) for t in tanggal for s in sesi]
    kerja = tanggal

    dosen = {}
    for d in kode:
        if bentuk == "acak":
            # 15% slot ditutup, meniru ketersediaan yang dosen isi sendiri.
            tutup = r.sample(slot, k=int(len(slot) * 0.15))
        else:
            # Porsi diambil dari sebaran sungguhan, lalu diisi sebagai RENTANG
            # BERURUTAN, bukan slot tersebar. Tiga hari berturut menutup jauh lebih
            # banyak kombinasi daripada tiga hari terpencar walau jumlahnya sama.
            tutup = blokir(r, kerja, sesi)
        dosen[d] ={"jfa": r.choice(JFA), "tidak_bisa": [[t, s] for t, s in tutup]}

    # Penguji 1 wajib minimal Asisten Ahli (C3), jadi instans harus punya cukup
    # calon yang memenuhi syarat atau yang terukur cuma kegagalan bikinan kita.
    #
    # Di data sungguhan jaminan ini TIDAK ADA, dan itu bukan detail kecil: 17 dari 240
    # mahasiswa punya kedua calonnya NJAD atau tanpa JFA tercatat, jadi C3 mustahil dan
    # solver menolak seluruh periode. Dijaga di sini supaya yang diukur waktu penyusunan,
    # bukan kegagalan data; yang menghitung kegagalan itu `scripts/ukur_struktur.py`.
    layak = [d for d in kode if dosen[d]["jfa"] != "NJAD"]

    mhs = []
    for i in range(n_mhs):
        pemb = r.sample(kode, k=r.choice([1, 2]))
        sisa = [d for d in kode if d not in pemb]
        calon = r.sample(sisa, k=6)
        if not any(c in layak for c in calon):        # jamin C3 bisa dipenuhi
            calon[0] = r.choice([d for d in layak if d not in pemb])
        mhs.append({"nim": f"13012{i:05d}", "pemb": pemb, "calon_penguji": calon,
                    "dua_sesi": r.random() < 0.10})

    return {"periode": {"tanggal": tanggal, "sesi": sesi},
            "ruang": [f"R{i:02d}" for i in range(n_ruang)],
            "dosen": dosen, "mahasiswa": mhs, "pasangan": {},
            "konfigurasi": {"pemb2_wajib_hadir": False,
                            "min_jfa_penguji1": "asisten ahli"}}


def ukur(ukuran=(25, 50, 100, 200, 300, 437, 600), detik_maks: int = 300) -> list:
    baris = []
    print(f"{'mahasiswa':>9} {'dosen':>6} {'ruang':>6} {'slot':>6} "
          f"{'status':>10} {'detik':>8} {'terjadwal':>10}")
    for n in ukuran:
        data = instans(n)
        t0 = time.perf_counter()
        h = selesaikan(data, detik_maks=detik_maks)
        dt = time.perf_counter() - t0
        n_slot = len(data["periode"]["tanggal"]) * 4 * len(data["ruang"])
        print(f"{n:>9} {len(data['dosen']):>6} {len(data['ruang']):>6} {n_slot:>6} "
              f"{h.status:>10} {dt:>8.1f} {len(h.jadwal or []):>10}")
        baris.append((n, h.status, dt, len(h.jadwal or [])))
    return baris


def ukur_kelonggaran(n_mhs: int = 437, hari=(19, 22, 25, 30, 40),
                     detik_maks: int = 300) -> list:
    """Waktu terhadap sempitnya periode, pada jumlah mahasiswa yang tetap.

    Ini dimensi yang lebih penting daripada N untuk perencanaan: yang membuat
    solver lama bukan banyaknya mahasiswa, melainkan seberapa mepet kursinya.
    """
    baris = []
    print(f"\n{n_mhs} mahasiswa, periode diperpendek:")
    print(f"{'hari':>6} {'kursi':>7} {'kursi/mhs':>10} {'status':>12} {'detik':>8}")
    for h in hari:
        data = instans(n_mhs, n_hari=h)
        kursi = h * 4 * len(data["ruang"])
        t0 = time.perf_counter()
        r = selesaikan(data, detik_maks=detik_maks)
        dt = time.perf_counter() - t0
        print(f"{h:>6} {kursi:>7} {kursi / n_mhs:>10.1f} {r.status:>12} {dt:>8.1f}")
        baris.append((h, r.status, dt))
    return baris


def ukur_worker(n_mhs: int = 437, n_hari: int = 30, worker=(1, 2, 4, 8),
                detik_maks: int = 300) -> list:
    """Waktu terhadap jumlah worker CP-SAT, untuk menentukan berapa vCPU yang dibeli.

    JEBAKAN YANG SUDAH MENGGIGIT SEKALI, DAN TIDAK BERSUARA. Percobaan pertama
    menambal `cp_model.CpSolver` dari luar supaya `__init__`-nya menyetel worker.
    Tapi `selesaikan()` menulis `num_workers` SESUDAH objeknya dibuat, jadi tambalan
    itu ditimpa setiap kali: keempat angkanya adalah 8 worker diukur empat kali,
    selisihnya derau, dan kesimpulannya — bahwa 8 worker hampir tidak berguna —
    dipakai menyarankan mesin GCP yang lebih kecil.

    Karena itu jumlah worker kini masuk lewat argumen `selesaikan(worker=...)`.
    Kalau suatu saat parameter itu hilang lagi, uji di bawah akan gagal, bukan
    diam-diam mengukur hal yang salah.
    """
    baris = []
    print(f"\n{n_mhs} mahasiswa, {n_hari} hari, jumlah worker CP-SAT:")
    print(f"{'worker':>7} {'status':>12} {'detik':>8}")
    for w in worker:
        data = instans(n_mhs, n_hari=n_hari)
        t0 = time.perf_counter()
        h = selesaikan(data, detik_maks=detik_maks, worker=w)
        dt = time.perf_counter() - t0
        print(f"{w:>7} {h.status:>12} {dt:>8.1f}")
        baris.append((w, h.status, dt))
    return baris


def _ukur_satu(n: int, w: int, detik_maks: int) -> tuple[float, str, float]:
    """Satu pengukuran di PROSES INI. Dipanggil lewat subproses oleh `ukur_memori`."""
    import threading

    import psutil
    p = psutil.Process()
    puncak, jalan = [p.memory_info().rss], [True]

    def cuplik():
        while jalan[0]:
            puncak[0] = max(puncak[0], p.memory_info().rss)
            time.sleep(0.05)

    t = threading.Thread(target=cuplik, daemon=True)
    t.start()
    data = instans(n)
    t0 = time.perf_counter()
    h = selesaikan(data, detik_maks=detik_maks, worker=w)
    dt = time.perf_counter() - t0
    jalan[0] = False
    t.join(1)
    return puncak[0] / 1024 / 1024, h.status, dt


def ukur_memori(kasus=((100, 2), (437, 2), (437, 8), (600, 2), (600, 8)),
                detik_maks: int = 300) -> list:
    """Puncak memori sungguhan, untuk menentukan ukuran mesin GCP.

    DIPERBAIKI 12 Agustus, dan versi sebelumnya salah dengan cara yang mahal.

    Yang lama membaca RSS **sesudah** `selesaikan` kembali, saat CP-SAT sudah melepas
    struktur pencariannya. Yang terbaca sisa memori, bukan puncaknya: 437 mahasiswa
    tercatat 398 MB padahal puncaknya 3.510 MB. Sisa sesudah selesai memang 413 MB, jadi
    angka lama itu bukan derau melainkan pengukuran yang benar pada saat yang salah.

    Akibatnya nyata kalau dipakai memesan mesin: kontainer 1 GB tidak melambat waktu
    kehabisan memori, ia DIBUNUH di tengah penyusunan, dan gejalanya tidak menunjuk
    sebabnya.

    Dua hal yang membuat versi ini benar:

    1. **Dicuplik selama solver bekerja**, bukan dibaca sesudahnya
    2. **Tiap kasus di proses terpisah**, karena RSS tidak pernah turun lagi sesudah naik.
       Diukur berurutan dalam satu proses, kasus 100 mahasiswa terbaca 930 MB, lebih besar
       daripada 600 mahasiswa, yaitu angka yang jelas mustahil dan memang artefak

    Jumlah worker ikut jadi sumbu, karena **memorinya naik mengikuti worker, bukan
    mengikuti jumlah mahasiswa**: 437 mahasiswa memakai 1,5 GB dengan 2 worker dan 3,5 GB
    dengan 8, sementara 600 mahasiswa dengan 2 worker cuma 2,1 GB.
    """
    import json
    import subprocess
    import sys

    baris = []
    print(f"\n{'mahasiswa':>9} {'worker':>7} {'puncak':>10} {'status':>10} {'detik':>8}")
    for n, w in kasus:
        # Subproses, bukan pemanggilan langsung. Ini bukan kerumitan yang dicari-cari:
        # tanpa proses baru, angka kasus kedua dan seterusnya membawa puncak kasus
        # sebelumnya dan seluruh tabelnya jadi omong kosong.
        r = subprocess.run(
            [sys.executable, "-c",
             "import sys,json;sys.path.insert(0,%r);"
             "from penjadwal.bench import _ukur_satu;"
             "print(json.dumps(_ukur_satu(%d,%d,%d)))"
             % (str(Path(__file__).resolve().parents[1]), n, w, detik_maks)],
            capture_output=True, text=True)
        if r.returncode != 0:
            print(f"{n:>9} {w:>7}   GAGAL: {r.stderr.strip().splitlines()[-1][:60]}")
            continue
        mb, status, dt = json.loads(r.stdout.strip().splitlines()[-1])
        print(f"{n:>9} {w:>7} {mb:>7.0f} MB {status:>10} {dt:>8.1f}")
        baris.append((n, w, mb, status))
    print("\nCatatan: puncak SELURUH proses Python, sudah termasuk interpreter dan "
          "OR-Tools. Ukuran kontainer harus di atas angka ini, bukan pas.")
    return baris


if __name__ == "__main__":
    hasil = ukur()
    ukur_kelonggaran()
    ukur_worker()
    ukur_memori()
    # Yang harus benar berapa pun cepatnya: kalau solver bilang sukses, semua
    # mahasiswa terjadwal. Waktu yang bagus dengan jadwal separuh itu bukan hasil.
    for n, status, _, jadi in hasil:
        if status in ("OPTIMAL", "FEASIBLE"):
            assert jadi == n, f"{n} mahasiswa tapi {jadi} terjadwal, status {status}"
    print("\nOK: setiap hasil sukses menjadwalkan seluruh mahasiswanya.")
