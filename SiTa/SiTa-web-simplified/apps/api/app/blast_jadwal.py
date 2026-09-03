"""
Stage 5: send the approved schedule to the lecturers (alur-jadwal.md section 8).

ONE message per lecturer, listing every sitting they have, with a Terima and an Ada
kendala per sitting numbered to match the list.

This shape has been chosen twice and rejected once. The file first shipped the recap,
because a flood of messages looked like the more dangerous unknown. The admin overruled
it on 31 July (TANYA-10) in favour of one message per sitting, and that was built.
Bu Lathifah reversed it again on 4 August after watching the bot work: a lecturer with
ten sittings receives ten messages, and it reads as spam. Her words were "jadi intinya
satu pesan tapi isinya list".

The flood concern that drove the first decision turned out to be the one that mattered.
Accepting still sends the .ics for a single sitting, because the buttons are still per
sitting. Only the envelope changed.

Sending is separate from approving. The document's diagram collapses them, but approving
483 sittings and messaging every lecturer in one keystroke is not something to do by
accident, so the admin performs two acts.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select

from .blast import _kirim
from . import teks as T
from .db import SessionLocal, init_db
from .dosen_bot import tgl_id
from .models import (AuditLog, Blast, Dosen, Jadwal, JenisBlast, Mahasiswa, Periode,
                     Peran, Respons, ResponsJadwal, Sesi, StatusJadwal, StatusPeriode)

PERAN_ID = {Peran.pemb1: "Pembimbing 1", Peran.pemb2: "Pembimbing 2",
            Peran.penguji1: "Penguji 1", Peran.penguji2: "Penguji 2"}


def _jam(sesi_map: dict, n: int) -> str:
    a, b = sesi_map.get(n, (None, None))
    return f"{a:%H.%M}-{b:%H.%M}" if a else ""


# Berapa sidang per halaman. Lima, karena tiap sidang memakan empat baris teks dan satu
# baris tombol: di layar ponsel, delapan sidang berarti isi pesannya harus digulir jauh
# ke atas untuk membaca nomor yang tombolnya sedang dilihat. Iqbal menemukannya saat uji
# dengan delapan sidang, dan di data sungguhan ada dosen dengan tiga belas.
PER_HALAMAN = 5


def potong_halaman(sidang: list, halaman: int) -> tuple[list, int, int]:
    """Isi satu halaman, nomor halaman yang dipakai, dan jumlah halaman seluruhnya.

    Nomor urut yang dilihat dosen tetap nomor di daftar UTUH, bukan nomor di halaman.
    Sidang kelima tetap bernomor 5 di halaman kedua, karena nomor itu yang dipakai
    tombolnya dan yang disebut dosen kalau ia menelepon admin.
    """
    total = max(1, -(-len(sidang) // PER_HALAMAN))
    halaman = max(1, min(halaman, total))
    awal = (halaman - 1) * PER_HALAMAN
    return sidang[awal:awal + PER_HALAMAN], halaman, total


def tombol_halaman(halaman: int, total: int, aksi: str) -> list:
    """Baris navigasi, atau kosong kalau memang cuma satu halaman.

    Paling banyak tiga tombol sebaris, berapa pun jumlah halamannya. Layar ponsel
    memotong baris tombol yang lebih panjang dari itu, dan tombol yang terpotong lebih
    buruk daripada tombol yang tidak ada.

    Posisi halaman TIDAK ditulis di tombol, karena sudah tertulis di kepala pesan
    ("halaman 3 dari 5"). Tempat itu dipakai untuk lompat ke halaman pertama begitu
    jaraknya cukup jauh untuk terasa: satu dosen dengan 36 sidang punya delapan halaman,
    dan kembali ke awal selangkah demi selangkah adalah tujuh ketukan.
    """
    if total <= 1:
        return []
    baris = []
    if halaman > 1:
        baris.append(("< Sebelumnya", f"{aksi}:{halaman - 1}"))
    if halaman > 2:
        baris.append(("<< Halaman 1", f"{aksi}:1"))
    if halaman < total:
        baris.append(("Berikutnya >", f"{aksi}:{halaman + 1}"))
    if halaman < total - 1:
        baris.append((f">> Halaman {total}", f"{aksi}:{total}"))
    # Tiga tombol adalah batasnya. Yang dibuang lompatan ke halaman terakhir, karena
    # maju selangkah demi selangkah adalah arah yang memang sedang dituju pembaca.
    return [baris[:3]]


def _pesan(nama: str, sidang: list, sesi_map: dict) -> tuple[str, list]:
    """All of one lecturer's sittings, in ONE message, with buttons per sitting.

    Reversed on 4 August. TANYA-10 chose one message per sitting on 31 July; Bu Lathifah
    asked for a single recap instead (meet 46:53 to 47:50), because a lecturer with ten
    sittings received ten messages and the bot read as spam. Her words: "jadi intinya
    satu pesan tapi isinya list", numbered, with the state of each shown beside it.

    The buttons stay per sitting, numbered to match the list, so nothing is lost: the
    lecturer still answers each one separately.
    """
    from .dosen_bot import _sapaan
    isi_hal, halaman, total_hal = potong_halaman(sidang, 1)
    kepala = f"Bapak/Ibu dijadwalkan pada {len(sidang)} sidang"
    if total_hal > 1:
        kepala += f", ditampilkan {len(isi_hal)} per halaman"
    b = [f"Mohon bantuannya, {_sapaan(nama)}.", "", kepala + ":", ""]
    tombol = []
    for i, (j, m, peran) in enumerate(sidang, start=1):
        if (j, m, peran) not in isi_hal:
            continue
        b += [f"{i}. {m.nama} ({m.nim})",
              f"   {tgl_id(j.tanggal)}, sesi {j.sesi} ({_jam(sesi_map, j.sesi)})",
              f"   Ruang: {j.ruang}",
              f"   Peran: {PERAN_ID.get(peran, peran.value)}"]
        # A moved sitting says so, and says what it moved from (TANYA-21). A lecturer
        # who already put the old time in their calendar has no way to spot the change
        # otherwise, and would keep the wrong slot blocked and arrive at the wrong one.
        if j.sebelumnya:
            lama = j.sebelumnya
            b.append(f"   BERUBAH dari {tgl_id(date.fromisoformat(lama['tanggal']))}, "
                     f"sesi {lama['sesi']}, ruang {lama['ruang']}. "
                     "Mohon kalendernya diperbarui.")
        b.append("")
        tombol.append([(f"{i}. Terima", f"terima:{j.id}:{m.nim}"),
                       (f"{i}. Ada kendala", f"kendala:{j.id}:{m.nim}")])
    if total_hal > 1:
        # Halaman berikutnya tidak dikirim sebagai pesan baru. Dosen membukanya sendiri
        # lewat /jadwal, yang menyunting satu pesan di tempat. Mengirim dua pesan sekaligus
        # persis yang Bu Lathifah minta dihentikan.
        b.append(f"Ini {len(isi_hal)} sidang pertama dari {len(sidang)}. "
                 "Sisanya ada di menu Jadwal saya, lengkap dengan tombolnya, dan bisa "
                 "digulir per halaman.")
        b.append("")
    b += ["Bila sudah sesuai, tekan Terima dan saya kirimkan berkas kalendernya.",
          "Bila ada kendala, tekan Ada kendala lalu sampaikan usulan waktu lain "
          "beserta alasannya."]
    if total_hal > 1:
        # "/jadwal", bukan "jadwal". Token yang dosen_bot kenali diperiksa dengan
        # `rendah in JADWAL`, dan kata "jadwal" telanjang bukan anggotanya, jadi tombol
        # ini dulu tidak melakukan apa pun sama sekali: untuk callback query bot tidak
        # membalas apa-apa, diam total. Itu satu-satunya jalan ke halaman 2 ke atas bagi
        # dosen dengan lebih dari lima sidang, dan di data sungguhan ada yang punya tiga
        # belas.
        tombol.append([("Lihat semua jadwal saya", "/jadwal")])
    return "\n".join(b), tombol


def kirim_satu(s, j, kode: list[str], sebab: str) -> list[str]:
    """Kabari dosen tertentu bahwa SATU sidang mereka berubah. Kode yang gagal dikirim.

    `kirim()` di bawah hanya mengirim sidang berstatus disetujui, yaitu blast pertama
    satu periode. Sesudah itu tidak ada apa pun yang bisa mengabari satu sidang saja —
    dan justru itu yang dibutuhkan `pindah` dan `ganti_penguji`, yang keduanya
    menyisakan status diblast. Sebelum fungsi ini ada, kedua alat itu menyuruh admin
    "kirimkan jadwalnya" padahal caranya tidak ada di antara alat mana pun, jadi
    perubahan jadwal sepenuhnya senyap dan dosen baru tahu bila kebetulan membuka
    /jadwal sendiri.

    Menyebutkan APA yang berubah, bukan cuma keadaan barunya. Dosen yang sudah menaruh
    jam lama di kalendernya tidak punya cara lain menemukan selisihnya, dan akan
    membiarkan slot yang salah tetap terblokir.
    """
    sesi_map = {n: (a, b) for n, a, b in s.execute(
        select(Sesi.nomor, Sesi.mulai, Sesi.selesai))}
    m = s.get(Mahasiswa, j.mahasiswa_id)
    lama = j.sebelumnya or {}
    gagal = []
    for k in kode:
        d = s.get(Dosen, k)
        if not (d and d.telegram_id):
            gagal.append(k)
            continue
        peran = s.scalar(select(ResponsJadwal.peran).where(
            ResponsJadwal.jadwal_id == j.id, ResponsJadwal.dosen_kode == k))
        teks = [f"Ada perubahan pada satu sidang Bapak/Ibu. {sebab}".strip(), "",
                f"{m.nama} ({m.nim})",
                f"{tgl_id(j.tanggal)}, sesi {j.sesi} ({_jam(sesi_map, j.sesi)})",
                f"Ruang: {j.ruang}"]
        if peran:
            teks.append(f"Peran: {PERAN_ID.get(peran, peran.value)}")
        if lama.get("tanggal"):
            teks += ["", f"Sebelumnya {tgl_id(date.fromisoformat(lama['tanggal']))}, "
                         f"sesi {lama['sesi']}, ruang {lama['ruang']}. "
                         "Mohon kalendernya diperbarui."]
        teks += ["", "Mohon dikonfirmasi lewat tombol di bawah."]
        if not _kirim(d.telegram_id, "\n".join(teks),
                      tombol=[[("Terima", f"terima:{j.id}:{m.nim}"),
                               ("Ada kendala", f"kendala:{j.id}:{m.nim}")]]):
            gagal.append(k)
    return gagal


def kirim(kirim_pesan: bool = False, aktor: str = "admin") -> str:
    """Send the approved schedule. Sends nothing unless kirim_pesan is True."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."

        siap = s.scalars(select(Jadwal).where(
            Jadwal.periode_id == p.id,
            Jadwal.status == StatusJadwal.disetujui)).all()
        if not siap:
            belum = s.scalar(select(func.count()).select_from(Jadwal).where(
                Jadwal.periode_id == p.id,
                Jadwal.status == StatusJadwal.menunggu_approval)) or 0
            sudah = s.scalar(select(func.count()).select_from(Jadwal).where(
                Jadwal.periode_id == p.id,
                Jadwal.status == StatusJadwal.diblast)) or 0
            if belum:
                return (f"{belum} sidang masih menunggu persetujuan Bapak/Ibu. "
                        "Tanpa persetujuan, tidak ada yang dikirim ke dosen.")
            if sudah:
                return (f"{sudah} sidang sudah pernah dikirim ke dosen. "
                        "Tidak ada yang perlu dikirim lagi.\n\n"
                        "Ketik \"status jadwal\" untuk melihat siapa yang sudah "
                        "menjawab.")
            return "Belum ada sidang yang disetujui dan siap dikirim."

        mhs = {m.id: m for m in s.scalars(
            select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}
        sesi_map = {n: (a, b) for n, a, b in s.execute(
            select(Sesi.nomor, Sesi.mulai, Sesi.selesai))}
        dosen = {d.kode: d for d in s.scalars(select(Dosen))}

        # Group by lecturer, using the response matrix rather than re-deriving roles.
        # That matrix was built at approval time from the sitting as approved, so it
        # cannot disagree with what the admin signed off.
        per_dosen: dict[str, list] = {}
        id_siap = {j.id for j in siap}
        peta = {j.id: j for j in siap}
        for r in s.scalars(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id.in_(id_siap))):
            j = peta[r.jadwal_id]
            per_dosen.setdefault(r.dosen_kode, []).append((j, mhs[j.mahasiswa_id],
                                                           r.peran))
        for baris in per_dosen.values():
            baris.sort(key=lambda x: (x[0].tanggal, x[0].sesi))

        tak_terhubung = [k for k in per_dosen if not dosen.get(k)
                         or not dosen[k].telegram_id]
        bisa = [k for k in per_dosen if k not in tak_terhubung]

        if not kirim_pesan:
            # Say why the number of lecturers is smaller than the number of lecturers.
            # Reporting "13 sittings to 11 lecturers" against a period of 13 lecturers
            # left the model to account for the missing two, and it invented a reason.
            # The gap has a precise cause and this is the place that knows it.
            n_aktif = s.scalar(select(func.count()).select_from(Dosen).where(
                Dosen.aktif.is_(True))) or 0
            tanpa_peran = sorted({d.kode for d in dosen.values() if d.aktif}
                                 - set(per_dosen))
            b = [f"{len(siap)} sidang siap dikirim ke {len(per_dosen)} dosen.", ""]
            if tanpa_peran:
                b.append(f"{len(per_dosen)} dari {n_aktif} dosen aktif punya peran di "
                         f"jadwal ini. {len(tanpa_peran)} tidak: "
                         f"{T.daftar(tanpa_peran)}.")
                b.append("Mereka tidak menjadi pembimbing maupun calon penguji "
                         "mahasiswa mana pun, jadi tidak ada yang bisa dikirimkan.")
                b.append("")
            b.append(f"- {len(bisa)} dosen akan menerima pesan sekarang")
            if tak_terhubung:
                b.append(f"- {len(tak_terhubung)} dosen belum menghubungkan akun "
                         "Telegram, jadi tidak bisa dihubungi bot: "
                         + T.daftar(sorted(tak_terhubung)))
                b.append("  Jadwal mereka perlu disampaikan admin lewat jalur lain.")
            n_sidang = sum(len(per_dosen[k]) for k in bisa)
            b.append(f"- {len(bisa)} pesan akan dikirim, satu per dosen, "
                     f"memuat {n_sidang} sidang seluruhnya")
            contoh = next(iter(bisa), None) or next(iter(per_dosen))
            teks, _t = _pesan(dosen[contoh].nama if dosen.get(contoh) else contoh,
                              per_dosen[contoh], sesi_map)
            b += ["", f"Contoh pesan yang akan diterima {contoh} "
                      f"({len(per_dosen[contoh])} sidang dalam satu pesan):", "", teks]
            b.append("\nJalankan lagi dengan pengiriman diaktifkan bila sudah benar.")
            return "\n".join(b)

        berhasil, gagal = 0, []
        for kode in bisa:
            d = dosen[kode]
            # ONE message per lecturer, oldest sitting first so the list reads as a
            # schedule. Ten sittings used to mean ten messages.
            teks, tombol = _pesan(d.nama, per_dosen[kode], sesi_map)
            if _kirim(d.telegram_id, teks, tombol=tombol):
                berhasil += 1
                s.add(Blast(periode_id=p.id, jenis=JenisBlast.jadwal,
                            dosen_kode=kode, isi=teks[:500]))
            else:
                gagal.append(kode)

        # Only mark sittings sent when at least one message actually went out. Marking
        # them regardless would make a total send failure look like a completed blast,
        # and the admin would wait for replies that were never asked for.
        if berhasil:
            for j in siap:
                j.status = StatusJadwal.diblast
            p.status = StatusPeriode.disetujui
        s.add(AuditLog(aktor=aktor, aksi="blast_jadwal", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"dosen": berhasil, "gagal": len(gagal),
                               "sidang": len(siap)}))
        s.commit()

    b = [f"{berhasil} pesan jadwal terkirim, mencakup {len(siap)} sidang."]
    if gagal:
        b.append(f"{len(gagal)} gagal terkirim: {T.daftar(gagal)}")
    if tak_terhubung:
        b.append(f"\n{len(tak_terhubung)} dosen belum menghubungkan akun dan tidak "
                 "menerima apa pun: " + T.daftar(sorted(tak_terhubung)))
    b.append("\nKetik \"status jadwal\" untuk melihat siapa yang sudah menjawab.")
    return "\n".join(b)


def status() -> str:
    """Who has accepted, who objected, and who has not answered yet."""
    init_db()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        jad = {j.id: j for j in s.scalars(select(Jadwal).where(
            Jadwal.periode_id == p.id))}
        if not jad:
            return "Belum ada jadwal."
        rows = s.scalars(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id.in_(jad.keys()))).all()
        if not rows:
            return ("Jadwal belum disetujui, jadi matriks konfirmasi belum ada. "
                    "Setujui jadwalnya dulu.")
        mhs = {m.id: m for m in s.scalars(
            select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}

        hitung = {x: 0 for x in Respons}
        for r in rows:
            hitung[r.respons] += 1
        dispute = [r for r in rows if r.respons == Respons.dispute]
        belum = [r for r in rows if r.respons == Respons.menunggu]

        b = [f"Status konfirmasi jadwal, periode {p.nama}:",
             f"- {hitung[Respons.terima]} sudah menerima",
             f"- {hitung[Respons.dispute]} menyampaikan kendala",
             f"- {hitung[Respons.menunggu]} belum menjawab",
             f"dari {len(rows)} peran pada {len(jad)} sidang."]
        if dispute:
            b += ["", "Kendala yang perlu diputuskan:"]
            for r in dispute[:10]:
                j = jad[r.jadwal_id]
                m = mhs.get(j.mahasiswa_id)
                b.append(f"- {r.dosen_kode} pada sidang {m.nim if m else '?'} "
                         f"{tgl_id(j.tanggal, False)} sesi {j.sesi}: "
                         f"{(r.alasan or 'alasan belum disampaikan')[:90]}")
        if belum:
            b += ["", "Belum menjawab: "
                  + T.daftar(sorted({r.dosen_kode for r in belum}), batas=20)]
        return "\n".join(b)


if __name__ == "__main__":
    # Basis data sendiri. Dulu uji ini membaca basis data yang sedang dipakai, jadi
    # hasilnya bergantung pada apa yang kebetulan ada di sana: sesudah satu impor
    # sungguhan ia gagal karena tidak ada lagi sidang yang berstatus disetujui, padahal
    # tidak ada satu baris kode pun yang salah.
    from datetime import time as _time

    from .db import init_db, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('blast_jadwal')}")
    init_db()

    with SessionLocal() as s:
        s.add_all([Dosen(kode="AAA", nama="Prof A", aktif=True, telegram_id=1),
                   Dosen(kode="BBB", nama="Dr B", aktif=True, telegram_id=2),
                   Dosen(kode="CCC", nama="Dr C", aktif=True, telegram_id=3)])
        from .models import Ruang
        s.add(Ruang(nama="TULT 0501", aktif=True))
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7),
                    status=StatusPeriode.disetujui)
        s.add(p)
        s.commit()
        m = Mahasiswa(periode_id=p.id, nim="1301220001", nama="Mahasiswa Satu",
                      pemb1="AAA", pemb2="BBB", layak_dijadwalkan=True)
        s.add(m)
        s.commit()
        j = Jadwal(periode_id=p.id, mahasiswa_id=m.id, tanggal=date(2026, 8, 5), sesi=2,
                   ruang="TULT 0501", penguji1="CCC", penguji2="BBB",
                   status=StatusJadwal.disetujui,
                   sebelumnya={"tanggal": "2026-08-04", "sesi": 1,
                               "ruang": "TULT 0501", "penguji1": "CCC",
                               "penguji2": "BBB", "versi": 1})
        s.add(j)
        s.commit()
        s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode="AAA", peran=Peran.pemb1,
                            respons=Respons.menunggu))
        s.commit()

    # Satu pesan per dosen, bukan satu per sidang. Dibalik 4 Agustus atas permintaan
    # Bu Lathifah, karena dosen dengan sepuluh sidang menerima sepuluh pesan dan botnya
    # terbaca seperti spam.
    contoh = kirim(kirim_pesan=False, aktor="uji")
    assert "satu per dosen" in contoh, contoh[:200]
    assert "dijadwalkan pada" in contoh, "pesan rekap harus menyebut jumlah sidangnya"
    print("OK, blast jadwal memakai satu pesan rekap per dosen")

    # TANYA-21: sidang yang berpindah harus mengatakannya, beserta asalnya. Dosen yang
    # sudah menaruh waktu lama di kalendernya tidak punya cara lain untuk tahu.
    with SessionLocal() as s:
        jj = s.scalar(select(Jadwal))
        mm = s.scalar(select(Mahasiswa))
        teks, _ = _pesan("Prof A", [(jj, mm, Peran.pemb1)],
                         {2: (_time(10, 0), _time(11, 30))})
    assert "BERUBAH dari" in teks and "4 Agustus" in teks, teks
    assert "Mohon kalendernya diperbarui" in teks, teks
    print("OK, sidang yang berpindah ditandai beserta asalnya")

    # Halaman. Delapan sidang di satu pesan berarti dosen harus menggulir jauh ke atas
    # untuk membaca nomor yang tombolnya sedang dilihat.
    from types import SimpleNamespace as _N
    banyak = [(_N(id=i, tanggal=date(2026, 8, 24), sesi=(i % 4) + 1,
                  ruang="TULT 0501", sebelumnya=None),
               _N(nim=f"130122000{i}", nama=f"Mahasiswa {i}"), Peran.penguji1)
              for i in range(1, 9)]
    teks8, tombol8 = _pesan("Dr. Andi", banyak, {2: (_time(10, 0), _time(11, 30))})
    assert teks8.count("Ruang:") == 5, "satu halaman maksimal lima sidang"
    assert "dari 8" in teks8, teks8
    # Bukan "harus ada tombolnya" melainkan "tombolnya harus SAMPAI". Uji lama hanya
    # memeriksa keberadaannya, dan karena itu tidak pernah menangkap bahwa datanya
    # "jadwal" sementara yang dikenali "/jadwal" — tombolnya diam selama berminggu-minggu.
    from .dosen_bot import JADWAL as _TOKEN_JADWAL
    assert tombol8[-1][0][1] in _TOKEN_JADWAL, \
        f"data tombol {tombol8[-1][0][1]!r} tidak dikenali dosen_bot, tombolnya mati"
    # Nomor urut tetap nomor daftar utuh, dan lima itu memang lima yang pertama.
    assert "1. Terima" in str(tombol8) and "6. Terima" not in str(tombol8), tombol8

    isi, hal, total = potong_halaman(list(range(8)), 2)
    assert (isi, hal, total) == ([5, 6, 7], 2, 2), (isi, hal, total)
    # Halaman di luar jangkauan dijepit, bukan menghasilkan daftar kosong.
    assert potong_halaman(list(range(8)), 99)[1] == 2
    assert potong_halaman([], 1) == ([], 1, 1)
    assert tombol_halaman(1, 1, "x") == [], "satu halaman tidak perlu navigasi"

    # Navigasi tidak boleh melebar berapa pun jumlah halamannya: baris tombol yang
    # lebih dari tiga terpotong di layar ponsel, dan tombol terpotong lebih buruk
    # daripada tombol yang tidak ada. Diuji sampai 36 sidang, beban dosen tersibuk
    # di data sungguhan.
    for tot in range(2, 9):
        for h in range(1, tot + 1):
            nav = tombol_halaman(h, tot, "x")
            assert len(nav) == 1 and len(nav[0]) <= 3, (h, tot, nav)
            # Dari halaman mana pun harus selalu ada jalan maju dan jalan mundur.
            data = {d for _, d in nav[0]}
            if h > 1:
                assert f"x:{h - 1}" in data, (h, tot, nav)
            if h < tot:
                assert f"x:{h + 1}" in data, (h, tot, nav)
    # Begitu jaraknya jauh, kembali ke awal cukup satu ketukan.
    assert "x:1" in {d for _, d in tombol_halaman(7, 8, "x")[0]}
    print("OK, daftar panjang dipecah lima per halaman, nomornya tetap nomor daftar")

    print(status())
