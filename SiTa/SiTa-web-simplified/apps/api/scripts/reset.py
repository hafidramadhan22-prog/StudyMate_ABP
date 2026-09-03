"""
Kembalikan sistem ke keadaan awal, untuk menguji seluruh alur dari nol.

Menghapus basis data itu mudah. Yang tidak mudah adalah tahu APA yang hilang, karena
tidak semuanya bisa dibuat ulang:

  Bisa diimpor ulang    dosen, ruang, mahasiswa, calon penguji — semuanya dari sheet
  Bisa diimpor ulang    riwayat plotting, dari berkas Excel-nya
  TIDAK bisa            tautan akun Telegram dosen. Menautkan ulang berarti tiap dosen
                        menekan Start lagi dan memasukkan kode dari emailnya
  TIDAK bisa            ketersediaan yang dosen ketik sendiri lewat bot
  TIDAK bisa            jawaban Terima dan kendala yang sudah masuk

Karena itu basis datanya tidak dihapus melainkan DIPINDAHKAN, dengan stempel waktu. Salah
tekan bisa dibatalkan dengan menamainya kembali. Menghapus sesuatu yang tidak bisa dibuat
ulang tidak boleh semudah salah ketik satu perintah.

  python -m scripts.reset                 lihat apa yang akan hilang, tanpa mengubah apa pun
  python -m scripts.reset --ya            kerjakan
  python -m scripts.reset --ya --tautan   kerjakan, tapi tautan Telegram dosen dipertahankan

Yang TIDAK disentuh berkas ini, dan memang harus dikerjakan sendiri, disebutkan di akhir
laporannya.
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402

from app.config import DATABASE_URL, REPO_ROOT  # noqa: E402


def _berkas_db() -> Path | None:
    """Path basis data SQLite yang sedang dipakai, atau None kalau bukan SQLite."""
    if not DATABASE_URL.startswith("sqlite"):
        return None
    return Path(DATABASE_URL.split("///", 1)[-1])


def ringkas() -> list[str]:
    """Apa yang ada di dalamnya sekarang. Dibaca sebelum memutuskan."""
    from app.db import SessionLocal
    from app.models import (Dosen, Jadwal, Ketersediaan, Mahasiswa, Periode,
                            Permintaan, ResponsJadwal, Riwayat)
    b = []
    with SessionLocal() as s:
        def n(model, *syarat):
            q = select(func.count()).select_from(model)
            for x in syarat:
                q = q.where(x)
            return s.scalar(q) or 0

        tertaut = n(Dosen, Dosen.telegram_id.is_not(None))
        b.append(f"- {n(Periode)} periode")
        b.append(f"- {n(Dosen)} dosen, {tertaut} di antaranya sudah menautkan Telegram")
        b.append(f"- {n(Mahasiswa)} mahasiswa")
        b.append(f"- {n(Ketersediaan)} baris ketersediaan "
                 f"({n(Ketersediaan, Ketersediaan.dikonfirmasi_at.is_not(None))} "
                 "sudah dikonfirmasi dosennya)")
        b.append(f"- {n(Jadwal)} sidang, {n(ResponsJadwal)} jawaban dosen atas jadwal")
        b.append(f"- {n(Permintaan)} permintaan khusus")
        b.append(f"- {n(Riwayat)} sidang riwayat hasil impor")
    return b


def main() -> None:
    ya = "--ya" in sys.argv
    simpan_tautan = "--tautan" in sys.argv

    db = _berkas_db()
    if db is None:
        raise SystemExit("Basis datanya bukan SQLite. Reset manual lewat alat basis "
                         "datanya sendiri.")

    print(f"Basis data: {db}")
    if not db.exists():
        print("Belum ada. Tidak ada yang perlu direset; jalankan botnya saja.")
        return

    print("\nIsinya sekarang:")
    for baris in ringkas():
        print(f"  {baris}")

    if not ya:
        print("\nBelum ada yang diubah. Untuk benar-benar mereset:")
        print("  python -m scripts.reset --ya")
        print("  python -m scripts.reset --ya --tautan   (tautan Telegram dipertahankan)")
        print("\nYang TIDAK bisa dibuat ulang: tautan akun Telegram dosen, ketersediaan "
              "yang mereka ketik sendiri, dan jawaban Terima atau kendala yang sudah "
              "masuk. Sisanya bisa diimpor ulang dari sheet.")
        return

    tautan = []
    if simpan_tautan:
        from app.db import SessionLocal
        from app.models import Dosen
        with SessionLocal() as s:
            tautan = [(d.kode, d.telegram_id) for d in s.scalars(
                select(Dosen).where(Dosen.telegram_id.is_not(None)))]
        print(f"\n{len(tautan)} tautan Telegram akan dipasang kembali sesudah reset.")

    # Lepaskan berkasnya SEBELUM dipindahkan. Membaca isinya di atas membuka koneksi
    # yang tetap dipegang kolam koneksi, dan Windows menolak menamai ulang berkas yang
    # masih terbuka. Di Linux ini akan lolos diam-diam lalu gagal di laptop orang lain.
    from app.db import engine, init_db
    engine.dispose()

    cap = datetime.now().strftime("%Y%m%d-%H%M%S")
    arsip = db.with_name(f"{db.stem}-sebelum-reset-{cap}.db")
    shutil.move(str(db), str(arsip))
    print(f"\nBasis data lama DIPINDAHKAN, bukan dihapus:\n  {arsip}")
    print("  Salah tekan bisa dibatalkan dengan menamainya kembali seperti semula.")

    init_db()
    print("Basis data baru dibuat, berisi 4 sesi bawaan dan tidak ada yang lain.")

    if tautan:
        from app.db import SessionLocal
        from app.models import Dosen
        with SessionLocal() as s:
            for kode, tid in tautan:
                s.merge(Dosen(kode=kode, nama=kode, telegram_id=tid, aktif=True))
            s.commit()
        print(f"{len(tautan)} tautan Telegram dipasang kembali. Nama dan JFA-nya "
              "menyusul saat impor pertama.")

    print("""
Berikutnya, dan ini TIDAK dikerjakan oleh perintah ini:

1. Hentikan kedua bot kalau sedang berjalan, lalu nyalakan lagi. Bot yang masih hidup
   memegang sesi percakapan dosen di memorinya.

2. Bersihkan riwayat percakapan bot admin, kalau mau benar-benar dari nol:
      hapus  %LOCALAPPDATA%\\hermes\\profiles\\admin\\sessions\\sessions.json
   Tanpa ini bot admin masih ingat percakapan lama dan bisa mengira datanya sudah
   diimpor. Berkasnya dibuat lagi sendiri saat gateway dinyalakan.

3. Isi ulang sheet dengan data buatan:
      python -m scripts.buat_dummy

4. Di Telegram, hapus chat lama dengan kedua bot supaya layarmu ikut bersih. Ini cuma
   tampilan; datanya sudah hilang dari langkah di atas.

5. Mulai dari awal:
      python -u -m app.bot_dosen        (terminal 1)
      hermes -p admin gateway run       (terminal 2)
   lalu ikuti DAFTAR-UJI.md dari A1.
""")


if __name__ == "__main__":
    main()
