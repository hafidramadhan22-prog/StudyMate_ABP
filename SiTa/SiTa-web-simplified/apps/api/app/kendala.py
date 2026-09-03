"""
Closing an objection without rescheduling (stage 6, the half the flow never had).

The flow document assumes an objection is either honoured, which means re-solving, or
left alone. Real use found a third case immediately: an objection that should never have
existed. A lecturer pressed the button by mistake and the stored reason was the literal
text "/jadwal".

The admin was stuck. Re-solving is the wrong instrument, because nothing about the
lecturer's availability changed — the solver would very likely return the same slot,
having churned every other sitting and re-sent messages to people who had already
accepted. And there was nothing else: no tool could take an objection off the table.

So the admin held a problem the system had no move for, and the bot said so honestly,
then suggested the lecturer press an Accept button that disappears the moment any answer
is stored. Correct diagnosis, impossible cure.

This closes it. The sitting returns to sent-and-waiting, not accepted: the admin
dismissing an objection is not the same as the lecturer agreeing, and the lecturer still
has to answer. They are told, because a button quietly reappearing with no explanation is
its own small confusion.
"""
from __future__ import annotations

from sqlalchemy import select

from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Jadwal, Mahasiswa, Periode, Respons,
                     ResponsJadwal, StatusJadwal)


def _sidang(s, j: Jadwal) -> str:
    m = s.get(Mahasiswa, j.mahasiswa_id)
    from .blast_jadwal import tgl_id
    return (f"{m.nama} ({m.nim}), {tgl_id(j.tanggal, False)} sesi {j.sesi}, "
            f"ruang {j.ruang}")


def daftar(periode_id: int | None = None) -> str:
    """Every open objection, with what the lecturer actually wrote."""
    init_db()
    with SessionLocal() as s:
        p = (s.get(Periode, periode_id) if periode_id
             else s.scalar(select(Periode).order_by(Periode.id.desc())))
        if not p:
            return "Belum ada periode."
        js = {j.id: j for j in s.scalars(select(Jadwal).where(
            Jadwal.periode_id == p.id, Jadwal.status == StatusJadwal.dispute))}
        if not js:
            return "Tidak ada kendala yang menunggu keputusan."
        b = [f"{len(js)} sidang berstatus ada kendala:", ""]
        for r in s.scalars(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id.in_(js), ResponsJadwal.respons == Respons.dispute)):
            d = s.get(Dosen, r.dosen_kode)
            b.append(f"- {r.dosen_kode} ({d.nama if d else '?'}) pada "
                     f"{_sidang(s, js[r.jadwal_id])}")
            b.append(f"  alasan: \"{(r.alasan or '').strip() or 'tidak disebutkan'}\"")
        # Tiga jalan, dan urutannya menentukan. Memindahkan satu sidang disebut lebih
        # dulu karena itu yang paling kecil akibatnya, dan karena selama ia tidak ada
        # admin memakai susun ulang untuk semua kasus: satu keberatan menggeser sidang
        # orang lain, dan dosen yang sudah menerima diminta menerima lagi.
        b += ["", "Tiga jalan, urut dari yang paling kecil akibatnya:",
              "1. Pindahkan sidang yang terkendala saja. Waktunya bisa saya carikan, "
              "dan sidang mahasiswa lain tidak ada yang bergeser.",
              "2. Selesaikan kendalanya tanpa mengubah jadwal, bila alasannya keliru "
              "atau tidak dapat dipenuhi.",
              "3. Susun ulang seluruh jadwalnya. Ini menggeser sidang orang lain juga, "
              "jadi hanya bila dua jalan di atas tidak cukup."]
        return "\n".join(b)


def selesaikan(nim: str, dosen_kode: str = "", catatan: str = "",
               kirim_pesan: bool = True, aktor: str = "admin") -> str:
    """Take an objection off the table without touching the schedule.

    `catatan` is passed on to the lecturer verbatim. It is the admin's reason, and the
    lecturer is owed one: their objection is being set aside by a person, not lost.
    """
    init_db()
    nim = "".join(c for c in (nim or "") if c.isdigit())
    if not nim:
        return "Sebutkan NIM mahasiswanya."
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                             Mahasiswa.nim == nim)) if p else None
        if not m:
            return f"NIM {nim} tidak ada di periode ini."
        j = s.scalar(select(Jadwal).where(Jadwal.mahasiswa_id == m.id))
        if not j:
            return f"{nim} belum punya jadwal."
        if j.status != StatusJadwal.dispute:
            return (f"Sidang {nim} tidak sedang berstatus ada kendala "
                    f"(sekarang '{j.status.value}'), jadi tidak ada yang perlu "
                    "diselesaikan.")

        q = select(ResponsJadwal).where(ResponsJadwal.jadwal_id == j.id,
                                        ResponsJadwal.respons == Respons.dispute)
        if dosen_kode:
            q = q.where(ResponsJadwal.dosen_kode == dosen_kode.strip().upper())
        rows = s.scalars(q).all()
        if not rows:
            return (f"Tidak ada kendala dari {dosen_kode} pada sidang {nim}." if dosen_kode
                    else f"Tidak ada kendala tercatat pada sidang {nim}.")

        diberi_tahu, gagal, arsip = [], [], []
        for r in rows:
            # Kalimat dosennya diarsipkan sebelum kolomnya dikosongkan. Kolom ini
            # satu-satunya salinan utuhnya — audit log saat dosen mengajukan hanya
            # menyimpan 200 karakter pertama — jadi tanpa ini alasan yang admin
            # kesampingkan tidak ada lagi di mana pun, dan tidak ada cara memeriksa
            # ulang keputusan itu enam minggu kemudian.
            if r.alasan:
                arsip.append({"dosen": r.dosen_kode, "alasan": r.alasan})
            r.respons = Respons.menunggu
            r.alasan = None
            r.responded_at = None
            diberi_tahu.append(r.dosen_kode)
        # Only once every objection on this sitting is cleared does the sitting itself
        # stop being in dispute. Two lecturers can object to one sitting, and dismissing
        # one of them does not settle the other.
        #
        # Flush first. The session is built with autoflush=False, so this query would
        # otherwise count the rows just cleared and report them as still standing. Third
        # time this exact trap has bitten in this codebase, and it never announces
        # itself: the query succeeds and answers about a moment that has passed.
        s.flush()
        sisa = s.scalars(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == j.id,
            ResponsJadwal.respons == Respons.dispute)).all()
        if not sisa:
            j.status = StatusJadwal.diblast
        s.add(AuditLog(aktor=aktor, aksi="kendala_diselesaikan", entitas="jadwal",
                       entitas_id=str(j.id),
                       detail={"nim": nim, "dosen": diberi_tahu, "catatan": catatan,
                               "kendala_asli": arsip or None}))
        s.commit()

        if kirim_pesan:
            from .blast import _kirim
            for kode in diberi_tahu:
                d = s.get(Dosen, kode)
                if not (d and d.telegram_id):
                    gagal.append(kode)
                    continue
                teks = ["Admin prodi sudah meninjau kendala yang Bapak/Ibu sampaikan "
                        "untuk sidang berikut, dan jadwalnya tetap seperti semula.", "",
                        _sidang(s, j), ""]
                if catatan.strip():
                    teks += [f"Catatan dari admin: {catatan.strip()}", ""]
                teks.append("Mohon dikonfirmasi kembali lewat tombol di bawah.")
                if not _kirim(d.telegram_id, "\n".join(teks),
                              tombol=[[("Terima", f"terima:{j.id}:{m.nim}"),
                                       ("Ada kendala", f"kendala:{j.id}:{m.nim}")]]):
                    gagal.append(kode)

        b = [f"Kendala pada sidang {m.nama} ({nim}) sudah diselesaikan tanpa mengubah "
             f"jadwalnya. Dosen yang terkait: {', '.join(diberi_tahu)}."]
        if sisa:
            b.append(f"Masih ada {len(sisa)} kendala lain pada sidang ini, jadi "
                     "statusnya belum berubah.")
        else:
            b.append("Statusnya kembali menjadi sudah dikirim dan menunggu jawaban "
                     "dosen, bukan langsung diterima.")
        if kirim_pesan:
            b.append(f"{len(diberi_tahu) - len(gagal)} dosen sudah diberi tahu."
                     + (f" {len(gagal)} gagal dihubungi: {', '.join(gagal)}."
                        if gagal else ""))
        return "\n".join(b)


if __name__ == "__main__":
    from datetime import date

    from .db import init_db as _init
    from .db import pakai_db_uji
    from .models import Peran, Ruang, StatusPeriode

    print(f"basis data uji: {pakai_db_uji('kendala')}")
    _init()
    with SessionLocal() as s:
        s.add_all([Dosen(kode="AAA", nama="Dosen A", aktif=True),
                   Dosen(kode="BBB", nama="Dosen B", aktif=True),
                   Ruang(nama="R1", aktif=True)])
        p = Periode(nama="Uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7), status=StatusPeriode.disetujui)
        s.add(p)
        s.commit()
        m = Mahasiswa(periode_id=p.id, nim="1301220001", nama="Mahasiswa Satu",
                      pemb1="BBB")
        s.add(m)
        s.commit()
        j = Jadwal(periode_id=p.id, mahasiswa_id=m.id, tanggal=date(2026, 8, 5), sesi=1,
                   ruang="R1", penguji1="AAA", penguji2="BBB",
                   status=StatusJadwal.dispute, versi=1)
        s.add(j)
        s.commit()
        s.add_all([
            ResponsJadwal(jadwal_id=j.id, dosen_kode="AAA", peran=Peran.penguji1,
                          respons=Respons.dispute, alasan="/jadwal"),
            ResponsJadwal(jadwal_id=j.id, dosen_kode="BBB", peran=Peran.pemb1,
                          respons=Respons.dispute, alasan="ada rapat"),
        ])
        s.commit()

    d = daftar()
    assert "/jadwal" in d and "ada rapat" in d, d
    print("OK, daftar kendala menampilkan alasan apa adanya")

    # Dismissing one lecturer must not settle the sitting: the other objection stands.
    r = selesaikan("1301220001", "AAA", catatan="salah pencet", kirim_pesan=False)
    assert "Masih ada 1 kendala lain" in r, r
    with SessionLocal() as s:
        assert s.scalar(select(Jadwal)).status == StatusJadwal.dispute
    print("OK, satu kendala selesai tidak membebaskan sidangnya")

    r = selesaikan("1301220001", "BBB", kirim_pesan=False)
    assert "menunggu jawaban dosen, bukan langsung diterima" in r, r
    with SessionLocal() as s:
        assert s.scalar(select(Jadwal)).status == StatusJadwal.diblast
        assert all(x.respons == Respons.menunggu and x.alasan is None
                   for x in s.scalars(select(ResponsJadwal)))
    print("OK, kendala terakhir selesai, sidang kembali menunggu jawaban")

    assert "tidak sedang berstatus ada kendala" in selesaikan("1301220001",
                                                              kirim_pesan=False)
    assert "Tidak ada kendala yang menunggu" in daftar()
    print("OK, memanggil dua kali ditolak dengan penjelasan")
