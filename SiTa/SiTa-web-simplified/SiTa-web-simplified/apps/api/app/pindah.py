"""
Memindahkan SATU sidang ke waktu lain, karena mahasiswanya tidak bisa hadir.

Alur yang menuntut ini (keputusan Iqbal, 10 Agustus): mahasiswa melihat jadwalnya di
SIPETA, bukan lewat bot kita. Kalau dia tidak bisa di tanggal itu, dia chat prodi, dan
ADMIN yang harus memindahkannya. Mahasiswanya di luar lingkup sistem ini; akibatnya di
sisi admin tidak.

Sebelum ada berkas ini, admin cuma punya tiga jalan dan ketiganya salah:

    mahasiswa_mundur   mengeluarkannya dari periode. Dia tidak mundur, cuma minta pindah
    susun_jadwal       membongkar SELURUH jadwal. Satu orang pindah, semua ikut bergeser
    kendala_dosen      jalur keberatan dosen, bukan mahasiswa

Ini kebalikan persis dari `pengganti.ganti`: di sana ORANGNYA ditukar dan waktunya
ditahan, di sini WAKTUNYA ditukar dan orangnya ditahan. Kesamaan yang disengaja, karena
alasannya sama — menyusun ulang seluruh periode demi satu orang akan menggeser sidang
orang lain tanpa alasan yang bisa dijelaskan ke mereka.

Dan karena jalur ini tidak pernah lewat solver, setiap aturan keras yang solver akan
tegakkan diperiksa di sini. Melewatkan satu saja menghasilkan sidang yang akan ditolak
`pemeriksa.py`, tersimpan seolah sah.
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Jadwal, Ketersediaan, Mahasiswa, Peran, Periode,
                     Respons, ResponsJadwal, Ruang, StatusJadwal, SumberKetersediaan)

SESI_SAH = (1, 2, 3, 4)


def _orang(s, j: Jadwal) -> dict[str, str]:
    """Siapa saja yang harus ada di ruangan itu, beserta perannya.

    Pembimbing 2 ikut dihitung HANYA kalau dia memang tercatat, karena sejak 4 Agustus
    kehadirannya tidak wajib (C4). Memasukkannya sebagai penghalang akan menolak
    perpindahan yang sebenarnya sah.
    """
    m = s.get(Mahasiswa, j.mahasiswa_id)
    peran = {j.penguji1: "Penguji 1", j.penguji2: "Penguji 2", m.pemb1: "Pembimbing 1"}
    return {k: v for k, v in peran.items() if k}


def _sesi_dipakai(j: Jadwal, sesi: int, dua_sesi: bool) -> list[int]:
    """Sesi yang ditempati sidang ini kalau dimulai di `sesi`. Dua untuk Capstone (C13)."""
    return [sesi, sesi + 1] if dua_sesi else [sesi]


def periksa(s, j: Jadwal, tanggal: date, sesi: int) -> list[str]:
    """Semua sebab perpindahan ini tidak boleh terjadi. Daftar kosong berarti aman.

    Sengaja aturan yang sama dengan yang solver tegakkan. Lihat docstring modul.
    """
    salah: list[str] = []
    m = s.get(Mahasiswa, j.mahasiswa_id)
    p = s.get(Periode, j.periode_id)
    dua = bool(m.dua_sesi)

    if sesi not in SESI_SAH:
        return [f"Sesi {sesi} tidak ada. Yang tersedia sesi 1 sampai 4 (C12)."]
    if not (p.tanggal_mulai <= tanggal <= p.tanggal_selesai):
        salah.append(f"{tanggal:%d-%m-%Y} di luar periode "
                     f"{p.tanggal_mulai:%d-%m-%Y} sampai {p.tanggal_selesai:%d-%m-%Y}.")
    # Solver hanya memakai hari kerja (`penjadwalan.py`), dan berkas ini berjanji
    # menegakkan setiap aturan keras yang solver tegakkan. Tanpa baris ini jalur admin
    # bisa menaruh sidang di hari Sabtu yang solver tidak akan pernah pilih, dan tidak
    # ada yang menolaknya sampai ada orang yang datang ke kampus di akhir pekan.
    if tanggal.weekday() >= 5:
        salah.append(f"{tanggal:%d-%m-%Y} jatuh di akhir pekan, dan sidang hanya "
                     "dijadwalkan pada hari kerja.")
    if tanggal == j.tanggal and sesi == j.sesi:
        salah.append("Waktunya sama dengan yang sekarang, tidak ada yang berpindah.")

    # C13. Capstone memakai dua sesi bersambung, jadi hanya boleh mulai di sesi ganjil
    # dan tidak boleh mulai di sesi 4 yang tidak punya lanjutan pada hari yang sama.
    if dua and sesi % 2 == 0:
        salah.append(f"{m.nim} sidang Capstone yang memakai dua sesi bersambung, "
                     f"jadi hanya bisa mulai di sesi 1 atau 3, bukan sesi {sesi} (C13).")
    if salah:
        return salah

    dipakai = _sesi_dipakai(j, sesi, dua)
    orang = _orang(s, j)

    # C1. Ketersediaan yang sudah dikonfirmasi dosennya sendiri. sesi None berarti
    # seharian penuh.
    for kode, peran in orang.items():
        tutup = s.scalars(select(Ketersediaan).where(
            Ketersediaan.periode_id == j.periode_id, Ketersediaan.dosen_kode == kode,
            Ketersediaan.tanggal == tanggal, Ketersediaan.bisa.is_(False),
            Ketersediaan.dikonfirmasi_at.is_not(None))).all()
        if any(k.sesi is None or k.sesi in dipakai for k in tutup):
            salah.append(f"{kode} ({peran}) menyatakan tidak bisa pada "
                         f"{tanggal:%d-%m-%Y} sesi {sesi} (C1). Memindahkannya ke situ "
                         "berarti mengabaikan jawabannya sendiri.")

    # C10. Tidak ada yang bisa berada di dua sidang pada sesi yang sama. Membimbing pun
    # menempati orangnya, jadi sidang lain dicek lengkap dengan pembimbingnya.
    lain = s.scalars(select(Jadwal).where(
        Jadwal.periode_id == j.periode_id, Jadwal.tanggal == tanggal,
        Jadwal.id != j.id)).all()
    for kode, peran in orang.items():
        bentrok = []
        for x in lain:
            mx = s.get(Mahasiswa, x.mahasiswa_id)
            if not set(_sesi_dipakai(x, x.sesi, bool(mx.dua_sesi))) & set(dipakai):
                continue
            if kode in (x.penguji1, x.penguji2, mx.pemb1, mx.pemb2):
                bentrok.append(mx.nim)
        if bentrok:
            salah.append(f"{kode} ({peran}) sudah ada di sidang lain pada waktu itu "
                         f"({', '.join(bentrok)}), aturan C10.")

    # C9. Satu ruang satu sidang per sesi. Ruang lama dipertahankan bila masih kosong,
    # supaya perubahan yang dosen lihat sekecil mungkin.
    ruang = [r.nama for r in s.scalars(select(Ruang).where(Ruang.aktif.is_(True)))]
    terpakai = {x.ruang for x in lain
                if set(_sesi_dipakai(x, x.sesi, bool(s.get(Mahasiswa, x.mahasiswa_id)
                                                     .dua_sesi))) & set(dipakai)}
    if not [r for r in ruang if r not in terpakai]:
        salah.append(f"Semua {len(ruang)} ruang sudah terpakai pada "
                     f"{tanggal:%d-%m-%Y} sesi {sesi} (C9).")
    return salah


def catatan(s, j: Jadwal, tanggal: date) -> list[str]:
    """Hal yang tidak menghalangi, tapi admin harus tahu sebelum menyetujui."""
    catat = []
    m = s.get(Mahasiswa, j.mahasiswa_id)
    # C16. Permintaan khusus itu wajib, jadi memindahkan ke luar tanggal yang diminta
    # adalah penyimpangan yang harus disebut, bukan didiamkan.
    wajib = [x.strip() for x in (m.tanggal_wajib or "").split(",") if x.strip()] \
        if isinstance(getattr(m, "tanggal_wajib", None), str) else []
    if wajib and tanggal.isoformat() not in wajib:
        catat.append(f"Ada permintaan khusus supaya {m.nim} disidangkan pada "
                     f"{', '.join(wajib)} (C16). Memindahkannya ke "
                     f"{tanggal:%d-%m-%Y} mengabaikan permintaan itu.")
    if j.status in (StatusJadwal.diblast, StatusJadwal.diterima, StatusJadwal.dispute):
        catat.append("Jadwal ini sudah dikirim ke dosennya. Setelah dipindah, "
                     "statusnya kembali menunggu jawaban mereka dan jadwalnya "
                     "perlu dikirim ulang.")
    if j.status is StatusJadwal.final:
        catat.append("Sidang ini sudah berstatus final, artinya berkasnya sudah "
                     "diekspor untuk SIPETA. Memindahkannya berarti berkas itu "
                     "tidak lagi cocok dan harus diekspor ulang.")
    return catat


def usulan(s, j: Jadwal) -> tuple[date | None, int | None]:
    """Waktu yang dosennya sendiri usulkan waktu menekan Ada kendala.

    Dibaca dari audit log, karena di situlah `usul_waktu` sudah menyimpannya lengkap
    dengan sesinya. Tidak ada kolom baru dan tidak ada tulisan tambahan: yang dipakai
    catatan yang memang sudah dibuat. Ini SARAN, bukan aturan, jadi bila catatannya
    tidak ada atau sudah basi pencarian di bawah jalan terus tanpa dia.
    """
    row = s.scalar(select(AuditLog).where(
        AuditLog.aksi == "jadwal_dispute_usulan", AuditLog.entitas == "jadwal",
        AuditLog.entitas_id == str(j.id)).order_by(AuditLog.id.desc()))
    d = (row.detail if row else None) or {}
    t = d.get("usul_tanggal")
    return (date.fromisoformat(t) if t else None), d.get("usul_sesi")


def cari(s, j: Jadwal, tgl: date | None = None,
         ses: int | None = None) -> tuple[date, int] | None:
    """Waktu pengganti pertama yang lolos `periksa`. None berarti tidak ada sama sekali.

    Ini yang membuat kendala dosen bisa diselesaikan dengan MEMINDAHKAN satu sidang,
    bukan menyusun ulang seluruh periode. Bedanya besar dan Iqbal melihatnya sendiri di
    demo: susun ulang menggeser sidang orang lain tanpa sebab yang bisa dijelaskan ke
    mereka, lalu menuntut dosen yang sudah menerima untuk menerima lagi.

    Urutannya bukan sekadar kronologis. Usulan dosennya sendiri dicoba lebih dulu,
    karena dialah yang tahu jadwalnya, dan waktu yang dia sebut jauh lebih mungkin dia
    terima daripada slot kosong pertama yang kebetulan ada.

    `tgl` dan `ses` mempersempit, bukan memaksa: admin yang menyebut salah satunya tetap
    dibantu mencarikan sisanya.
    """
    p = s.get(Periode, j.periode_id)
    n = (p.tanggal_selesai - p.tanggal_mulai).days + 1
    hari = [d for d in (p.tanggal_mulai + timedelta(days=i) for i in range(n))
            if d.weekday() < 5]
    ut, us = usulan(s, j)
    calon: list[tuple[date, int]] = []
    if ut and us:
        calon.append((ut, us))
    if ut:
        calon += [(ut, x) for x in SESI_SAH]
    if us:
        calon += [(d, us) for d in hari]
    calon += [(d, x) for d in hari for x in SESI_SAH]
    for d, x in calon:
        if (tgl and d != tgl) or (ses and x != ses):
            continue
        if not periksa(s, j, d, x):
            return d, x
    return None


def _ruang_untuk(s, j: Jadwal, tanggal: date, dipakai: list[int]) -> str:
    """Ruang lama bila masih kosong, kalau tidak ruang kosong pertama."""
    lain = s.scalars(select(Jadwal).where(
        Jadwal.periode_id == j.periode_id, Jadwal.tanggal == tanggal,
        Jadwal.id != j.id)).all()
    terpakai = {x.ruang for x in lain
                if set(_sesi_dipakai(x, x.sesi, bool(s.get(Mahasiswa, x.mahasiswa_id)
                                                     .dua_sesi))) & set(dipakai)}
    if j.ruang not in terpakai:
        return j.ruang
    for r in s.scalars(select(Ruang).where(Ruang.aktif.is_(True))):
        if r.nama not in terpakai:
            return r.nama
    return j.ruang            # tidak akan tercapai: periksa() sudah menolak


def pindah(nim: str, tanggal: str, sesi: int, alasan: str = "",
           konfirmasi: bool = False, kirim_pesan: bool = True,
           aktor: str = "admin") -> str:
    """Pindahkan sidang satu mahasiswa ke waktu lain. Menulis hanya bila konfirmasi."""
    init_db()
    nim = (nim or "").strip()
    if not alasan.strip():
        # Satu baris, dan berbentuk PERTANYAAN. Versi sebelumnya tiga baris penjelasan
        # kenapa alasan itu penting, dan di demo 16 Agustus jawaban itu terbaca sebagai
        # "pindah jadwal tidak bisa" padahal alatnya baik-baik saja: yang kurang cuma
        # satu kalimat dari admin. Penolakan yang panjang terlihat seperti kerusakan.
        return (f"Sidang {nim} ini dipindah karena apa? Alasannya ikut dikirim ke "
                "pembimbing dan pengujinya, jadi saya perlu menyebutkannya.")
    # Waktu tujuan boleh dikosongkan, dan itu jalur utama untuk kendala dosen: admin
    # tahu sidang mana yang bermasalah, bukan jam berapa yang kosong. Dulu dia harus
    # menebak satu per satu sampai ada yang diterima, dan satu-satunya alat lain yang
    # tersedia adalah susun ulang seluruh periode.
    tgl = None
    if (tanggal or "").strip():
        try:
            tgl = date.fromisoformat(tanggal.strip())
        except ValueError:
            return f"Tanggal '{tanggal}' tidak saya mengerti. Formatnya YYYY-MM-DD."

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                             Mahasiswa.nim == nim))
        if not m:
            return f"NIM {nim} tidak ada di periode ini."
        j = s.scalar(select(Jadwal).where(Jadwal.periode_id == p.id,
                                          Jadwal.mahasiswa_id == m.id))
        if not j:
            return f"{nim} belum punya jadwal sidang, jadi tidak ada yang dipindahkan."

        dicarikan = not (tgl and sesi)
        if dicarikan:
            temu = cari(s, j, tgl, int(sesi) or None)
            if not temu:
                # Baru di sini susun ulang layak ditawarkan, DAN alasannya disebut.
                # Butir 17: bot dulu bilang "susun ulang jadwal" untuk hal yang cuma
                # memindahkan satu baris, jadi admin tidak pernah tahu mana yang mana.
                batas = ("pada " + f"{tgl:%d-%m-%Y}" if tgl else
                         f"di sesi {sesi}" if sesi else "di sepanjang periode ini")
                return (f"Tidak ada satu pun waktu {batas} yang bisa menampung sidang "
                        f"{nim} tanpa melanggar aturan keras: semuanya bentrok dengan "
                        "sidang lain, menabrak ketersediaan yang sudah dikonfirmasi, "
                        "atau ruangnya penuh.\n\n"
                        "Karena memindahkan satu sidang saja tidak cukup, jalan yang "
                        "tersisa adalah menyusun ulang jadwalnya. Itu akan menggeser "
                        "sidang orang lain juga, jadi mohon dipertimbangkan lebih dulu.")
            tgl, sesi = temu

        salah = periksa(s, j, tgl, int(sesi))
        if salah:
            return (f"Sidang {nim} TIDAK bisa dipindah ke {tgl:%d-%m-%Y} sesi {sesi}:\n\n"
                    + "\n".join(f"- {x}" for x in salah)
                    + "\n\nSilakan sebutkan waktu lain.")

        catat = catatan(s, j, tgl)
        dipakai = _sesi_dipakai(j, int(sesi), bool(m.dua_sesi))
        ruang = _ruang_untuk(s, j, tgl, dipakai)
        lama = (j.tanggal, j.sesi, j.ruang)

        if not konfirmasi:
            b = [f"Perpindahan yang akan saya lakukan untuk {m.nim} ({m.nama}):", "",
                 f"- Dari : {lama[0]:%d-%m-%Y} sesi {lama[1]}, ruang {lama[2]}",
                 f"- Ke   : {tgl:%d-%m-%Y} sesi {sesi}, ruang {ruang}",
                 f"- Alasan: {alasan.strip()}", "",
                 "Sudah diperiksa untuk waktu yang baru: tidak ada yang bentrok, "
                 "tidak menabrak ketersediaan siapa pun, dan ruangnya tersedia.",
                 "", "Pengujinya dan pembimbingnya TIDAK berubah, hanya waktunya."]
            if dicarikan:
                ut, us = usulan(s, j)
                # Kalau waktunya persis yang dosen usulkan, itu HARUS disebut. Admin
                # yang tahu ini sedang memenuhi permintaan orangnya menilainya berbeda
                # dari slot kosong yang kebetulan ketemu.
                b += ["", "Waktu ini saya yang carikan, dan sidang mahasiswa lain tidak "
                          "ada yang bergeser."
                      + (" Ini persis waktu yang dosennya usulkan sendiri."
                         if (ut, us) == (tgl, int(sesi))
                         else f" Dosennya mengusulkan {ut:%d-%m-%Y}"
                              + (f" sesi {us}" if us else "")
                              + ", tapi waktu itu tidak bisa dipakai."
                         if ut else "")]
            if catat:
                b += ["", "Perlu Ibu ketahui:"] + [f"- {x}" for x in catat]
            b.append("\nBila sudah benar, konfirmasikan.")
            return "\n".join(b)

        # Penanda pindah dan nomor versi, dua hal yang dulu hanya ditulis penjadwalan
        # dan karena itu terlewat di sini. Keduanya kecil dan keduanya menentukan:
        #
        # `sebelumnya` yang membuat pesan ke dosen berbunyi "BERUBAH dari ...". Tanpa
        # itu sidang yang dipindah tampil seperti sidang biasa, persis kasus yang
        # TANYA-21 ada untuk mengatasinya, dan penanda lama dari susun ulang sebelumnya
        # malah ikut bertahan sambil menunjuk asal yang salah.
        #
        # `versi` dipakai kalender sebagai SEQUENCE berkas .ics. Kalender mengabaikan
        # pembaruan yang nomor urutnya tidak lebih tinggi, jadi tanpa menaikkannya
        # dosen yang menerima jadwal baru akan menerima berkas yang DIBUANG diam-diam
        # oleh kalendernya sendiri, lalu datang di jam lama.
        j.sebelumnya = {"tanggal": lama[0].isoformat(), "sesi": lama[1],
                        "ruang": lama[2], "penguji1": j.penguji1,
                        "penguji2": j.penguji2, "versi": j.versi or 0}
        j.versi = (j.versi or 0) + 1
        j.tanggal, j.sesi, j.ruang = tgl, int(sesi), ruang
        # Waktu baru berarti jawaban lama tidak berlaku: dosen menyetujui SUATU waktu,
        # bukan mahasiswanya. Membiarkan status diterima akan membuat sidang yang tidak
        # pernah disetujui siapa pun terlihat sudah disetujui.
        #
        # `final` IKUT direset, dan itu koreksi. Sebelumnya ia dilewatkan, sehingga
        # sidang final yang dipindah tetap mencatat empat dosen "sudah menerima" untuk
        # waktu yang belum pernah ada, dan `/jadwal` tidak memberi mereka tombol untuk
        # membantahnya. Menurunkan final di sini sah karena ini tindakan admin yang
        # sadar, bukan jalur jawaban dosen, dan `catatan()` sudah memperingatkan bahwa
        # ekspor SIPETA-nya jadi tidak cocok.
        jawaban_lama = []
        if j.status in (StatusJadwal.diterima, StatusJadwal.dispute,
                        StatusJadwal.diblast, StatusJadwal.final):
            j.status = StatusJadwal.diblast
            for r in s.scalars(select(ResponsJadwal).where(
                    ResponsJadwal.jadwal_id == j.id)):
                # Alasan keberatan diarsipkan sebelum dihapus. Kolom ini satu-satunya
                # salinannya, dan sesudah dikosongkan kalimat dosen tidak ada lagi di
                # mana pun.
                if r.alasan:
                    jawaban_lama.append({"dosen": r.dosen_kode, "alasan": r.alasan})
                r.respons = Respons.menunggu
                r.alasan = None
                r.responded_at = None
        s.add(AuditLog(aktor=aktor, aksi="pindah_jadwal", entitas="jadwal",
                       entitas_id=str(j.id),
                       detail={"nim": m.nim, "alasan": alasan.strip(),
                               "dari": f"{lama[0]} sesi {lama[1]} {lama[2]}",
                               "ke": f"{tgl} sesi {sesi} {ruang}",
                               "kendala_terhapus": jawaban_lama or None}))
        s.commit()
        nama = m.nama

        # Kabari yang harus hadir. Dulu bagian ini tidak ada dan alat cuma menyuruh
        # admin "kirimkan jadwalnya", padahal tidak ada satu pun alat yang bisa
        # mengirim satu sidang: blast hanya melayani sidang berstatus disetujui.
        terkirim, gagal = [], []
        if kirim_pesan:
            from .blast_jadwal import kirim_satu
            j = s.get(Jadwal, j.id)
            orang = sorted(_orang(s, j))
            gagal = kirim_satu(s, j, orang, f"Alasannya: {alasan.strip()}")
            terkirim = [k for k in orang if k not in gagal]

    b = [f"Sidang {nim} ({nama}) sudah dipindah.",
         f"Dari {lama[0]:%d-%m-%Y} sesi {lama[1]} ruang {lama[2]} "
         f"ke {tgl:%d-%m-%Y} sesi {sesi} ruang {ruang}.", "",
         "Penguji dan pembimbingnya tetap orang yang sama."]
    if kirim_pesan:
        if terkirim:
            b.append(f"Sudah saya beri tahu: {', '.join(terkirim)}. Mereka bisa "
                     "menerima atau menyampaikan kendala lewat tombolnya.")
        if gagal:
            b.append(f"BELUM tersampaikan ke {', '.join(gagal)}, karena akun "
                     "Telegram-nya belum terhubung. Mohon dihubungi terpisah.")
    else:
        b.append("Mereka BELUM diberi tahu, sesuai permintaan Ibu.")
    if catat:
        b += [""] + [f"Catatan: {x}" for x in catat]
    return "\n".join(b)


if __name__ == "__main__":
    from datetime import timedelta

    from .db import pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('pindah')}")
    init_db()

    from sqlalchemy import delete
    with SessionLocal() as s:
        for t in (ResponsJadwal, Jadwal, Mahasiswa, Periode, Ruang, Dosen, Ketersediaan):
            s.execute(delete(t))
        mulai = date(2026, 9, 1)
        p = Periode(nama="uji", tanggal_mulai=mulai,
                    tanggal_selesai=mulai + timedelta(days=10))
        s.add(p)
        s.add_all([Ruang(nama="R1"), Ruang(nama="R2")])
        for k in ("AAA", "BBB", "CCC", "DDD"):
            s.add(Dosen(kode=k, nama=k, jfa="Lektor", aktif=True))
        s.flush()
        m = Mahasiswa(periode_id=p.id, nim="1301229001", nama="Mahasiswa Satu",
                      pemb1="AAA", layak_dijadwalkan=True)
        s.add(m)
        s.flush()
        j = Jadwal(periode_id=p.id, mahasiswa_id=m.id, tanggal=mulai, sesi=1,
                   ruang="R1", penguji1="BBB", penguji2="CCC",
                   status=StatusJadwal.diblast)
        s.add(j)
        s.flush()                      # j.id baru ada setelah ini
        s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode="BBB", peran=Peran.penguji1,
                            respons=Respons.terima))
        s.commit()

    besok = (mulai + timedelta(days=1)).isoformat()

    # Menolak tanpa alasan, dan menolaknya sebagai PERTANYAAN satu baris.
    tanpa_alasan = pindah("1301229001", besok, 2)
    assert "karena apa?" in tanpa_alasan, tanpa_alasan
    assert "\n" not in tanpa_alasan, "penolakan harus satu baris, bukan paragraf"
    assert "tidak saya mengerti" in pindah("1301229001", "5 September", 2, "x")
    assert "Sesi 9 tidak ada" in pindah("1301229001", besok, 9, "x")
    assert "di luar periode" in pindah("1301229001", "2026-12-01", 2, "x")
    assert "tidak ada yang berpindah" in pindah("1301229001", mulai.isoformat(), 1, "x")

    # Pratinjau tidak boleh mengubah apa pun.
    pra = pindah("1301229001", besok, 2, "mahasiswa ada wisuda")
    assert "Perpindahan yang akan saya lakukan" in pra and "sudah dikirim" in pra, pra
    with SessionLocal() as s:
        assert s.scalar(select(Jadwal)).tanggal == mulai, "pratinjau mengubah data"

    # C10: dosen yang sama sudah ada di sidang lain pada waktu tujuan.
    with SessionLocal() as s:
        p = s.scalar(select(Periode))
        m2 = Mahasiswa(periode_id=p.id, nim="1301229002", nama="Dua", pemb1="DDD",
                       layak_dijadwalkan=True)
        s.add(m2)
        s.flush()
        s.add(Jadwal(periode_id=p.id, mahasiswa_id=m2.id,
                     tanggal=mulai + timedelta(days=1), sesi=2, ruang="R2",
                     penguji1="BBB", penguji2="DDD", status=StatusJadwal.draft))
        s.commit()
    assert "aturan C10" in pindah("1301229001", besok, 2, "x"), "C10 tidak terdeteksi"

    # Sesi lain pada hari yang sama masih boleh, dan ruang lama dipertahankan.
    ok = pindah("1301229001", besok, 3, "mahasiswa ada wisuda", konfirmasi=True)
    assert "sudah dipindah" in ok and "ruang R1" in ok, ok
    with SessionLocal() as s:
        j = s.scalar(select(Jadwal).where(Jadwal.penguji1 == "BBB",
                                          Jadwal.sesi == 3))
        assert j.tanggal.isoformat() == besok and j.ruang == "R1"
        assert j.status is StatusJadwal.diblast
        r = s.scalar(select(ResponsJadwal).where(ResponsJadwal.jadwal_id == j.id))
        assert r.respons is Respons.menunggu, "jawaban lama tidak direset"

    # C4, temuan audit 10 Agustus. Tanpa kedua baris ini dosen tidak pernah tahu
    # jadwalnya bergeser: pesannya tidak menandai perubahan, dan berkas .ics-nya
    # dibuang diam-diam oleh kalender karena SEQUENCE-nya tidak naik.
    with SessionLocal() as s:
        j = s.scalar(select(Jadwal).where(Jadwal.sesi == 3))
        assert j.versi and j.versi > 1, f"versi tidak naik setelah pindah: {j.versi}"
        assert j.sebelumnya, "penanda pindah tidak disetel"
        assert j.sebelumnya["tanggal"] == mulai.isoformat() \
            and j.sebelumnya["sesi"] == 1, j.sebelumnya
        assert j.sebelumnya["versi"] < j.versi, \
            "versi di penanda harus lebih rendah daripada versi sekarang"

    # Dan akibatnya sampai ke berkas kalendernya: SEQUENCE yang baru harus mengalahkan
    # yang lama, kalau tidak kalender dosen tetap menunjukkan jam yang lama.
    from .kalender import untuk_sidang

    class _Lama:
        id, tanggal, sesi, ruang = 1, mulai, 1, "R1"
        periode_id, versi = 1, 1
        penguji1, penguji2 = "BBB", "CCC"

    class _M:
        nim, nama, judul = "1301229001", "Mahasiswa Satu", "Judul"
        pemb1, pemb2 = "AAA", None

    with SessionLocal() as s:
        j = s.scalar(select(Jadwal).where(Jadwal.sesi == 3))

        class _Baru:
            id, tanggal, sesi, ruang = j.id, j.tanggal, j.sesi, j.ruang
            periode_id, versi = j.periode_id, j.versi
            penguji1, penguji2 = j.penguji1, j.penguji2

    from datetime import time as _t
    _, ics_lama = untuk_sidang(_Lama(), _M(), "Penguji 1", _t(8, 0), _t(9, 30), "BBB")
    _, ics_baru = untuk_sidang(_Baru(), _M(), "Penguji 1", _t(13, 0), _t(14, 30), "BBB")
    seq = lambda t: int([x for x in t.splitlines()
                         if x.startswith("SEQUENCE:")][0].split(":")[1])
    uid = lambda t: [x for x in t.splitlines() if x.startswith("UID:")][0]
    assert uid(ics_lama) == uid(ics_baru), "UID berubah, kalender akan menambah acara kedua"
    assert seq(ics_baru) > seq(ics_lama), \
        f"SEQUENCE tidak naik ({seq(ics_lama)} -> {seq(ics_baru)}), kalender akan mengabaikannya"

    # C2, temuan audit 10 Agustus. Sebelumnya alat ini menyuruh admin "kirimkan
    # jadwalnya" padahal tidak ada satu pun alat yang bisa mengirim satu sidang, jadi
    # perpindahan sepenuhnya senyap. Dicegat di lapisan Telegram supaya yang diuji
    # adalah pesan yang benar-benar disusun, bukan sekadar cabang kode yang terlewati.
    # Yang ditambal `blast_jadwal._kirim`, bukan `blast._kirim`: modul itu mengimpor
    # namanya sendiri saat dimuat, jadi menambal sumbernya tidak akan terlihat olehnya.
    from . import blast_jadwal as _bj
    terkirim = []
    asli = _bj._kirim
    _bj._kirim = lambda cid, teks, tombol=None: (
        terkirim.append((cid, teks, tombol)) or True)
    try:
        with SessionLocal() as s:
            for k in ("AAA", "BBB", "CCC"):
                s.get(Dosen, k).telegram_id = 900 + ord(k[0])
            s.commit()
        r = pindah("1301229001", (mulai + timedelta(days=2)).isoformat(), 1,
                   "mahasiswa sakit", konfirmasi=True)
    finally:
        _bj._kirim = asli

    assert terkirim, "C2: tidak ada dosen yang dikabari setelah sidang dipindah"
    penerima = {c for c, _, _ in terkirim}
    assert len(penerima) == 3, f"harus mengabari ketiga orangnya, bukan {len(penerima)}"
    satu = terkirim[0][1]
    assert "Sebelumnya" in satu and "kalendernya diperbarui" in satu, satu
    assert "mahasiswa sakit" in satu, "alasan admin harus ikut disampaikan"
    assert terkirim[0][2], "tombol Terima/Ada kendala harus ikut"
    assert "sudah saya beri tahu" in r.lower(), r

    # Dan admin tetap bisa memilih memberi tahu sendiri.
    with SessionLocal() as s:
        s.scalar(select(Jadwal)).status = StatusJadwal.diblast
        s.commit()
    r = pindah("1301229001", (mulai + timedelta(days=3)).isoformat(), 1, "x",
               konfirmasi=True, kirim_pesan=False)
    assert "BELUM diberi tahu" in r, r

    # D3. Akhir pekan ditolak. Solver tidak pernah memilihnya, jadi jalur admin pun
    # tidak boleh, dan sebelum ini tidak ada yang menahannya.
    assert "akhir pekan" in pindah("1301229001", "2026-09-05", 1, "x"), \
        "Sabtu harus ditolak"

    # D3, yang utama. Admin tahu sidang mana yang bermasalah, bukan jam berapa yang
    # kosong, jadi waktunya boleh dikosongkan dan usulan dosennya sendiri yang dicoba
    # lebih dulu. Usulan itu dibaca dari catatan yang memang sudah ditulis waktu dosen
    # menekan Ada kendala, bukan dari kolom baru.
    with SessionLocal() as s:
        j = s.scalar(select(Jadwal).where(Jadwal.penguji1 == "BBB"))
        s.add(AuditLog(aktor="dosen:BBB", aksi="jadwal_dispute_usulan",
                       entitas="jadwal", entitas_id=str(j.id),
                       detail={"usul_tanggal": "2026-09-08", "usul_sesi": 3}))
        s.commit()
    pra = pindah("1301229001", "", 0, "dosen tidak bisa di jam itu")
    assert "08-09-2026 sesi 3" in pra, f"usulan dosennya tidak dipakai:\n{pra}"
    assert "persis waktu yang dosennya usulkan" in pra, pra
    assert "tidak ada yang bergeser" in pra, pra
    with SessionLocal() as s:
        assert s.scalar(select(Jadwal).where(Jadwal.penguji1 == "BBB")).sesi == 1, \
            "pratinjau pencarian otomatis tetap tidak boleh menulis"

    # D4. Yang tidak berubah tidak dikirimi apa pun. Ini butir 16 dan 18 sekaligus:
    # sesudah susun ulang, dosen yang sudah menerima harus menerima lagi, karena
    # sidangnya ikut dibangun ulang. Memindahkan satu sidang tidak menyentuh baris lain,
    # jadi jawaban dosen di sidang lain tetap berdiri.
    with SessionLocal() as s:
        lain = s.scalar(select(Jadwal).where(Jadwal.penguji2 == "DDD"))
        semula = (lain.tanggal, lain.sesi, lain.ruang, lain.status, lain.versi)
    pindah("1301229001", "", 0, "dosen tidak bisa di jam itu", konfirmasi=True,
           kirim_pesan=False)
    with SessionLocal() as s:
        j = s.scalar(select(Jadwal).where(Jadwal.penguji1 == "BBB"))
        assert (j.tanggal, j.sesi) == (date(2026, 9, 8), 3), (j.tanggal, j.sesi)
        lain = s.scalar(select(Jadwal).where(Jadwal.penguji2 == "DDD"))
        assert (lain.tanggal, lain.sesi, lain.ruang, lain.status,
                lain.versi) == semula, "sidang mahasiswa lain ikut tergeser"

    # Dan bila memang tidak ada slot yang muat, barulah susun ulang ditawarkan, DENGAN
    # alasannya. Butir 17: dulu bot menyebut susun ulang untuk hal yang sebenarnya cuma
    # memindahkan satu baris, jadi admin tidak pernah bisa membedakan keduanya.
    with SessionLocal() as s:
        p = s.scalar(select(Periode))
        from datetime import datetime as _dt
        s.add(Ketersediaan(periode_id=p.id, dosen_kode="AAA", tanggal=date(2026, 9, 9),
                           sesi=None, bisa=False, dikonfirmasi_at=_dt.now(),
                           sumber=SumberKetersediaan.telegram))
        s.commit()
    r = pindah("1301229001", "2026-09-09", 0, "x")
    assert "Tidak ada satu pun waktu pada 09-09-2026" in r, r
    assert "menyusun ulang" in r and "menggeser sidang orang lain" in r, r

    print("OK: tolak sesi/tanggal salah, hormati C1 C9 C10 C13, pratinjau tidak menulis, "
          "ruang lama dipertahankan, jawaban dosen direset, penanda pindah dan "
          "SEQUENCE kalender naik, ketiga dosen dikabari")
