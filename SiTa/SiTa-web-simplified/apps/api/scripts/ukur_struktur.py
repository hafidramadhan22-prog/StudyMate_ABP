"""Solver diukur pada struktur pembimbing dan penguji yang SUNGGUHAN.

Kenapa ini ada. Bentuk **ketersediaan** sudah dibetulkan 14 Agustus lewat
`scripts/ukur_bentuk.py`: `bench.instans()` kini memakai sebaran yang diukur dari 951
jawaban dosen. Yang masih dikarang seluruhnya **siapa membimbing siapa, dan siapa calon
pengujinya**, dan di situ kenyataan paling jauh dari tebakan:

    r.sample(kode, k=r.choice([1, 2]))     pembimbing, disebar merata
    calon = r.sample(sisa, k=6)            enam calon penguji untuk setiap mahasiswa

Sheet aslinya tidak begitu. `solver.py` memaksa TEPAT DUA penguji dipilih dari daftar
calon, jadi enam calon berarti lima belas pasangan yang bisa dicoba, sementara dua calon
berarti SATU dan pasangannya terpaksa. Kalau sheet asli memang cuma memberi dua, seluruh
angka kami diukur dengan kebebasan yang solver tidak pernah punya.

Bebannya juga tidak rata. Generator membagi bimbingan hampir sama besar; di sheet asli ada
dosen yang membimbing puluhan mahasiswa, dan setiap mahasiswanya bersaing memperebutkan
waktu kosong orang yang sama.

YANG TIDAK IKUT KELUAR DARI SINI: nama, NIM, dan kode dosen. Kode tiga huruf itu inisial
orang. `periksa_solver.py` mencetak kode dosen paling berat dan NIM yang gagal karena
keluarannya memang dibaca admin; berkas ini keluarannya disimpan ke `docs/bukti/` yang
ikut git, jadi isinya hitungan dan sebaran saja.

Jalankan, sesudah `DATABASE_URL=sqlite:///struktur.db python -m scripts.impor_xlsx`:

    python -m scripts.ukur_struktur
"""
from __future__ import annotations

import json
import os
import random
import statistics
import sys
import threading
import time
from collections import Counter
from datetime import date, timedelta
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "apps" / "solver"))

# Sebelum `app.config` diimpor, karena DATABASE_URL dibaca sekali saat impor. Basis data
# ini sengaja BUKAN `sita.db`: yang itu dipakai uji manual dan tidak boleh tertimpa.
os.environ.setdefault("DATABASE_URL", "sqlite:///struktur.db")

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Periode  # noqa: E402
from app.penjadwalan import WORKER, bangun_input  # noqa: E402
from penjadwal.bench import blokir, instans  # noqa: E402
from penjadwal.pemeriksa import periksa  # noqa: E402
from penjadwal.solver import periksa_kelayakan, selesaikan  # noqa: E402

# Periode sidang sungguhan, 30 hari, sama persis dengan `bench`. Periode hasil impor
# tertulis 1 Januari sampai 31 Desember: itu penampung supaya baris mahasiswa punya
# induk, bukan jadwal sidang yang direncanakan. Dipakai apa adanya, ruang carinya jadi
# 365 hari dan angkanya tidak berarti apa-apa.
MULAI, N_HARI = date(2026, 9, 1), 30
BENIH = 7
KELUARAN = Path(__file__).resolve().parents[3] / "docs" / "bukti" / "struktur-asli.json"


def bentuk_struktur(data: dict) -> dict:
    """Angka yang menggambarkan struktur, tanpa satu pun identitas."""
    bimbing: Counter = Counter()
    n_calon, n_pasangan, punya_pemb2 = [], [], 0
    jfa_calon: Counter = Counter()
    for m in data["mahasiswa"]:
        pemb = [d for d in (m.get("pemb") or []) if d]
        for d in pemb:
            bimbing[d] += 1
        if len(pemb) > 1:
            punya_pemb2 += 1
        # Calon yang SAH, yaitu sesudah pembimbing sendiri dibuang. Solver menghitungnya
        # begitu (C11), dan calon yang ternyata pembimbingnya sendiri tidak menambah
        # kebebasan apa pun walau tertulis di sheet.
        calon = [c for c in dict.fromkeys(m.get("calon_penguji") or []) if c not in set(pemb)]
        n_calon.append(len(calon))
        n_pasangan.append(comb(len(calon), 2))
        # JFA calon dihitung karena C3 menuntut Penguji 1 minimal Asisten Ahli, dan
        # dengan dua calon saja satu NJAD sudah memaksa yang satunya. Dua-duanya NJAD
        # berarti mahasiswanya mustahil, dan yang bisa memperbaikinya cuma data.
        for c in calon:
            jfa_calon[(data["dosen"].get(c, {}).get("jfa") or "TIDAK TERCATAT").title()] += 1

    b = sorted(bimbing.values(), reverse=True)
    return {
        "mahasiswa": len(data["mahasiswa"]),
        "dosen_terdaftar": len(data["dosen"]),
        "dosen_membimbing": len(bimbing),
        "punya_pembimbing_2": round(punya_pemb2 / max(len(data["mahasiswa"]), 1), 3),
        "bimbingan_per_dosen": {
            "maks": b[0] if b else 0,
            "p90": b[int(len(b) * 0.1)] if b else 0,
            "tengah": statistics.median(b) if b else 0,
            "rata": round(statistics.mean(b), 1) if b else 0,
        },
        "calon_sah_per_mahasiswa": dict(sorted(Counter(n_calon).items())),
        # Inti perbandingannya. Berapa pasangan penguji yang boleh solver pilih untuk
        # tiap mahasiswa: nol berarti mahasiswanya ditolak sebelum solver mulai, satu
        # berarti pasangannya terpaksa dan yang tersisa hanya soal waktu dan ruang.
        "pasangan_penguji_mungkin": dict(sorted(Counter(n_pasangan).items())),
        "jfa_calon_penguji": dict(jfa_calon.most_common()),
    }


def sempitkan(data: dict, benih: int = BENIH) -> dict:
    """Periode dipendekkan jadi 30 hari, lalu ketersediaan ditempelkan.

    Ketersediaan sungguhan belum ada: dosen mengisinya lewat bot, dan periode ini belum
    pernah dijalankan. Jadi dipakai sebaran yang SUDAH diukur, lewat `bench.blokir` yang
    sama persis, supaya yang berbeda antara pengukuran ini dan `bench` benar-benar hanya
    strukturnya. Tanpa ini setiap dosen terbaca bebas sepanjang bulan, dan instansnya
    jauh lebih longgar daripada kenyataan mana pun.
    """
    tanggal = [(MULAI + timedelta(days=i)).isoformat() for i in range(N_HARI)]
    kerja = [t for t in tanggal if date.fromisoformat(t).weekday() < 5]
    sesi = data["periode"]["sesi"] or [1, 2, 3, 4]
    data["periode"] = {"tanggal": tanggal, "sesi": sesi}

    r = random.Random(benih)
    # Diurutkan supaya urutan tarikan acak tidak bergantung urutan baris basis data.
    for kode in sorted(data["dosen"]):
        data["dosen"][kode]["tidak_bisa"] = [[t, s] for t, s in blokir(r, kerja, sesi)]
    return data


def kelompokkan(keluhan: list[str]) -> dict:
    """Sebab penolakan dihitung per jenis. NIM di dalam teksnya tidak ikut."""
    pola = {
        "calon_penguji_kurang_dari_2": "calon penguji sah cuma",
        "tidak_ada_calon_layak_penguji1": "memenuhi syarat Penguji 1",
        "tidak_ada_waktu_sama_sekali": "tidak ada satu pun waktu",
        "pembimbing_wajib_hadir_penuh": "wajib hadir",
    }
    keluar = Counter()
    for k in keluhan:
        for nama, jejak in pola.items():
            if jejak in k:
                keluar[nama] += 1
                break
        else:
            keluar["lain"] += 1
    return dict(keluar)


def buang_tak_layak(data: dict, keluhan: list[str]) -> dict:
    """Salinan data tanpa mahasiswa yang dikeluhkan pra-periksa.

    Perlu karena `selesaikan` menolak SELURUH instans begitu satu mahasiswa tidak layak,
    jadi tanpa ini tidak ada satu pun angka waktu atau memori untuk struktur asli: yang
    terukur cuma 0,2 detik untuk menolak.

    Satu lintasan cukup. Tiap keluhan hanya melihat satu mahasiswa beserta orang-orangnya
    sendiri, tanpa ruang dan tanpa persaingan, jadi membuang seorang mahasiswa tidak
    pernah membuat mahasiswa lain jadi tidak layak.
    """
    buang = {k.split(":", 1)[0].strip() for k in keluhan if ":" in k}
    sisa = [m for m in data["mahasiswa"] if m["nim"] not in buang]
    return {**data, "mahasiswa": sisa}


def ukur(data: dict, detik_maks: int = 300) -> dict:
    """Satu penyelesaian, puncak memori dicuplik SELAMA solver bekerja.

    Dibaca sesudah selesai, angkanya salah dengan cara yang mahal: CP-SAT sudah melepas
    struktur pencariannya, dan 437 mahasiswa pernah tercatat 398 MB padahal puncaknya
    3.510 MB. Subproses seperti `bench.ukur_memori` tidak perlu di sini karena berkas ini
    mengukur satu kasus dalam satu proses, dan itu persis syaratnya.
    """
    import psutil
    p = psutil.Process()
    puncak, jalan = [p.memory_info().rss], [True]

    def cuplik():
        while jalan[0]:
            puncak[0] = max(puncak[0], p.memory_info().rss)
            time.sleep(0.05)

    threading.Thread(target=cuplik, daemon=True).start()
    t0 = time.perf_counter()
    h = selesaikan(data, detik_maks=detik_maks, worker=WORKER)
    detik = time.perf_counter() - t0
    jalan[0] = False

    jadwal = [j.__dict__ if hasattr(j, "__dict__") else j for j in (h.jadwal or [])]
    salah = periksa(data, jadwal) if jadwal else []
    for x in salah[:5]:
        print(f"  PELANGGARAN: {x}")
    beban = Counter(h.beban or {})
    return {
        "status": h.status,
        "detik": round(detik, 1),
        "puncak_mb": round(puncak[0] / 1024 / 1024),
        "mahasiswa": len(data["mahasiswa"]),
        "terjadwal": len(jadwal),
        "pelanggaran": len(salah),
        # Contohnya dicetak ke layar saja, TIDAK masuk hasil. Teks pelanggaran memuat NIM
        # dan kode dosen, dan hasil ini disimpan ke `docs/bukti/` yang ikut git. Sekarang
        # angkanya nol, jadi kebocorannya baru muncul justru di hari yang paling buruk.
        "_contoh_dicetak": len(salah[:5]),
        "beban_min": min(beban.values()) if beban else 0,
        "beban_maks": max(beban.values()) if beban else 0,
        "sebab": kelompokkan(h.sebab or []),
    }


def _cetak_struktur(judul: str, s: dict) -> None:
    b = s["bimbingan_per_dosen"]
    print(f"\n{judul}")
    print(f"  mahasiswa {s['mahasiswa']}, dosen membimbing {s['dosen_membimbing']} "
          f"dari {s['dosen_terdaftar']} terdaftar")
    print(f"  bimbingan per dosen : maks {b['maks']}  p90 {b['p90']}  "
          f"tengah {b['tengah']}  rata {b['rata']}")
    print(f"  punya pembimbing 2  : {s['punya_pembimbing_2']:.0%}")
    print(f"  calon sah per mhs   : {s['calon_sah_per_mahasiswa']}")
    print(f"  pasangan penguji    : {s['pasangan_penguji_mungkin']}")
    print(f"  jfa calon penguji   : {s['jfa_calon_penguji']}")


def main() -> None:
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            raise SystemExit(
                "Basis datanya kosong. Impor dulu:\n"
                "  DATABASE_URL=sqlite:///struktur.db python -m scripts.impor_xlsx")
        print(f"Periode {p.nama} dari {os.environ['DATABASE_URL']}")
        asli = bangun_input(p, s)
    if not asli["mahasiswa"]:
        raise SystemExit("Tidak ada mahasiswa yang layak dijadwalkan di periode ini.")

    n = len(asli["mahasiswa"])
    asli = sempitkan(asli)
    buatan = instans(n, benih=BENIH, n_hari=N_HARI)

    s_asli, s_buatan = bentuk_struktur(asli), bentuk_struktur(buatan)
    _cetak_struktur("STRUKTUR ASLI", s_asli)
    _cetak_struktur(f"BUATAN, instans({n}) yang selama ini dipakai", s_buatan)

    # Pra-periksa dipanggil sendiri, karena `selesaikan` menolak SELURUH instans begitu
    # satu mahasiswa tidak layak dan hanya mengembalikan TIDAK_LAYAK. Yang berguna bukan
    # statusnya melainkan berapa mahasiswa dan sebab apa.
    keluhan = periksa_kelayakan(asli)
    print(f"\nPRA-PERIKSA: {len(keluhan)} keluhan  {kelompokkan(keluhan)}")

    hasil = {"struktur_asli": s_asli, "struktur_buatan": s_buatan,
             "pra_periksa": kelompokkan(keluhan), "pra_periksa_jumlah": len(keluhan),
             "periode_hari": N_HARI, "worker": WORKER}

    print("\nPENYELESAIAN, struktur asli, ketersediaan dari sebaran terukur")
    hasil["asli"] = ukur(asli)
    print(f"  {hasil['asli']}")

    if keluhan:
        sisa = buang_tak_layak(asli, keluhan)
        print(f"\nULANG tanpa {n - len(sisa['mahasiswa'])} mahasiswa yang dikeluhkan, "
              f"supaya ada angka waktu dan memori untuk struktur asli")
        hasil["asli_sisa"] = ukur(sisa)
        print(f"  {hasil['asli_sisa']}")

    print(f"\nPEMBANDING, instans({n}) buatan, ketersediaan dari sebaran yang sama")
    hasil["buatan"] = ukur(buatan)
    print(f"  {hasil['buatan']}")

    KELUARAN.parent.mkdir(parents=True, exist_ok=True)
    KELUARAN.write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nAngkanya di {KELUARAN}. Tidak ada nama, NIM, atau kode dosen di dalamnya.")

    # Gerbang, bukan laporan yang dibaca kalau sempat. Instans yang lebih sesak boleh
    # membuat solver lebih lambat atau menyerah; ia tidak boleh membuatnya menghasilkan
    # jadwal yang melanggar aturan keras.
    if any(hasil.get(k, {}).get("pelanggaran") for k in ("asli", "asli_sisa", "buatan")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
