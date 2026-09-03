"""
Anggap seluruh dosen sudah menekan Terima. Alat UJI, bukan alat admin.

Alur sungguhannya butuh tiap dosen menekan tombolnya sendiri di Telegram. Untuk menguji
tahap sesudahnya, ekspor SIPETA, itu berarti belasan akun Telegram yang tidak ada, dan
tanpa jalan pintas ini tahap terakhir tidak akan pernah teruji sampai periode sungguhan
berjalan.

SENGAJA BUKAN ALAT ADMIN, dan tidak akan pernah menjadi alat admin. Menyetel jawaban
dosen dari sisi admin berarti sistem bisa mengaku seseorang menyetujui sesuatu yang tidak
pernah ia lihat, dan seluruh rancangan ini bertumpu pada persetujuan yang benar-benar
diberikan orangnya. Karena itu ia hidup di scripts/, dijalankan dari terminal oleh orang
yang tahu persis apa yang sedang ia palsukan, dan mencatat dirinya di log audit sebagai
"uji" supaya jejaknya tidak bisa disalahartikan nanti.

Menolak jalan bila sudah ada jawaban dosen sungguhan yang masuk, kecuali dipaksa. Menimpa
jawaban orang dengan jawaban palsu adalah satu-satunya cara berkas ini bisa merusak
sesuatu yang nyata.

  python -m scripts.anggap_diterima          lihat apa yang akan berubah
  python -m scripts.anggap_diterima --ya     kerjakan
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import (AuditLog, Jadwal, Periode, Respons,  # noqa: E402
                        ResponsJadwal, StatusJadwal)


def main() -> None:
    ya = "--ya" in sys.argv
    paksa = "--paksa" in sys.argv
    init_db()

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            raise SystemExit("Belum ada periode.")
        jadwal = s.scalars(select(Jadwal).where(Jadwal.periode_id == p.id)).all()
        if not jadwal:
            raise SystemExit("Jadwal belum disusun.")

        ids = [j.id for j in jadwal]
        jawaban = s.scalars(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id.in_(ids))).all()
        asli = [r for r in jawaban if r.respons != Respons.menunggu]
        belum = [j for j in jadwal if j.status != StatusJadwal.diterima]

        print(f"Periode {p.nama}: {len(jadwal)} sidang, {len(jawaban)} baris jawaban.")
        print(f"  {len(belum)} sidang belum berstatus diterima")
        print(f"  {len(asli)} jawaban dosen sungguhan sudah masuk")

        if asli and not paksa:
            print("\nDitolak. Sudah ada jawaban dosen sungguhan, dan menimpanya dengan "
                  "jawaban palsu akan menghapus sesuatu yang benar-benar terjadi.")
            print("Bila memang disengaja: tambahkan --paksa.")
            return
        if not ya:
            print("\nBelum ada yang diubah. Untuk mengerjakannya:")
            print("  python -m scripts.anggap_diterima --ya")
            return

        for r in jawaban:
            r.respons = Respons.terima
            r.responded_at = datetime.now()
        for j in jadwal:
            j.status = StatusJadwal.diterima
        s.add(AuditLog(aktor="uji:anggap_diterima", aksi="jadwal_diterima_palsu",
                       entitas="periode", entitas_id=str(p.id),
                       detail={"sidang": len(jadwal), "jawaban": len(jawaban),
                               "menimpa_jawaban_asli": len(asli)}))
        s.commit()

    print(f"\n{len(jadwal)} sidang sekarang berstatus diterima.")
    print("Tercatat di log audit sebagai 'uji:anggap_diterima', bukan sebagai dosen.")
    print("Ekspor SIPETA sekarang akan jalan tanpa perlu dipaksa.")


if __name__ == "__main__":
    main()
