"""Cetak keadaan proyek terkini, untuk dijalankan hook SessionStart.

Kenapa ini ada. 19 Agustus 2026 Iqbal bilang *"aku mulai merasa kamu sudah gampang lupa,
dan ini mulai merusak workflow kita"*, dan sesudah diperiksa dia benar: memori asisten
terakhir ditulis 29 Juli, dan dua dari empat berkasnya sudah berubah jadi salah.

Tapi akar masalahnya bukan memorinya. Dokumen proyek ini mutakhir dan rapi; yang tidak ada
adalah mekanisme yang membuatnya **masuk ke konteks di awal sesi tanpa ada yang perlu ingat
membukanya**. Berkas ini mekanismenya.

Yang dicetak hanya yang berubah tiap hari: pekerjaan yang sedang berjalan, dan keputusan
terakhir. Sisanya sudah ada di CLAUDE.md yang memang selalu dimuat, dan mengulanginya di
sini cuma menghabiskan konteks.

Sengaja TIDAK memanggil `gcloud`: satu panggilan jaringan menambah beberapa detik ke tiap
sesi, dan status VM berubah jauh lebih jarang daripada frekuensi kita membuka sesi. Yang
dicetak perintahnya saja.
"""
from __future__ import annotations

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[3] / "docs"
BATAS = 45          # baris. Cukup untuk bagian SEKARANG, tidak cukup untuk membanjiri konteks


def _bagian_sekarang() -> list[str]:
    """Bagian '# 1. SEKARANG' dari daftar kerja, sampai judul '# 2.' berikutnya."""
    p = DOCS / "LANGKAH-BERIKUTNYA.md"
    if not p.exists():
        return [f"(tidak ketemu: {p.name}. Dokumen pindah? Lihat docs/README.md)"]
    baris = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    mulai = next((i for i, b in enumerate(baris) if b.startswith("# 1.")), None)
    if mulai is None:
        return ["(bagian '# 1. SEKARANG' tidak ketemu di LANGKAH-BERIKUTNYA.md)"]
    selesai = next((i for i in range(mulai + 1, len(baris)) if baris[i].startswith("# 2.")),
                   len(baris))
    isi = [b for b in baris[mulai:selesai] if b.strip()]
    return isi[:BATAS] + (["  ... (lanjutannya di docs/LANGKAH-BERIKUTNYA.md)"]
                          if len(isi) > BATAS else [])


def _changelog_terakhir() -> str:
    """Judul entri changelog paling baru. Entri ditambahkan di bawah, jadi ambil yang terakhir."""
    p = DOCS / "DEVELOPMENT_PLAN.md"
    if not p.exists():
        return "(DEVELOPMENT_PLAN.md tidak ketemu)"
    judul = re.findall(r"^### (v[\d.]+.*)$", p.read_text(encoding="utf-8", errors="ignore"),
                       re.M)
    return judul[-1] if judul else "(belum ada entri changelog)"


if __name__ == "__main__":
    print("=" * 72)
    print("KEADAAN SiTa. Dokumen di sita/docs/, mulai dari docs/README.md.")
    print("=" * 72)
    for b in _bagian_sekarang():
        print(b)
    print()
    print(f"Keputusan terakhir: {_changelog_terakhir()}")
    print()
    print("Bot hidup atau mati:  gcloud compute instances list")
    print("Cara nyalakan/matikan: README.md bagian 'Mematikan dan menghidupkan'")
    print("=" * 72)
