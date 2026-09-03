"""
A student pulls out after the schedule was already sent (TANYA-32).

Bu Lathifah, 4 August (53:00): they are rescheduled, or they continue next semester —
"kalau memang belum siap untuk apa dijadwalkan". Until now the only way to act on that
was to cancel the entire schedule, which threw away every acceptance from every lecturer
because one student was not ready.

Two paths, and the difference is only what happens to the student's record:

`mundur`   — out of this period. The sitting is removed and the student is marked
             unschedulable with the reason, so a later re-solve does not quietly bring
             them back.
`kembali`  — the reverse, for when it turns out they are ready after all.

What both must not skip is the people. Four lecturers were told to be in a room; a
sitting that disappears without a message is four people arriving for nothing. So the
default is to notify, and choosing not to is an explicit act.

The freed slot is left free. Re-solving to fill it would move sittings other people have
already accepted, to gain nothing but tidiness.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select

from . import teks as T
from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Jadwal, Mahasiswa, Periode, ResponsJadwal,
                     Sesi, StatusJadwal)

ALASAN_MUNDUR = "mundur/batal sidang"


def _pesan_batal(nama: str, m: Mahasiswa, j: Jadwal, jam: str, alasan: str) -> str:
    """Tell one lecturer the sitting is off. Says why, and says nothing is expected."""
    from .dosen_bot import _sapaan, tgl_id
    return (f"Mohon maaf mengganggu, {_sapaan(nama)}.\n\n"
            f"Sidang berikut DIBATALKAN dan tidak jadi dilaksanakan:\n\n"
            f"{m.nama} ({m.nim})\n"
            f"{tgl_id(j.tanggal)}, sesi {j.sesi} ({jam})\n"
            f"Ruang: {j.ruang}\n\n"
            f"Alasan: {alasan}\n\n"
            "Bapak/Ibu tidak perlu hadir pada waktu tersebut, dan tidak perlu membalas "
            "pesan ini. Mohon kalendernya diperbarui.\n\n"
            "Terima kasih atas pengertiannya.")


def mundur(nim: str, alasan: str = "", kirim_pesan: bool = True,
           konfirmasi: bool = False, aktor: str = "admin") -> str:
    """Take one student out of this period. Nothing changes unless konfirmasi is True."""
    init_db()
    nim = (nim or "").strip()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                             Mahasiswa.nim == nim))
        if not m:
            return f"NIM {nim} tidak ada di periode ini."
        if not alasan.strip():
            return ("Mohon disebutkan alasannya lebih dulu. Alasan itu yang saya "
                    "kirimkan ke dosen-dosennya dan yang tersimpan sebagai keterangan "
                    "kenapa mahasiswa ini tidak dijadwalkan.")

        j = s.scalar(select(Jadwal).where(Jadwal.mahasiswa_id == m.id))
        sesi_map = {n: (a, b) for n, a, b in s.execute(
            select(Sesi.nomor, Sesi.mulai, Sesi.selesai))}
        terlibat: list[tuple[Dosen, str]] = []
        if j:
            kode = {x for x in (m.pemb1, m.pemb2, j.penguji1, j.penguji2) if x}
            for d in s.scalars(select(Dosen).where(Dosen.kode.in_(kode))):
                terlibat.append((d, d.kode))

        if not konfirmasi:
            b = [f"Yang akan saya lakukan untuk {m.nim} ({m.nama}):", ""]
            if j:
                a, bb = sesi_map.get(j.sesi, (None, None))
                jam = f"{a:%H.%M}-{bb:%H.%M}" if a else ""
                b.append(f"- Sidangnya dibatalkan: {j.tanggal:%d-%m-%Y} sesi {j.sesi} "
                         f"({jam}), ruang {j.ruang}")
                b.append(f"- Slot dan ruang itu jadi kosong, dan TIDAK saya isi ulang "
                         "sendiri. Mengisi ulang berarti menyusun jadwal lagi dan "
                         "menggeser sidang orang lain yang sudah menerima.")
            else:
                b.append("- Mahasiswa ini belum punya jadwal, jadi tidak ada sidang "
                         "yang dibatalkan")
            b.append(f"- Statusnya jadi tidak dijadwalkan, alasannya: {alasan.strip()}")
            if terlibat and kirim_pesan:
                tak_terhubung = [k for d, k in terlibat if not d.telegram_id]
                b.append(f"- {len([1 for d, _ in terlibat if d.telegram_id])} dosen "
                         "diberi tahu lewat bot"
                         + (f", {len(tak_terhubung)} tidak terjangkau bot "
                            f"({T.daftar(tak_terhubung)}) dan harus Ibu hubungi sendiri"
                            if tak_terhubung else ""))
            elif terlibat:
                b.append(f"- {len(terlibat)} dosen TIDAK diberi tahu. Mereka sudah "
                         "menerima jadwal ini, jadi tanpa pemberitahuan mereka akan "
                         "datang untuk sidang yang tidak ada.")
            b.append("\nBila sudah benar, konfirmasikan.")
            return "\n".join(b)

        terkirim, gagal, tak_terhubung = 0, [], []
        if j and kirim_pesan:
            from .blast import _kirim
            a, bb = sesi_map.get(j.sesi, (None, None))
            jam = f"{a:%H.%M}-{bb:%H.%M}" if a else ""
            for d, kode in terlibat:
                if not d.telegram_id:
                    tak_terhubung.append(kode)
                    continue
                if _kirim(d.telegram_id, _pesan_batal(d.nama, m, j, jam, alasan.strip())):
                    terkirim += 1
                else:
                    gagal.append(kode)
        elif j:
            tak_terhubung = [k for _, k in terlibat]

        rinci = None
        if j:
            rinci = {"tanggal": j.tanggal.isoformat(), "sesi": j.sesi, "ruang": j.ruang,
                     "penguji1": j.penguji1, "penguji2": j.penguji2,
                     "status": j.status.value}
            # Removed rather than kept with a cancelled status. Every count, export and
            # blast in this system reads `jadwal` without asking about status, so a
            # cancelled row left in place would keep appearing as a real sitting in all
            # of them. The record of it lives here in the audit log and on the student.
            s.execute(delete(ResponsJadwal).where(ResponsJadwal.jadwal_id == j.id))
            s.execute(delete(Jadwal).where(Jadwal.id == j.id))

        m.layak_dijadwalkan = False
        m.alasan_tidak_layak = f"{ALASAN_MUNDUR}: {alasan.strip()}"
        s.add(AuditLog(aktor=aktor, aksi="mahasiswa_mundur", entitas="mahasiswa",
                       entitas_id=m.nim,
                       detail={"alasan": alasan.strip(), "sidang": rinci,
                               "diberi_tahu": terkirim}))
        s.commit()
        nama, ada_jadwal = m.nama, j is not None

    b = [f"{nim} ({nama}) tidak lagi dijadwalkan periode ini."]
    if ada_jadwal:
        b.append("Sidangnya dibatalkan dan slotnya kosong. Saya tidak mengisi ulang "
                 "slot itu, supaya sidang orang lain tidak ikut bergeser.")
        b.append(f"{terkirim} dosen sudah diberi tahu.")
    if gagal:
        b.append(f"{len(gagal)} gagal dikirimi: {T.daftar(gagal)}")
    if tak_terhubung:
        b.append(f"{len(tak_terhubung)} tidak terjangkau bot dan perlu Ibu hubungi "
                 f"sendiri: {T.daftar(tak_terhubung)}")
    b.append("\nBila nanti mahasiswanya jadi sidang lagi periode ini, kembalikan dulu "
             "statusnya lalu susun ulang jadwalnya.")
    return "\n".join(b)


def kembali(nim: str, aktor: str = "admin") -> str:
    """Undo a withdrawal. The sitting is not restored; the schedule has to be re-solved."""
    init_db()
    nim = (nim or "").strip()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                             Mahasiswa.nim == nim))
        if not m:
            return f"NIM {nim} tidak ada di periode ini."
        if m.layak_dijadwalkan:
            return f"{nim} memang sedang dijadwalkan, tidak ada yang perlu dikembalikan."
        if not (m.alasan_tidak_layak or "").startswith(ALASAN_MUNDUR):
            return (f"{nim} tidak dijadwalkan bukan karena mundur, melainkan: "
                    f"{m.alasan_tidak_layak}\n\n"
                    "Sebabnya perlu dibereskan dulu di sheet, lalu impor ulang.")
        m.layak_dijadwalkan = True
        m.alasan_tidak_layak = None
        s.add(AuditLog(aktor=aktor, aksi="mahasiswa_kembali", entitas="mahasiswa",
                       entitas_id=m.nim, detail={}))
        s.commit()
        nama = m.nama
    return (f"{nim} ({nama}) kembali dijadwalkan periode ini.\n\n"
            "Sidangnya belum ada. Susun ulang jadwalnya supaya beliau dapat slot, dan "
            "sidang yang tidak berubah tidak akan dikirimi ulang ke dosennya.")


if __name__ == "__main__":
    from datetime import date

    from .db import init_db as _init, pakai_db_uji
    from .models import Peran, Respons, Ruang
    print(f"basis data uji: {pakai_db_uji('pembatalan')}")
    _init()

    with SessionLocal() as s:
        s.add_all([Dosen(kode="AAA", nama="Prof A", aktif=True, telegram_id=1),
                   Dosen(kode="BBB", nama="Dr B", aktif=True),
                   Dosen(kode="CCC", nama="Dr C", aktif=True, telegram_id=3)])
        s.add(Ruang(nama="R1", aktif=True))
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7))
        s.add(p)
        s.commit()
        m = Mahasiswa(periode_id=p.id, nim="1301220001", nama="Mahasiswa Satu",
                      pemb1="AAA", pemb2="BBB", layak_dijadwalkan=True)
        s.add(m)
        s.commit()
        j = Jadwal(periode_id=p.id, mahasiswa_id=m.id, tanggal=date(2026, 8, 5), sesi=1,
                   ruang="R1", penguji1="CCC", penguji2="BBB",
                   status=StatusJadwal.diterima)
        s.add(j)
        s.commit()
        s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode="CCC", peran=Peran.penguji1,
                            respons=Respons.terima))
        s.commit()

    # Alasan wajib: kalimatnya yang dikirim ke dosen, jadi tidak boleh kosong.
    assert "alasannya lebih dulu" in mundur("1301220001", "")
    assert "tidak ada di periode ini" in mundur("9999", "belum siap")

    pratinjau = mundur("1301220001", "belum siap, lanjut semester depan")
    assert "Sidangnya dibatalkan" in pratinjau, pratinjau
    assert "TIDAK saya isi ulang" in pratinjau, "slot kosong tidak boleh diisi sendiri"
    assert "BBB" in pratinjau, "dosen tanpa telegram harus disebut"
    with SessionLocal() as s:
        assert s.scalar(select(Jadwal)) is not None, "pratinjau tidak boleh mengubah apa pun"

    hasil = mundur("1301220001", "belum siap, lanjut semester depan",
                   kirim_pesan=False, konfirmasi=True, aktor="uji")
    assert "tidak lagi dijadwalkan" in hasil, hasil
    with SessionLocal() as s:
        assert s.scalar(select(Jadwal)) is None, "sidangnya harus hilang"
        assert s.scalar(select(ResponsJadwal)) is None, "jawaban dosennya ikut hilang"
        mm = s.scalar(select(Mahasiswa))
        assert not mm.layak_dijadwalkan and ALASAN_MUNDUR in mm.alasan_tidak_layak
        # Jejaknya harus lengkap: tanpa ini tidak ada yang tahu sidang itu pernah ada.
        log = s.scalar(select(AuditLog).where(AuditLog.aksi == "mahasiswa_mundur"))
        assert log.detail["sidang"]["ruang"] == "R1", log.detail

    assert "bukan karena mundur" not in kembali("1301220001")
    with SessionLocal() as s:
        mm = s.scalar(select(Mahasiswa))
        assert mm.layak_dijadwalkan and mm.alasan_tidak_layak is None
    assert "memang sedang dijadwalkan" in kembali("1301220001")

    # Yang ditolak importir karena datanya salah tidak boleh dipulihkan lewat jalan ini.
    with SessionLocal() as s:
        mm = s.scalar(select(Mahasiswa))
        mm.layak_dijadwalkan = False
        mm.alasan_tidak_layak = "calon penguji sah cuma 1, minimal butuh 2"
        s.commit()
    assert "bukan karena mundur" in kembali("1301220001")
    print("OK, mahasiswa mundur: sidang hilang, dosen diberi tahu, jejaknya tersimpan")
