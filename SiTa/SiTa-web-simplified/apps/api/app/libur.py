"""Tanggal dalam periode yang tidak dipakai sidang: tanggal merah dan libur prodi.

Kenapa ini ada. Sampai 16 Agustus 2026 `bangun_input` menyerahkan **setiap hari kalender**
ke solver, dan jadwal yang keluar untuk periode 2526-1 yang sungguhan menempatkan 16
sidang pada hari Natal, 19 pada Sabtu, dan 17 pada Minggu. Akhir pekan sudah dibuang di
`penjadwalan.bangun_input`, karena bisa dihitung dari kalender.

Tanggal merah tidak bisa. FIF melewati 26 Desember dan 1 Januari pada periode yang sama,
dan tidak ada aturan kalender yang menghasilkan keduanya: 26 Desember cuti bersama, dan
prodi bisa saja meliburkan hari lain karena alasannya sendiri. Jadi daftarnya harus datang
dari admin.

BUKAN syarat keempat saat memulai periode. `periode.mulai` sudah menuntut tiga hal dalam
satu pesan dan menolak sampai ketiganya ada; menambah yang keempat berarti admin yang lupa
satu ditolak lagi, dan tanggal merah sering belum diketahui saat periode dibuka. Yang
dibutuhkan solver adalah daftar ini saat MENYUSUN, bukan saat membuka. Jadi bentuknya alat
tersendiri yang boleh dipanggil kapan saja sebelum menyusun jadwal, dan pesan konfirmasi
periode menyebutnya sebagai langkah berikutnya.

Penguraiannya memakai `nlu.ketersediaan.urai`, tanpa satu baris pengurai baru. Masalahnya
memang sama persis dengan ketersediaan dosen, hanya subjeknya prodi: "25 dan 26 Desember,
1 Januari" adalah kalimat yang sama bentuknya dengan yang 951 dosen tulis, dan pengurai itu
sudah dipakai pada mereka serta sudah memotong tanggal di luar periode.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import select

from .db import SessionLocal, init_db
from .models import Periode
from .nlu.ketersediaan import urai


def daftar(p: Periode) -> set[str]:
    """Tanggal tutup periode ini, ISO. Kosong bila belum diisi."""
    return {x.strip() for x in (p.tanggal_tutup or "").split(",") if x.strip()}


def _tgl_id(t: date) -> str:
    from .dosen_bot import tgl_id
    return tgl_id(t)


def tutup(teks: str, periode_id: int | None = None, aktor: str = "admin") -> str:
    """Tandai tanggal yang tidak dipakai sidang. Menambah, tidak menimpa.

    Menambah karena admin menyebutnya sepotong-sepotong sesudah tahu ("oh, tanggal 2 juga
    libur"), dan menimpa berarti sebutan kedua diam-diam membuka kembali yang pertama.
    Untuk membuka kembali ada `buka`.
    """
    init_db()
    with SessionLocal() as s:
        p = (s.get(Periode, periode_id) if periode_id
             else s.scalar(select(Periode).order_by(Periode.id.desc())))
        if not p:
            return "Belum ada periode. Mulai periodenya dulu."

        h = urai(teks, p.tanggal_mulai, p.tanggal_selesai, polaritas_bawaan=False)
        if not h.tertangani or not h.entri:
            return ("Saya tidak menemukan tanggal di kalimat itu.\n\n"
                    "Contoh: \"tutup 25 dan 26 Desember, 1 Januari\".\n"
                    f"Tanggalnya harus di dalam periode {_tgl_id(p.tanggal_mulai)} "
                    f"sampai {_tgl_id(p.tanggal_selesai)}.")

        # Sesi diabaikan: satu HARI ditutup seluruhnya. Tanggal merah tidak setengah hari,
        # dan menutup sebagian hari sudah punya jalannya sendiri lewat ketersediaan dosen.
        baru = {t.isoformat() for t, _, bisa in h.entri if not bisa}
        if not baru:
            return ("Kalimat itu terbaca sebagai tanggal yang BISA dipakai, bukan yang "
                    "ditutup. Coba sebutkan dengan kata \"tutup\" atau \"libur\".")

        lama = daftar(p)
        p.tanggal_tutup = ",".join(sorted(lama | baru))
        s.commit()
        tambah = sorted(baru - lama)
        semua = sorted(lama | baru)

    kerja = [t for t in semua if date.fromisoformat(t).weekday() < 5]
    baris = [f"{len(tambah)} tanggal ditutup." if tambah
             else "Tidak ada yang baru, tanggal itu sudah tertutup."]
    baris.append("")
    baris.append("Tanggal tutup periode ini:")
    baris += [f"  {_tgl_id(date.fromisoformat(t))}" for t in semua]
    if len(kerja) < len(semua):
        # Disebut karena admin yang menyebutkan Sabtu akan mengira alat ini tidak bekerja.
        baris.append("")
        baris.append(f"{len(semua) - len(kerja)} di antaranya akhir pekan, yang memang "
                     "sudah tidak pernah dipakai sidang.")
    return "\n".join(baris)


def buka(teks: str, periode_id: int | None = None, aktor: str = "admin") -> str:
    """Batalkan penutupan. Ada karena admin salah ketik tanggal, dan tanpa ini satu-satunya
    jalan adalah mengulang seluruh periode."""
    init_db()
    with SessionLocal() as s:
        p = (s.get(Periode, periode_id) if periode_id
             else s.scalar(select(Periode).order_by(Periode.id.desc())))
        if not p:
            return "Belum ada periode."
        h = urai(teks, p.tanggal_mulai, p.tanggal_selesai, polaritas_bawaan=False)
        if not h.tertangani or not h.entri:
            return "Saya tidak menemukan tanggal di kalimat itu."
        lepas = {t.isoformat() for t, _, _ in h.entri}
        lama = daftar(p)
        if not (lama & lepas):
            return "Tanggal itu memang tidak sedang ditutup."
        sisa = sorted(lama - lepas)
        p.tanggal_tutup = ",".join(sisa) or None
        s.commit()
    if not sisa:
        return "Dibuka kembali. Sekarang tidak ada tanggal tutup di periode ini."
    return ("Dibuka kembali. Tanggal tutup yang tersisa:\n"
            + "\n".join(f"  {_tgl_id(date.fromisoformat(t))}" for t in sisa))


if __name__ == "__main__":
    from .db import init_db as _i, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('libur')}")
    _i()
    with SessionLocal() as s:
        s.query(Periode).delete()
        p = Periode(nama="uji", tanggal_mulai=date(2025, 12, 22),
                    tanggal_selesai=date(2026, 1, 9))
        s.add(p)
        s.commit()
        pid = p.id

    h = tutup("tutup 25 dan 26 Desember", pid)
    assert "2 tanggal" in h, h
    # Menambah, tidak menimpa. Ini yang paling mudah salah dan paling sunyi kalau salah.
    h = tutup("1 Januari juga libur", pid)
    assert "1 tanggal" in h, h
    with SessionLocal() as s:
        p = s.get(Periode, pid)
        assert daftar(p) == {"2025-12-25", "2025-12-26", "2026-01-01"}, p.tanggal_tutup

    h = tutup("tutup 25 Desember", pid)
    assert "sudah tertutup" in h, h
    h = buka("26 Desember", pid)
    assert "2025-12-26" not in h and "25 Desember" in h, h
    with SessionLocal() as s:
        assert daftar(s.get(Periode, pid)) == {"2025-12-25", "2026-01-01"}

    # Tanggal di luar periode dibuang pengurai, bukan disimpan diam-diam
    h = tutup("tutup 5 Maret", pid)
    assert "tidak menemukan tanggal" in h, h

    # Dan yang menentukan: solver benar-benar tidak menerima tanggal itu
    from .penjadwalan import bangun_input
    with SessionLocal() as s:
        t = bangun_input(s.get(Periode, pid), s)["periode"]["tanggal"]
    assert "2025-12-25" not in t and "2026-01-01" not in t, t
    assert "2025-12-26" in t, "yang dibuka kembali harus kembali dipakai"
    print(f"OK, tutup dan buka jalan, dan solver menerima {len(t)} hari tanpa yang ditutup")
