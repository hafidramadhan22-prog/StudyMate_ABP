"""
Satu tempat yang memutuskan status sebuah sidang setelah jawaban dosen berubah.

Ada karena tiga jalur menghitung sendiri-sendiri dan salah dengan cara yang sama:
`dosen_bot._selesaikan_jadwal`, `pengganti.ganti`, dan `pindah.pindah`. Ketiganya
menulis status TANPA membaca status yang sedang berlaku, dan itu menghapus dua
keadaan yang tidak boleh hilang.

DUA ATURAN YANG DIJAGA DI SINI, keduanya ditemukan lewat audit 10 Agustus.

1. Dispute bertahan selama masih ADA yang keberatan.

   Sebelumnya: penguji A mengajukan kendala, lalu penguji B menekan Terima. Jalur
   Terima menulis `diblast` karena masih ada peran yang belum menjawab — dan
   keberatan A ikut terhapus dari status sidang, padahal barisnya masih berbunyi
   dispute.

   Akibatnya sidang itu terjebak, dan dua alat admin saling bertentangan:
   `kendala.daftar` menyaring lewat Jadwal.status jadi kendala A lenyap dari daftar,
   `kendala.selesaikan` menolak karena statusnya bukan dispute, tombol Batalkan
   kendala tidak muncul sehingga A pun tidak bisa menariknya, dan `penjadwalan`
   menolak menyusun ulang karena tidak melihat dispute. Sementara `blast_jadwal.status`
   membaca ResponsJadwal langsung dan TETAP melaporkan kendala A. Satu-satunya jalan
   keluar tinggal membatalkan seluruh jadwal.

2. Final tidak pernah diturunkan oleh jawaban dosen.

   `final` berarti berkasnya sudah masuk ekspor SIPETA. Menurunkannya lewat jalur
   jawaban membuat basis data dan berkas yang sudah diunggah berbeda tanpa satu pun
   penanda. Yang boleh mengubah sidang final hanya tindakan admin yang sadar, dan
   tindakan itu punya peringatannya sendiri.

Perhatikan apa yang TIDAK diputuskan di sini: perpindahan waktu dan pergantian orang.
Itu urusan pemanggilnya. Modul ini hanya menjawab satu pertanyaan — mengingat jawaban
yang sekarang tersimpan, sidang ini seharusnya berstatus apa.
"""
from __future__ import annotations

from sqlalchemy import func, select

from .models import Jadwal, Respons, ResponsJadwal, StatusJadwal

# Status yang jalur jawaban dosen boleh sentuh. Selain ini dibiarkan apa adanya:
# draft dan menunggu_approval belum pernah sampai ke dosen, disetujui sedang menunggu
# blast, dan final sudah diekspor.
BOLEH_DIUBAH = (StatusJadwal.diblast, StatusJadwal.diterima, StatusJadwal.dispute)


def _hitung(s, jadwal_id: int) -> tuple[int, int]:
    """(berapa yang belum menerima, berapa yang keberatan) pada satu sidang.

    Satu query, bukan dua, dan HARUS dipanggil setelah pemanggil melakukan flush:
    sesi dibuat dengan autoflush=False, jadi jawaban yang baru saja ditulis masih di
    memori dan tidak akan terlihat di sini. Jebakan yang sudah menggigit empat kali
    di repo ini, dan tidak pernah mengumumkan diri — querynya berhasil, jawabannya
    tentang keadaan yang sudah lewat.
    """
    belum = s.scalar(select(func.count()).select_from(ResponsJadwal).where(
        ResponsJadwal.jadwal_id == jadwal_id,
        ResponsJadwal.respons != Respons.terima)) or 0
    dispute = s.scalar(select(func.count()).select_from(ResponsJadwal).where(
        ResponsJadwal.jadwal_id == jadwal_id,
        ResponsJadwal.respons == Respons.dispute)) or 0
    return belum, dispute


def status_setelah_jawaban(s, j: Jadwal) -> StatusJadwal:
    """Status yang seharusnya dipegang sidang ini, mengingat jawaban yang tersimpan.

    Tidak menulis apa pun. Pemanggil yang menugaskan hasilnya, supaya jalur yang juga
    mengubah hal lain tetap memegang kendali atas urutannya.
    """
    s.flush()
    if j.status not in BOLEH_DIUBAH:
        return j.status                       # final, draft, disetujui: bukan urusan sini
    belum, dispute = _hitung(s, j.id)
    if dispute:
        return StatusJadwal.dispute           # aturan 1
    return StatusJadwal.diterima if belum == 0 else StatusJadwal.diblast


def perbarui(s, j: Jadwal) -> StatusJadwal:
    """Hitung lalu tugaskan. Bentuk yang dipakai ketiga jalur pemanggil."""
    if j is None:
        return None
    j.status = status_setelah_jawaban(s, j)
    return j.status


if __name__ == "__main__":
    from datetime import date

    from sqlalchemy import delete

    from .db import SessionLocal, init_db, pakai_db_uji
    from .models import Dosen, Mahasiswa, Peran, Periode, Ruang
    print(f"basis data uji: {pakai_db_uji('status_jadwal')}")
    init_db()

    def siapkan(status: StatusJadwal, jawaban: list[tuple[str, Respons]]):
        with SessionLocal() as s:
            for t in (ResponsJadwal, Jadwal, Mahasiswa, Periode, Ruang, Dosen):
                s.execute(delete(t))
            p = Periode(nama="uji", tanggal_mulai=date(2026, 9, 1),
                        tanggal_selesai=date(2026, 9, 30))
            s.add(p)
            s.add(Ruang(nama="R1"))
            for k in ("AAA", "BBB", "CCC"):
                s.add(Dosen(kode=k, nama=k, jfa="Lektor", aktif=True))
            s.flush()
            m = Mahasiswa(periode_id=p.id, nim="1301229001", nama="M", pemb1="AAA",
                          layak_dijadwalkan=True)
            s.add(m)
            s.flush()
            j = Jadwal(periode_id=p.id, mahasiswa_id=m.id, tanggal=date(2026, 9, 1),
                       sesi=1, ruang="R1", penguji1="BBB", penguji2="CCC", status=status)
            s.add(j)
            s.flush()
            for kode, resp in jawaban:
                s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode=kode,
                                    peran=Peran.penguji1, respons=resp))
            s.commit()
            return j.id

    def status_kini(jid):
        with SessionLocal() as s:
            return status_setelah_jawaban(s, s.get(Jadwal, jid))

    # C1, yang menjadi alasan modul ini ada: B menerima sementara A keberatan.
    jid = siapkan(StatusJadwal.dispute, [("BBB", Respons.dispute),
                                         ("CCC", Respons.terima)])
    assert status_kini(jid) is StatusJadwal.dispute, \
        "dispute terhapus padahal masih ada yang keberatan"

    # Kendala terakhir dicabut, semua menerima -> baru boleh diterima.
    jid = siapkan(StatusJadwal.dispute, [("BBB", Respons.terima),
                                         ("CCC", Respons.terima)])
    assert status_kini(jid) is StatusJadwal.diterima

    # Belum semua menjawab, tanpa kendala -> tetap menunggu.
    jid = siapkan(StatusJadwal.diblast, [("BBB", Respons.terima),
                                         ("CCC", Respons.menunggu)])
    assert status_kini(jid) is StatusJadwal.diblast

    # C1 skenario dua: final tidak boleh diturunkan oleh jalur jawaban.
    jid = siapkan(StatusJadwal.final, [("BBB", Respons.dispute),
                                       ("CCC", Respons.terima)])
    assert status_kini(jid) is StatusJadwal.final, "final diturunkan jalur jawaban"

    # Status yang belum pernah sampai ke dosen dibiarkan apa adanya.
    for st in (StatusJadwal.draft, StatusJadwal.menunggu_approval,
               StatusJadwal.disetujui):
        jid = siapkan(st, [("BBB", Respons.terima), ("CCC", Respons.terima)])
        assert status_kini(jid) is st, f"{st.value} ikut berubah, seharusnya tidak"

    print("OK: dispute bertahan selama ada yang keberatan, final tidak pernah "
          "diturunkan, status pra-blast tidak disentuh")
