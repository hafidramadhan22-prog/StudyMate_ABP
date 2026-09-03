"""
Kirim berkas kalender ke dosen, SESUDAH jadwal difinalkan. Jawaban TANYA-12.

Sampai 23 Agustus 2026 berkas `.ics` keluar di detik dosen menekan Terima. Bu Lathifah
menolak itu dengan alasan yang jelas: *"kalau masih dalam rentang penjadwalan itu
perubahannya cepet banget"* (19 Agustus, 26:11). Dosen yang memasukkan acara lalu jamnya
berubah dua kali akan berhenti percaya pada berkasnya, dan yang paling mahal bukan
acaranya salah melainkan berkas berikutnya diabaikan.

Beliau menambahkan satu syarat yang belum ada di sistem: **validasi eksplisit "ini berkas
yang fix, sudah fix atau belum"** sebelum `.ics` boleh terbit.

GERBANGNYA `StatusJadwal.final` PER SIDANG, dan itu bukan keadaan baru. `ekspor.sipeta()`
sudah menandai tiap sidang yang masuk berkas SIPETA menjadi `final`, jadi "sudah
difinalkan" sudah punya jawaban di basis data. Memakai itu berarti:

    ekspor sebagian    yang belum diekspor ikut belum dikirim, tanpa aturan tambahan
    tidak ada bendera  tidak ada keadaan kedua yang bisa berselisih dengan yang pertama

`StatusPeriode.final` sengaja TIDAK dipakai. `ekspor.sipeta()` tidak menyetelnya, jadi
memakainya di sini berarti membaca sesuatu yang tidak pernah ditulis siapa pun.

DORONGAN MENUNGGU FINAL, TARIKAN TIDAK. Tombol "Kirim berkas kalender" milik dosen tetap
terbuka kapan saja, keputusan Iqbal 23 Agustus. Dosen yang sengaja meminta tahu apa yang
dia minta, dan UID yang tetap plus `SEQUENCE` yang naik membuat perubahan jam menimpa
acara lama alih-alih menggandakannya, yang sudah dibuktikan uji G9. Yang dicegah aturan
ini adalah berkas yang datang tanpa diminta ke orang yang belum tentu memerlukannya.
"""
from __future__ import annotations

from sqlalchemy import select

from . import teks as T
from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Jadwal, Periode, Respons, ResponsJadwal,
                     StatusJadwal)


def kirim(kirim_pesan: bool = False, aktor: str = "admin") -> str:
    """Kirim satu berkas kalender berisi seluruh sidang final tiap dosen.

    Tanpa `kirim_pesan` ia cuma melaporkan siapa akan menerima berapa sidang, mengikuti
    pola `blast_jadwal.kirim`: satu perbuatan yang menyentuh ratusan orang harus bisa
    dibaca dulu sebelum terjadi.
    """
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."

        # Hanya sidang FINAL, dan hanya peran yang dosennya sudah menerima. Dosen yang
        # belum menjawab tidak dikirimi berkas: berkasnya adalah konsekuensi persetujuan,
        # bukan pengganti persetujuan.
        rows = list(s.scalars(
            select(ResponsJadwal)
            .join(Jadwal, Jadwal.id == ResponsJadwal.jadwal_id)
            .where(Jadwal.periode_id == p.id,
                   Jadwal.status == StatusJadwal.final,
                   ResponsJadwal.respons == Respons.terima)))
        if not rows:
            belum = s.scalar(select(Jadwal).where(
                Jadwal.periode_id == p.id,
                Jadwal.status != StatusJadwal.final))
            if belum:
                return ("Belum ada sidang yang berstatus final, jadi berkas kalender "
                        "belum boleh dikirim.\n\n"
                        "Yang membuat sebuah sidang final adalah ekspor SIPETA. "
                        "Sebelum itu jamnya masih bisa berubah, dan berkas kalender "
                        "yang jamnya berubah membuat dosen berhenti mempercayainya.")
            return "Tidak ada sidang yang siap dikirimi berkas kalender."

        jad = {j.id: j for j in s.scalars(select(Jadwal).where(
            Jadwal.id.in_([r.jadwal_id for r in rows])))}
        per_dosen: dict[str, list] = {}
        for r in rows:
            per_dosen.setdefault(r.dosen_kode, []).append(r)

        dosen = {d.kode: d for d in s.scalars(select(Dosen).where(
            Dosen.kode.in_(list(per_dosen))))}
        tanpa_telegram = sorted(k for k in per_dosen
                                if not (dosen.get(k) and dosen[k].telegram_id))

        if not kirim_pesan:
            b = [f"{len(per_dosen)} dosen akan menerima berkas kalender, "
                 f"satu berkas berisi seluruh sidang finalnya.", ""]
            b += T.baris([f"{k}: {len(v)} sidang" for k, v in sorted(per_dosen.items())],
                         batas=15)
            if tanpa_telegram:
                # Disebut SEBELUM pengiriman, bukan sesudah. Dosen yang tidak tertaut
                # tidak akan menerima apa pun, dan admin perlu tahu itu selagi masih
                # bisa menghubungi mereka dengan cara lain.
                b += ["", f"{len(tanpa_telegram)} di antaranya belum menghubungkan "
                          "Telegram, jadi tidak akan menerima apa pun:"]
                b += T.baris(tanpa_telegram, batas=15)
            b += ["", "Belum ada yang dikirim. Minta saya kirim kalau sudah sesuai."]
            return "\n".join(b)

        from .dosen_bot import _kirim_ics_banyak
        masuk, gagal = 0, []
        for kode, r_dosen in sorted(per_dosen.items()):
            d = dosen.get(kode)
            if not d or not d.telegram_id:
                gagal.append(kode)
                continue
            n, _lewat = _kirim_ics_banyak(s, d, r_dosen, jad)
            if n:
                masuk += 1
            else:
                gagal.append(kode)

        s.add(AuditLog(aktor=aktor, aksi="blast_kalender", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"dosen": len(per_dosen), "masuk": masuk,
                               "gagal": gagal[:20]}))
        s.commit()

    b = [f"Berkas kalender terkirim ke {masuk} dari {len(per_dosen)} dosen."]
    if gagal:
        b += ["", f"{len(gagal)} tidak menerima, dan sebabnya perlu dicek satu per "
                  "satu, biasanya belum menghubungkan Telegram:"]
        b += T.baris(sorted(gagal), batas=15)
    return "\n".join(b)


def _uji() -> None:
    from datetime import date, time

    from .db import init_db as _init, pakai_db_uji
    from .models import (Mahasiswa, Peran, Ruang, Sesi, StatusPeriode)

    print(f"basis data uji: {pakai_db_uji('blast_kalender')}")
    _init()
    with SessionLocal() as s:
        s.add(Dosen(kode="KAL", nama="Dosen Kalender", aktif=True, telegram_id=880001))
        s.add(Ruang(nama="R1", aktif=True))
        p = Periode(nama="Uji Kalender", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7), status=StatusPeriode.disetujui)
        s.add(p)
        s.commit()
        pid = p.id
        ids = []
        for i in (1, 2, 3):
            m = Mahasiswa(periode_id=pid, nim=f"88800{i}", nama=f"Mhs {i}",
                          layak_dijadwalkan=True)
            s.add(m)
            s.commit()
            j = Jadwal(periode_id=pid, mahasiswa_id=m.id, tanggal=date(2026, 8, 3 + i % 3),
                       sesi=1, ruang="R1", penguji1="KAL", penguji2="KAL",
                       status=StatusJadwal.diterima, versi=1)
            s.add(j)
            s.commit()
            s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode="KAL", peran=Peran.penguji1,
                                respons=Respons.terima))
            ids.append(j.id)
        s.commit()

    # Belum final: harus DITOLAK, dan penolakannya menyebut sebabnya.
    pesan = kirim(kirim_pesan=False)
    assert "belum boleh dikirim" in pesan and "ekspor SIPETA" in pesan, pesan
    print("OK, sebelum final berkas kalender ditolak dan sebabnya disebut")

    with SessionLocal() as s:
        for jid in ids:
            s.get(Jadwal, jid).status = StatusJadwal.final
        s.commit()

    pesan = kirim(kirim_pesan=False)
    assert "1 dosen akan menerima" in pesan and "KAL: 3 sidang" in pesan, pesan
    assert "Belum ada yang dikirim" in pesan, pesan
    print("OK, sesudah final ia melaporkan siapa menerima berapa, tanpa mengirim")

    # Pengirimannya ditiru. Yang dibuktikan: SATU berkas, berisi TIGA acara.
    from . import blast as _blast
    terkirim: list[tuple[str, str]] = []
    asli = _blast.kirim_berkas
    _blast.kirim_berkas = lambda cid, nama, isi, keterangan="": (
        terkirim.append((nama, isi)), True)[1]
    try:
        pesan = kirim(kirim_pesan=True, aktor="uji")
    finally:
        _blast.kirim_berkas = asli
    assert "terkirim ke 1 dari 1 dosen" in pesan, pesan
    assert len(terkirim) == 1, f"harus SATU berkas, bukan {len(terkirim)}"
    nama, isi = terkirim[0]
    assert nama == "jadwal-sidang-KAL.ics", nama
    assert isi.count("BEGIN:VEVENT") == 3, isi.count("BEGIN:VEVENT")
    print("OK, satu dosen menerima SATU berkas berisi tiga acara, bukan tiga berkas")

    # Dosen tanpa Telegram disebut sebelum pengiriman, bukan hilang diam-diam.
    with SessionLocal() as s:
        s.get(Dosen, "KAL").telegram_id = None
        s.commit()
    pesan = kirim(kirim_pesan=False)
    assert "belum menghubungkan Telegram" in pesan and "KAL" in pesan, pesan
    print("OK, dosen yang belum tertaut disebut sebelum pengiriman dimulai")

    print("\nSEMUA LULUS")


if __name__ == "__main__":
    _uji()
