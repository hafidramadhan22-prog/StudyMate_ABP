"""Periksa setiap tautan markdown di repo, dan laporkan yang targetnya tidak ada.

Kenapa ini ada. 19 Agustus seluruh dokumen dipindah ke `docs/`, 21 berkas dengan puluhan
rujukan silang. Pekerjaan seperti itu **gagalnya senyap**: tautan patah tidak menimbulkan
galat apa pun, tidak menggagalkan satu uji pun, dan tidak terlihat sampai ada orang yang
mengklik lalu tidak menemukan apa-apa. Berkas ini yang membuatnya berisik.

Dipakai dua kali: sekali SEBELUM memindah untuk mendapat angka dasar, sekali sesudah.
Yang dibandingkan selisihnya, bukan angka mutlaknya, karena beberapa tautan memang sudah
patah sejak sebelum pemindahan dan itu bukan urusan pemindahannya.

    python -m scripts.cek_tautan_dokumen            # seluruh repo
    python -m scripts.cek_tautan_dokumen --dasar    # simpan angka dasar
    python -m scripts.cek_tautan_dokumen --banding  # bandingkan dengan angka dasar

Yang TIDAK diperiksa, dan disengaja: tautan http, karena memeriksanya berarti menyentuh
jaringan dan hasilnya berubah-ubah; dan jangkar `#bagian`, karena judul markdown bisa
sah tanpa jangkar yang cocok.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

AKAR = Path(__file__).resolve().parents[3]          # .../sita
DASAR = Path(__file__).resolve().parent / ".tautan-dasar.json"

# [teks](target). Tautan gambar `![...]` ikut, karena berkas gambar yang hilang sama
# menyesatkannya dengan dokumen yang hilang.
POLA = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")

LEWATI_DIR = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def _lewati(p: Path) -> bool:
    return any(bagian in LEWATI_DIR for bagian in p.parts)


def periksa() -> list[tuple[str, str, int]]:
    """Kembalikan (berkas, target, nomor_baris) untuk tiap tautan yang targetnya hilang."""
    patah: list[tuple[str, str, int]] = []
    for md in sorted(AKAR.rglob("*.md")):
        if _lewati(md):
            continue
        for n, baris in enumerate(md.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for target in POLA.findall(baris):
                t = target.strip().split()[0]           # buang judul: (file.md "judul")
                if t.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                t = unquote(t.split("#", 1)[0])          # buang jangkar
                if not t:
                    continue
                if not (md.parent / t).resolve().exists():
                    patah.append((str(md.relative_to(AKAR)).replace("\\", "/"), t, n))
    return patah


if __name__ == "__main__":
    hasil = periksa()
    kunci = sorted(f"{b}|{t}" for b, t, _ in hasil)

    if "--dasar" in sys.argv:
        DASAR.write_text(json.dumps(kunci, indent=1), encoding="utf-8")
        print(f"Angka dasar disimpan: {len(kunci)} tautan patah, di {DASAR.name}")
        raise SystemExit(0)

    if "--banding" in sys.argv:
        if not DASAR.exists():
            raise SystemExit("Angka dasar belum ada. Jalankan --dasar lebih dulu.")
        lama = set(json.loads(DASAR.read_text(encoding="utf-8")))
        baru = set(kunci)
        muncul = sorted(baru - lama)
        hilang = sorted(lama - baru)
        for k in hilang:
            print(f"  sembuh  {k}")
        for k in muncul:
            print(f"  PATAH   {k}")
        print(f"\n{len(hilang)} sembuh, {len(muncul)} patah baru.")
        # Yang penting BUKAN totalnya, melainkan apakah pemindahan menambah yang patah.
        raise SystemExit(1 if muncul else 0)

    for berkas, target, n in hasil:
        print(f"{berkas}:{n}  ->  {target}")
    print(f"\n{len(hasil)} tautan patah dari seluruh berkas .md di {AKAR.name}/")
    raise SystemExit(1 if hasil else 0)
