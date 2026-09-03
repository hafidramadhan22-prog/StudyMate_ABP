"""Siapa yang sudah menjawab, termasuk yang jawabannya kosong.

Ada tiga jawaban yang isinya nol dan artinya jauh dari nol:

    "bebas"      bisa dijadwalkan kapan saja
    "tidak ada"  tidak ada titipan LoA
    "tidak ada"  tidak ada permintaan khusus

Ketiganya tidak menghasilkan satu baris pun di `Ketersediaan` maupun `Permintaan`,
karena kedua tabel itu menyimpan HALANGAN, dan orang ini tidak punya halangan. Akibatnya
dulu ketiganya tidak bisa dibedakan dari dosen yang tidak pernah membuka pesannya sama
sekali, dan itu bedanya besar: yang satu sudah selesai, yang satu harus dikejar.

Iqbal melihat ketiga gejalanya sekaligus di demo 11 Agustus, dan mengira tiga bug
terpisah: bot dosen berbunyi "Belum ada", bot admin menghitungnya belum mengisi, dan
sheet ditulis kosong. Satu sebab, tiga pembaca.

Yang dipakai jejak audit, bukan tabel baru. Jejaknya memang sudah ditulis untuk "bebas"
sejak lama, dan pembacanya sudah ada di tiga tempat; yang belum ada cuma pembaca bersama
dan jejak yang sama untuk "tidak ada". Menambah tabel demi fakta yang sudah tercatat
hanya menambah satu tempat lagi yang bisa tidak sinkron.

DAN INI YANG MEMBUATNYA HARUS SATU TEMPAT: jejak audit tidak punya periode kecuali
disaring. Dari empat pembaca yang ada sebelum berkas ini, hanya `blast` yang menyaring.
Sesudah B1 membuat tiap periode baru punya barisnya sendiri, tiga pembaca lain akan
membaca "bebas" yang diucapkan semester lalu dan melaporkan dosen itu sudah menjawab
untuk periode yang belum dia lihat. Penyaringan itu sekarang ada di satu fungsi, bukan
di empat pemanggil yang masing-masing harus ingat.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select

from .models import AuditLog, JenisPermintaan, Periode

# Nama aksi per jenis pertanyaan. "bebas" memakai nama lamanya apa adanya: jejaknya sudah
# ada di basis data sungguhan, dan menggantinya akan menghapus jawaban orang.
AKSI = {
    "ketersediaan": "ketersediaan_bebas",
    JenisPermintaan.tunggu_loa: "permintaan_kosong_loa",
    JenisPermintaan.plot_khusus: "permintaan_kosong_khusus",
}


def _aksi(apa) -> str:
    return AKSI[apa] if apa in AKSI else str(apa)


def kosong(s, p: Periode, apa="ketersediaan") -> dict[str, datetime]:
    """Kode dosen yang menjawab "tidak ada halangan", beserta waktu menjawabnya."""
    return {a.aktor.split(":", 1)[-1]: a.at for a in s.scalars(
        select(AuditLog).where(AuditLog.aksi == _aksi(apa),
                               AuditLog.entitas_id == str(p.id)).order_by(AuditLog.id))}


def sudah_kosong(s, p: Periode, kode: str, apa="ketersediaan") -> bool:
    """Dosen ini menjawab "tidak ada" untuk pertanyaan itu di periode ini."""
    return bool(s.scalar(select(AuditLog).where(
        AuditLog.aksi == _aksi(apa), AuditLog.aktor == f"dosen:{kode}",
        AuditLog.entitas_id == str(p.id))))


def catat_kosong(s, p: Periode, kode: str, apa="ketersediaan", pesan: str = "") -> None:
    """Simpan "tidak ada" sebagai jawaban. Aman dipanggil dua kali."""
    if sudah_kosong(s, p, kode, apa):
        return
    s.add(AuditLog(aktor=f"dosen:{kode}", aksi=_aksi(apa), entitas="periode",
                   entitas_id=str(p.id), detail={"pesan": (pesan or "")[:200]}))


def hapus_kosong(s, p: Periode, kode: str, apa="ketersediaan") -> None:
    """Batalkan "tidak ada" karena dosennya baru saja menyebutkan sesuatu.

    Tanpa ini dosen tercatat "tidak ada permintaan" DAN punya permintaan pada saat yang
    sama, dan pembaca mana yang menang tergantung urutan kode. Persis keadaan yang
    pernah terjadi dengan "bebas": tercatat bisa kapan saja sambil menolak dua tanggal.
    """
    s.execute(delete(AuditLog).where(
        AuditLog.aksi == _aksi(apa), AuditLog.aktor == f"dosen:{kode}",
        AuditLog.entitas_id == str(p.id)))


if __name__ == "__main__":
    from datetime import date

    from .db import SessionLocal, init_db, pakai_db_uji
    from .models import Dosen, StatusPeriode

    print(f"basis data uji: {pakai_db_uji('jawaban')}")
    init_db()
    with SessionLocal() as s:
        for t in (AuditLog, Periode, Dosen):
            s.execute(delete(t))
        s.add(Dosen(kode="AAA", nama="A", aktif=True))
        lama = Periode(nama="lama", tanggal_mulai=date(2026, 1, 5),
                       tanggal_selesai=date(2026, 1, 9), status=StatusPeriode.final)
        baru = Periode(nama="baru", tanggal_mulai=date(2026, 8, 3),
                       tanggal_selesai=date(2026, 8, 7))
        s.add_all([lama, baru])
        s.commit()
        catat_kosong(s, lama, "AAA", pesan="bebas")
        s.commit()

        # Inti berkas ini. Jawaban periode lalu TIDAK boleh terbaca sebagai jawaban
        # periode ini, dan sebelum B1 kesalahan itu tidak kelihatan karena periodenya
        # cuma satu selamanya.
        assert sudah_kosong(s, lama, "AAA"), "jawaban periode lama harus tetap terbaca"
        assert not sudah_kosong(s, baru, "AAA"), \
            "'bebas' semester lalu tidak boleh dihitung sebagai jawaban periode ini"
        assert kosong(s, baru) == {}, kosong(s, baru)

        catat_kosong(s, baru, "AAA")
        catat_kosong(s, baru, "AAA")          # dipanggil dua kali harus aman
        s.commit()
        assert list(kosong(s, baru)) == ["AAA"], kosong(s, baru)

        # Tiap pertanyaan berdiri sendiri: "tidak ada permintaan khusus" bukan berarti
        # ketersediaannya sudah diisi.
        assert not sudah_kosong(s, baru, "AAA", JenisPermintaan.plot_khusus)
        catat_kosong(s, baru, "AAA", JenisPermintaan.plot_khusus, "tidak ada")
        s.commit()
        assert sudah_kosong(s, baru, "AAA", JenisPermintaan.plot_khusus)
        assert not sudah_kosong(s, baru, "AAA", JenisPermintaan.tunggu_loa)

        hapus_kosong(s, baru, "AAA", JenisPermintaan.plot_khusus)
        s.commit()
        assert not sudah_kosong(s, baru, "AAA", JenisPermintaan.plot_khusus)
        assert sudah_kosong(s, baru, "AAA"), "menghapus satu jenis tidak boleh kena lain"

    print("OK, jawaban kosong tercatat per periode dan per pertanyaan")
