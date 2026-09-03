"""Apa yang sedang dibayar di GCP, dan berapa per jam.

Dibuat untuk dijalankan Iqbal kapan saja tanpa perlu paham GCP:

    python -m scripts.cek_biaya

Alasannya satu kalimat: Pak Rifki minta pemakaiannya dipantau, dan janji berhati-hati
bukan pemantauan. Yang ini bisa diperiksa sendiri, kapan pun, tanpa menunggu siapa pun
melaporkan.

Dua hal yang paling sering disalahpahami soal tagihan GCP, dan keduanya ditampilkan
terpisah di sini:

  MESIN (CPU dan RAM)  ditagih per detik, dan BERHENTI saat dimatikan
  DISK                 ditagih terus, mati atau hidup, sampai benar-benar DIHAPUS

Jadi mematikan mesin memangkas sebagian besar tagihan, tapi tidak semuanya. Yang
menghabiskan sisanya cuma menghapus.

Harganya dari katalog Cloud Billing untuk `asia-southeast2`, diambil 13 dan 14 Agustus
2026, langsung dalam rupiah. Ditulis sebagai angka di sini, bukan diambil ulang tiap
jalan, karena skrip pemantau biaya yang butuh jaringan untuk memberi tahu biaya adalah
skrip yang diam persis saat paling dibutuhkan. Cara memperbaruinya ada di
`.gcp-cek/ambil_harga.py`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys

WILAYAH = "asia-southeast2"

# Rupiah, harga katalog Jakarta. Lihat RAB-GCP.md bagian 8e.
H_VCPU_JAM = 530.087168          # E2 Instance Core
H_RAM_JAM = 71.033502            # E2 Instance Ram, per GiB
H_DISK_PD_BULAN = 939.769996     # Storage PD Capacity, per GiB
H_DISK_BAL_BULAN = 2349.424991   # Balanced PD Capacity, per GiB
H_SQL_MIKRO_JAM = 247.593249     # Cloud SQL Postgres micro
H_SQL_KECIL_JAM = 822.298747     # Cloud SQL Postgres small
H_SQL_VCPU_JAM = 970.493246
H_SQL_RAM_JAM = 164.459749
H_SQL_DISK_BULAN = 3994.022485   # penyimpanan standard
H_RAHASIA_BULAN = 1084.349996    # per versi rahasia
H_GCS_BULAN = 415.667498         # per GiB, kelas standard

JAM_SEBULAN = 730.0

# e2-micro dan e2-small berbagi inti, jadi vCPU-nya pecahan, bukan angka di namanya.
# Salah membaca ini membuat perkiraan meleset tiga kali lipat, dan itu benar-benar
# terjadi 14 Agustus sebelum SKU-nya diperiksa.
MESIN = {
    "e2-micro": (0.25, 1.0),
    "e2-small": (0.5, 2.0),
    "e2-medium": (1.0, 4.0),
    "e2-standard-2": (2.0, 8.0),
    "e2-standard-4": (4.0, 16.0),
}


GCLOUD = shutil.which("gcloud")


def _gcloud(*arg: str) -> list:
    """Jalankan gcloud dan kembalikan JSON-nya.

    Gagal dengan KERAS, tidak diam-diam mengembalikan daftar kosong.

    Versi pertama skrip ini menelan setiap galat dan mengembalikan `[]`, yang berarti
    gcloud yang tidak ketemu atau izin yang kurang akan terbaca sebagai "tidak ada
    sumber daya berbayar" dan dilaporkan **Rp 0 dengan yakin**. Untuk alat yang
    tujuannya menenangkan orang soal tagihan, itu kebalikan dari berguna.
    """
    if not GCLOUD:
        raise SystemExit(
            "gcloud tidak ditemukan di PATH.\n"
            "Kalau terminalnya dibuka sebelum gcloud dipasang, tutup lalu buka lagi.\n"
            "Skrip ini berhenti daripada melaporkan Rp 0 yang belum tentu benar.")
    h = subprocess.run([GCLOUD, *arg, "--format=json"],
                       capture_output=True, text=True, timeout=180)
    if h.returncode != 0:
        raise SystemExit(
            f"gcloud {' '.join(arg)} gagal:\n{h.stderr.strip()[:400]}\n\n"
            "Skrip ini berhenti daripada melaporkan angka yang tidak lengkap.")
    return json.loads(h.stdout or "[]")


def _rp(x: float) -> str:
    return f"Rp {x:,.0f}".replace(",", ".")


def kumpulkan() -> tuple[list[tuple[str, str, float, float]], list[str]]:
    """Kembalikan (baris, saran). Baris: nama, keadaan, mesin/jam, disk/jam."""
    baris: list[tuple[str, str, float, float]] = []
    saran: list[str] = []

    for i in _gcloud("sql", "instances", "list"):
        nama = i.get("name", "?")
        # Cloud SQL menyebut instans yang dihentikan lewat activationPolicy, bukan
        # lewat state, dan yang dihentikan tetap membayar disknya.
        hidup = (i.get("settings", {}).get("activationPolicy") or "").upper() == "ALWAYS"
        tier = i.get("settings", {}).get("tier", "")
        if tier == "db-f1-micro":
            mesin = H_SQL_MIKRO_JAM
        elif tier == "db-g1-small":
            mesin = H_SQL_KECIL_JAM
        elif tier.startswith("db-custom-"):
            try:
                _, _, v, mb = tier.split("-")
                mesin = int(v) * H_SQL_VCPU_JAM + int(mb) / 1024 * H_SQL_RAM_JAM
            except Exception:
                mesin = H_SQL_KECIL_JAM
        else:
            mesin = H_SQL_KECIL_JAM
        gb = float(i.get("settings", {}).get("dataDiskSizeGb") or 10)
        baris.append((f"Cloud SQL {nama} ({tier})",
                      "HIDUP" if hidup else "mati",
                      mesin if hidup else 0.0,
                      gb * H_SQL_DISK_BULAN / JAM_SEBULAN))
        if hidup:
            saran.append(f"gcloud sql instances patch {nama} --activation-policy NEVER")

    for v in _gcloud("compute", "instances", "list"):
        nama = v.get("name", "?")
        hidup = v.get("status") == "RUNNING"
        zona = (v.get("zone") or "").rsplit("/", 1)[-1]
        tipe = (v.get("machineType") or "").rsplit("/", 1)[-1]
        vcpu, ram = MESIN.get(tipe, (2.0, 8.0))
        baris.append((f"VM {nama} ({tipe})", "HIDUP" if hidup else "mati",
                      (vcpu * H_VCPU_JAM + ram * H_RAM_JAM) if hidup else 0.0, 0.0))
        if hidup:
            saran.append(f"gcloud compute instances stop {nama} --zone={zona}")

    # Disk dihitung terpisah dari VM-nya, karena disk yang VM-nya sudah dihapus tetap
    # ada dan tetap ditagih. Itu cara paling umum menemukan tagihan yang tidak ada
    # yang mengaku memakainya.
    for d in _gcloud("compute", "disks", "list"):
        gb = float(d.get("sizeGb") or 0)
        jenis = (d.get("type") or "").rsplit("/", 1)[-1]
        h = H_DISK_BAL_BULAN if "balanced" in jenis or "ssd" in jenis else H_DISK_PD_BULAN
        nempel = "terpakai" if d.get("users") else "TIDAK DIPAKAI"
        baris.append((f"Disk {d.get('name','?')} ({gb:.0f} GB, {jenis})", nempel,
                      0.0, gb * h / JAM_SEBULAN))

    n = len(_gcloud("secrets", "list"))
    if n:
        baris.append((f"Secret Manager ({n} rahasia)", "-", 0.0,
                      n * H_RAHASIA_BULAN / JAM_SEBULAN))

    for s in _gcloud("run", "services", "list", f"--region={WILAYAH}"):
        # Layanan yang boleh tidur tidak menagih apa pun saat sepi, jadi angkanya nol
        # sampai ada yang memakainya. Yang berbahaya justru min-instances di atas nol.
        nama = s.get("metadata", {}).get("name", "?")
        anot = s.get("spec", {}).get("template", {}).get("metadata", {}).get(
            "annotations", {})
        mini = int(anot.get("autoscaling.knative.dev/minScale") or 0)
        if mini:
            baris.append((f"Cloud Run {nama} (min-instances={mini})", "HIDUP TERUS",
                          mini * (1 * H_VCPU_JAM + 2 * H_RAM_JAM) / 1, 0.0))
            saran.append(f"gcloud run services update {nama} --region={WILAYAH} "
                         f"--min-instances=0")
        else:
            baris.append((f"Cloud Run {nama}", "tidur saat sepi", 0.0, 0.0))

    return baris, saran


def main() -> int:
    baris, saran = kumpulkan()
    proyek = subprocess.run([GCLOUD, "config", "get-value", "project"],
                            capture_output=True, text=True).stdout.strip()
    print(f"\nProject: {proyek}")
    print(f"Harga katalog {WILAYAH}, 14 Agustus 2026\n")

    if not baris:
        print("  Tidak ada sumber daya berbayar sama sekali.\n")
        print("  Rp 0 per jam.\n")
        return 0

    print(f"  {'Apa':44} {'Keadaan':16} {'Mesin/jam':>11} {'Disk/jam':>10}")
    print("  " + "-" * 84)
    m_tot = d_tot = 0.0
    for nama, keadaan, m, d in baris:
        m_tot += m
        d_tot += d
        print(f"  {nama[:44]:44} {keadaan:16} {_rp(m):>11} {_rp(d):>10}")
    print("  " + "-" * 84)
    print(f"  {'SEKARANG':44} {'':16} {_rp(m_tot):>11} {_rp(d_tot):>10}")
    print()

    jam = m_tot + d_tot
    print(f"  Sekarang                       {_rp(jam)} per jam")
    print(f"  Kalau dibiarkan sehari penuh   {_rp(jam * 24)}")
    print(f"  Kalau dibiarkan sebulan penuh  {_rp(jam * JAM_SEBULAN)}")
    print(f"  Kalau semua mesin dimatikan    {_rp(d_tot)} per jam, "
          f"{_rp(d_tot * 24)} per hari, cuma disk")
    print()

    if saran:
        print("  Mematikan yang sedang hidup:\n")
        for s in saran:
            print(f"    {s}")
        print()
        print("  Mematikan TIDAK menghapus data. Yang berhenti cuma biaya mesinnya;")
        print("  disk tetap ditagih sampai benar-benar dihapus.")
    else:
        print("  Tidak ada mesin yang sedang hidup.")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
