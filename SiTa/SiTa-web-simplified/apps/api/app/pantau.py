"""
What the bot should tell the ADMIN without being asked (TANYA-22).

Bu Lathifah, 4 August (46:38): allowed, as long as it does not look like spamming the
lecturers. So everything here is addressed to the admin, and nothing here ever sends a
message to a lecturer. Whether lecturers hear anything stays the admin's decision.

The value of this file is not the delivery, it is the JUDGEMENT: deciding which of the
dozen things the database knows is worth interrupting someone for. A report that lists
everything is a report nobody reads, and then the one line that mattered is lost with the
rest. So each item has to earn its place by naming something the admin can act on today,
and items are ordered by how soon acting is too late.

Delivery is deliberately not built here. There is no scheduler in this system yet, and
inventing one on a laptop that gets closed at night would be a reminder service that
silently stops. The admin bot calls this, and when the system moves to GCP a scheduled
call is one line of infrastructure rather than a daemon we maintain.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select

from . import teks as T
from .db import SessionLocal, init_db
from .models import (Dosen, Jadwal, Mahasiswa, Periode, Respons, ResponsJadwal,
                     StatusJadwal, StatusPeriode)

# How close the deadline has to be before its own line is worth showing.
DEKAT_HARI = 3


def _hitung(s, p: Periode) -> list[tuple[int, str]]:
    """(urgency, sentence) for everything worth telling the admin. Lower is sooner."""
    from .blast import _belum_jawab, _sudah_jawab

    keluar: list[tuple[int, str]] = []
    hari_ini = date.today()

    # 1. The deadline, and what is still missing when it arrives.
    if p.batas_ketersediaan and p.status == StatusPeriode.kumpul_ketersediaan:
        sisa = (p.batas_ketersediaan - hari_ini).days
        sudah = _sudah_jawab(s, p)
        aktif = s.scalars(select(Dosen).where(Dosen.aktif.is_(True))).all()
        belum = [d for d in aktif if d.kode not in sudah]
        if belum and sisa < 0:
            keluar.append((0, f"Batas pengisian ketersediaan sudah lewat "
                              f"{-sisa} hari lalu, dan {len(belum)} dosen belum "
                              "menjawab. Sekarang mereka dikejar satu per satu; "
                              "minta saya mengekspor daftarnya beserta kontaknya."))
        elif belum and sisa <= DEKAT_HARI:
            kapan = "hari ini" if sisa == 0 else f"{sisa} hari lagi"
            keluar.append((1, f"Batas pengisian ketersediaan {kapan}, dan "
                              f"{len(belum)} dosen belum menjawab."))

    # 2. Lecturers whose own supervisees cannot fit in what they left open (C5). Named
    # here because it is invisible until the solver fails, and by then it looks like a
    # solver problem rather than something one message could have fixed.
    if p.status == StatusPeriode.kumpul_ketersediaan:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solver"))
        from penjadwal.solver import kekurangan_ketersediaan

        from .penjadwalan import bangun_input
        kurang = kekurangan_ketersediaan(bangun_input(p, s))
        if kurang:
            keluar.append((2, f"{len(kurang)} dosen ketersediaannya tidak cukup untuk "
                              f"mahasiswa bimbingannya sendiri ({T.daftar(list(kurang))}). "
                              "Jadwalnya tidak akan ketemu sebelum mereka membuka sesi "
                              "lagi."))

    # 3. Work that has stopped between two of the admin's own steps. Each of these is a
    # schedule sitting still because nobody pressed the next button, which is exactly
    # what an unprompted reminder is for.
    n = {st: (s.scalar(select(func.count()).select_from(Jadwal).where(
        Jadwal.periode_id == p.id, Jadwal.status == st)) or 0) for st in StatusJadwal}
    if n[StatusJadwal.menunggu_approval]:
        keluar.append((3, f"{n[StatusJadwal.menunggu_approval]} sidang menunggu "
                          "persetujuan Ibu. Tanpa itu tidak ada yang dikirim ke dosen."))
    if n[StatusJadwal.disetujui]:
        keluar.append((3, f"{n[StatusJadwal.disetujui]} sidang sudah disetujui tapi "
                          "belum dikirim ke dosennya."))
    if n[StatusJadwal.dispute]:
        keluar.append((2, f"{n[StatusJadwal.dispute]} sidang punya kendala yang belum "
                          "diselesaikan. Selama masih ada, jadwalnya belum bisa "
                          "diekspor ke SIPETA."))

    # 4. Lecturers who were sent a schedule and have not answered at all. Quietly the
    # most common way a period stalls: nothing is wrong, everyone is just waiting.
    if n[StatusJadwal.diblast]:
        diam = s.scalar(select(func.count(func.distinct(ResponsJadwal.dosen_kode)))
                        .where(ResponsJadwal.respons == Respons.menunggu)) or 0
        if diam:
            keluar.append((4, f"{diam} dosen belum menjawab jadwal yang sudah dikirim "
                              "ke mereka."))

    # 5. Everything settled and the last step not taken.
    if (n[StatusJadwal.diterima] and not n[StatusJadwal.dispute]
            and not n[StatusJadwal.menunggu_approval] and not n[StatusJadwal.disetujui]):
        keluar.append((1, f"Seluruh {n[StatusJadwal.diterima]} sidang sudah diterima "
                          "dosennya dan tidak ada kendala tersisa. Jadwalnya siap "
                          "diekspor ke format SIPETA."))
    return keluar


def perlu_diingatkan(aktor: str = "admin") -> str:
    """One message for the admin, or a plain "nothing to report"."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return ("Belum ada periode sidang sama sekali. Kirimkan link Google Sheet, "
                    "rentang tanggal sidang, dan batas pengisian ketersediaan untuk "
                    "memulai.")
        item = sorted(_hitung(s, p), key=lambda x: x[0])
        siap = s.scalar(select(func.count()).select_from(Mahasiswa).where(
            Mahasiswa.periode_id == p.id,
            Mahasiswa.layak_dijadwalkan.is_(True))) or 0

    if not item:
        return (f"Tidak ada yang perlu saya ingatkan. Periode {p.nama} berstatus "
                f"'{p.status.value}', {siap} mahasiswa siap dijadwalkan.")
    b = [f"Periode {p.nama}, yang perlu Ibu ketahui:", ""]
    b += [f"- {teks}" for _, teks in item]
    return "\n".join(b)


if __name__ == "__main__":
    from datetime import timedelta

    from sqlalchemy import delete

    from .db import init_db as _init, pakai_db_uji
    from .models import Peran, Ruang
    print(f"basis data uji: {pakai_db_uji('pantau')}")
    _init()

    assert "Belum ada periode" in perlu_diingatkan()

    with SessionLocal() as s:
        for t in (ResponsJadwal, Jadwal, Mahasiswa, Periode, Ruang, Dosen):
            s.execute(delete(t))
        s.add_all([Dosen(kode="AAA", nama="A", aktif=True, telegram_id=1, jfa="Lektor"),
                   Dosen(kode="BBB", nama="B", aktif=True, telegram_id=2, jfa="Lektor"),
                   Dosen(kode="CCC", nama="C", aktif=True, jfa="Lektor")])
        s.add(Ruang(nama="R1", aktif=True))
        p = Periode(nama="uji", tanggal_mulai=date.today() + timedelta(days=30),
                    tanggal_selesai=date.today() + timedelta(days=34),
                    batas_ketersediaan=date.today() + timedelta(days=2),
                    status=StatusPeriode.kumpul_ketersediaan)
        s.add(p)
        s.commit()
        pid = p.id

    # Batas dua hari lagi dan belum ada yang menjawab: itu yang paling perlu disebut.
    pesan = perlu_diingatkan()
    assert "2 hari lagi" in pesan and "3 dosen belum menjawab" in pesan, pesan

    # Batas terlewat: kalimatnya berubah, dan mengarahkan ke daftar kejar.
    with SessionLocal() as s:
        s.get(Periode, pid).batas_ketersediaan = date.today() - timedelta(days=1)
        s.commit()
    pesan = perlu_diingatkan()
    assert "sudah lewat 1 hari" in pesan and "mengekspor daftarnya" in pesan, pesan

    # Jadwal menunggu persetujuan, dan satu sidang masih berkendala.
    with SessionLocal() as s:
        p = s.get(Periode, pid)
        p.status = StatusPeriode.dijadwalkan
        m = Mahasiswa(periode_id=pid, nim="1301220001", nama="M1", pemb1="AAA",
                      layak_dijadwalkan=True)
        s.add(m)
        s.commit()
        s.add_all([
            Jadwal(periode_id=pid, mahasiswa_id=m.id, tanggal=p.tanggal_mulai, sesi=1,
                   ruang="R1", penguji1="BBB", penguji2="CCC",
                   status=StatusJadwal.menunggu_approval),
            Jadwal(periode_id=pid, mahasiswa_id=m.id, tanggal=p.tanggal_mulai, sesi=2,
                   ruang="R1", penguji1="BBB", penguji2="CCC",
                   status=StatusJadwal.dispute)])
        s.commit()
    pesan = perlu_diingatkan()
    assert "menunggu persetujuan" in pesan and "kendala yang belum" in pesan, pesan
    # Yang paling mendesak harus di atas: kendala mengunci ekspor, persetujuan tidak.
    assert pesan.index("kendala yang belum") < pesan.index("menunggu persetujuan"), pesan

    # Semua beres: yang tersisa cuma satu langkah terakhir.
    with SessionLocal() as s:
        for j in s.scalars(select(Jadwal)):
            j.status = StatusJadwal.diterima
        s.commit()
    pesan = perlu_diingatkan()
    assert "siap diekspor ke format SIPETA" in pesan, pesan
    assert "menunggu persetujuan" not in pesan, pesan
    print("OK, pengingat admin menyebut yang bisa ditindaklanjuti, terurut kemendesakan")
