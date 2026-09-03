"""
End to end walk of alur-jadwal.md, from an empty database to an accepted schedule.

Every module has its own self-check, and all of them passing still proves nothing about
the order the stages run in. The bugs that actually cost time here were all seams: a
tool that refused something the previous step required, a status the next step could not
read, a command that stopped answering once the phase changed. Only a run of the whole
thing finds those.

No Telegram, no Google Sheets, no model. The sheet-facing stages are exercised by
calling the same functions with data built in memory, so this runs offline and cannot
touch the real spreadsheet.

Run:  python -m scripts.uji_alur
"""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import SessionLocal, init_db, pakai_db_uji  # noqa: E402


def bagian(n: int, judul: str) -> None:
    print(f"\n{'=' * 62}\n{n}. {judul}\n{'=' * 62}")


def main() -> None:
    print(f"basis data uji: {pakai_db_uji('alur')}")
    # A self-test must not reach a paid API: it would be slow, non-deterministic,
    # fail offline, and quietly spend money every time anyone runs the suite.
    os.environ["NLU_OFFLINE"] = "1"
    init_db()

    from app import verifikasi as V
    from app.blast import buka, reminder
    from app.blast import status as status_ketersediaan
    from app.blast_jadwal import kirim as blast_jadwal
    from app.blast_jadwal import status as status_jadwal
    from app.dosen_bot import tangani
    from app.importer import impor
    from app.models import (Dosen, Jadwal, Ketersediaan, Mahasiswa, Periode, Respons,
                            ResponsJadwal, StatusJadwal, StatusPeriode)
    from app.penjadwalan import jadwalkan
    from app.periode import urai_rentang
    from app.tulis_sheet import setujui
    from sqlalchemy import select

    # ---------------------------------------------------------------- stage 1
    bagian(1, "Inisiasi: admin menyebut rentang tanggal, lalu data diimpor")
    rentang = urai_rentang("periode sidang 3 sampai 7 agustus 2026")
    assert rentang == (date(2026, 8, 3), date(2026, 8, 7)), rentang
    print(f"rentang terurai: {rentang[0]} sampai {rentang[1]}")

    with SessionLocal() as s:
        p = Periode(nama="Uji Alur", tanggal_mulai=rentang[0],
                    tanggal_selesai=rentang[1])
        s.add(p)
        s.commit()
        pid = p.id

    # Six lecturers, enough that C2 (two examiners) and C11 (not your own supervisee)
    # are real constraints rather than trivially satisfied.
    kode = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
    jfa = ["Lektor", "Asisten Ahli", "Lektor Kepala", "Lektor", "Guru Besar", "Lektor"]
    dosen_rows = [{"KODE": k, "NAMA PEGAWAI FULL GELAR": f"Dosen {k}",
                   "Kelompok Keahlian Baru": "CITI", "PROGRAM STUDI": "S1 IF",
                   "JFA": j, "Email": f"{k.lower()}@example.ac.id"}
                  for k, j in zip(kode, jfa)]
    ruang = [["R-01"], ["R-02"]]
    # Kolom Skema ikut, dan sengaja tidak semua barisnya terisi. Kolomnya boleh
    # tidak ada sama sekali di sheet admin, jadi yang perlu dibuktikan dua duanya:
    # nilai yang ada sampai ke berkas SIPETA, dan yang kosong jatuh ke REGULER.
    hdr = ["No", "NIM", "Nama", "Dosen Wali", "Judul Tugas Akhir", "KK", "Prodi",
           "Pemb 1", "Pemb 2", "Calon Penguji 1", "Calon Penguji 2", "Calon Penguji 3",
           "Skema"]
    mhs = [[i, f"130122000{i}", f"Mahasiswa {i}", "AAA", "Judul", "CITI", "S1 IF",
            kode[i % 6], kode[(i + 1) % 6],
            kode[(i + 2) % 6], kode[(i + 3) % 6], kode[(i + 4) % 6],
            "HMS" if i == 1 else ""]
           for i in range(1, 9)]

    with SessionLocal() as s:
        r = impor(dosen_rows, [], ruang, hdr, mhs, s.get(Periode, pid), aktor="uji")
    print(r.pesan().split("\n\n")[0])
    assert r.dosen_masuk == 6 and r.mahasiswa_masuk == 8, r.pesan()

    # ---------------------------------------------------------------- stage 2
    bagian(2, "Blast ketersediaan, verifikasi dosen, jawaban, pengingat")
    print(buka(kirim=False, aktor="uji").split("\n")[0])

    UID = {k: 810000 + i for i, k in enumerate(kode)}
    for k in kode[:4]:                      # four link, two never do
        ok, _m = V.mulai(UID[k], k)
        assert ok, k
        with SessionLocal() as s:
            otp = s.get(V.Verifikasi, UID[k]).otp
        ok, m = V.periksa(UID[k], otp)
        assert ok, m
    print(f"{len(kode[:4])} dosen terverifikasi lewat OTP, 2 tidak pernah menautkan akun")

    # A code alone must still not be enough.
    with SessionLocal() as s:
        s.get(Dosen, "EEE").telegram_id = None
        s.commit()
    r = tangani(999111, "EEE")
    assert "verifikasi" in r.teks.lower(), r.teks
    with SessionLocal() as s:
        assert s.get(Dosen, "EEE").telegram_id is None
    print("kode dosen tanpa OTP: ditolak menaut, benar")

    tangani(UID["AAA"], "menu")
    tangani(UID["AAA"], "isi")
    r = tangani(UID["AAA"], "tidak bisa 5 agustus sesi 1 dan 2")
    assert "mohon dikoreksi" in r.teks.lower(), r.teks
    r = tangani(UID["AAA"], "ya")
    assert "sudah saya catat" in r.teks, r.teks
    with SessionLocal() as s:
        baris = s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "AAA",
            Ketersediaan.dikonfirmasi_at.is_not(None))).all()
        assert {b.sesi for b in baris} == {1, 2}, [b.sesi for b in baris]
    print("AAA menjawab lewat bot: 5 Agustus sesi 1 dan 2 tertutup")

    tangani(UID["BBB"], "isi")
    r = tangani(UID["BBB"], "bebas")
    assert "kapan saja" in r.teks, r.teks
    print("BBB menjawab bebas")

    sisa = reminder(kirim=False, aktor="uji")
    assert "CCC" in sisa and "DDD" in sisa and "BBB" not in sisa, sisa
    print("pengingat menyasar CCC dan DDD saja, BBB yang menjawab bebas tidak dikejar")
    assert "6 dosen aktif" in status_ketersediaan()

    # ---------------------------------------------------------------- stage 3
    bagian(3, "Penyusunan jadwal oleh solver, diperiksa pemeriksa independen")
    pesan = jadwalkan(aktor="uji")
    print(pesan.split("\n")[0])
    print(pesan.split("\n")[1])
    assert "0 pelanggaran" in pesan, pesan
    with SessionLocal() as s:
        jad = s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)).all()
        assert len(jad) == 8, len(jad)
        # The one thing the whole availability chain exists for.
        aaa = [j for j in jad if "AAA" in (j.penguji1, j.penguji2)]
        bentrok = [j for j in aaa if j.tanggal == date(2026, 8, 5) and j.sesi in (1, 2)]
        assert not bentrok, f"AAA dijadwalkan di waktu yang dia tutup: {bentrok}"
    print("tidak ada sidang AAA di 5 Agustus sesi 1 atau 2, ketersediaan dihormati")

    # ---------------------------------------------------------------- stage 4
    bagian(4, "Approval: tulis dulu, baru boleh disetujui")
    hasil = setujui(aktor="uji")
    assert "masih draft" in hasil, hasil
    print("setujui saat masih draft: ditolak, benar")

    with SessionLocal() as s:                 # stand in for tulis(): no Sheets here
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)):
            j.status = StatusJadwal.menunggu_approval
        s.commit()
    hasil = setujui(aktor="uji")
    assert "8 sidang disetujui" in hasil, hasil
    print(hasil.split("\n")[0])
    assert "Tidak ada sidang yang menunggu" in setujui(aktor="uji")
    print("setujui dua kali: ditolak, benar")

    # ---------------------------------------------------------------- stage 5
    bagian(5, "Blast jadwal ke dosen")
    pratinjau = blast_jadwal(kirim_pesan=False, aktor="uji")
    assert "Contoh pesan" in pratinjau, pratinjau
    print(pratinjau.split("\n")[0])
    print([x for x in pratinjau.split("\n") if "belum menghubungkan" in x][0].strip())

    with SessionLocal() as s:                 # stand in for Telegram delivery
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)):
            j.status = StatusJadwal.diblast
        s.get(Periode, pid).status = StatusPeriode.disetujui
        s.commit()

    # ---------------------------------------------------------------- stage 6
    bagian(6, "Dosen menerima, dan satu dosen menyampaikan kendala")
    with SessionLocal() as s:
        milik_aaa = s.scalars(select(ResponsJadwal).where(
            ResponsJadwal.dosen_kode == "AAA")).all()
        ids = [r.jadwal_id for r in milik_aaa]
        # NIM ikut di data tombol sejak audit 10 Agustus: id sidang dipakai ulang
        # setelah susun ulang, NIM tidak, jadi tombol basi bisa ditolak.
        nim_of = {i: s.get(Mahasiswa, s.get(Jadwal, i).mahasiswa_id).nim for i in ids}
    assert ids, "AAA harus punya peran di suatu sidang"

    r = tangani(UID["AAA"], f"terima:{ids[0]}:{nim_of[ids[0]]}")
    assert "sudah saya catat" in r.teks, r.teks
    print("AAA menerima sidang pertama")

    r = tangani(UID["AAA"], f"kendala:{ids[-1]}:{nim_of[ids[-1]]}")
    assert "kendalanya apa" in r.teks.lower(), r.teks
    r = tangani(UID["AAA"], "ada rapat fakultas mendadak, saya tidak bisa 6 agustus")
    assert "mohon dikoreksi" in r.teks.lower(), r.teks
    r = tangani(UID["AAA"], "ya")
    assert "teruskan ke admin" in r.teks, r.teks
    with SessionLocal() as s:
        rr = s.get(ResponsJadwal, milik_aaa[-1].id)
        assert rr.respons == Respons.dispute and "rapat fakultas" in rr.alasan
        assert s.get(Jadwal, ids[-1]).status == StatusJadwal.dispute
        baru = s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "AAA",
            Ketersediaan.tanggal == date(2026, 8, 6),
            Ketersediaan.dikonfirmasi_at.is_not(None))).all()
        assert baru, "kendala harus meninggalkan ketersediaan baru untuk penyusunan ulang"
    print("AAA menyampaikan kendala: alasannya tersimpan, 6 Agustus kini tertutup")

    st = status_jadwal()
    assert "menyampaikan kendala" in st
    print([x for x in st.split("\n") if "kendala" in x][0].strip())

    # ---------------------------------------------------------------- stage 7
    bagian(7, "Perintah dosen tetap hidup setelah pengumpulan ditutup")
    for perintah, tanda in (("/jadwal", "terjadwal pada"), ("/periode", "3 Agustus"),
                            ("/bantuan", "PANDUAN"), ("/siapa", "AAA"),
                            ("/admin", "admin prodi")):
        r = tangani(UID["AAA"], perintah)
        assert tanda in r.teks, (perintah, r.teks[:120])
        print(f"{perintah:10} dijawab")
    r = tangani(UID["AAA"], "/perintahngawur")
    assert "tidak saya kenali" in r.teks
    print("perintah tak dikenal ditolak, tidak diteruskan ke model")

    # ---------------------------------------------------------------- stage 8
    bagian(8, "Ekspor SIPETA, ujung seluruh proses")
    from app.ekspor import HEADER, sipeta

    # Satu sidang masih dispute dari tahap 6, jadi ekspor harus menolak. Ini justru
    # keadaan yang paling mungkin terjadi sungguhan: admin meminta ekspor sebelum semua
    # dosen menjawab, dan berkas SIPETA dibaca sebagai jadwal yang sudah pasti.
    pesan = sipeta(pid, aktor="uji")
    assert "dibatalkan" in pesan and "dispute" in pesan, pesan
    print("ekspor menolak selama masih ada kendala yang belum diselesaikan")

    with SessionLocal() as s:
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)):
            j.status = StatusJadwal.diterima
        s.commit()
        jumlah = len(s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)).all())

    import tempfile
    from pathlib import Path as _P
    tujuan = _P(tempfile.gettempdir()) / "uji-alur-sipeta.xlsx"
    pesan = sipeta(pid, aktor="uji", berkas=str(tujuan))
    assert f"{jumlah} sidang diekspor" in pesan, pesan
    assert "bukan bahwa SIPETA sudah menerimanya" in pesan, pesan

    import openpyxl
    isi = [list(r) for r in openpyxl.load_workbook(tujuan).active.iter_rows(values_only=True)]
    assert isi[0] == HEADER and len(isi) == jumlah + 1, (isi[0], len(isi))
    # Butir 3. Kolom Skema tidak pernah teruji sampai sini: generator dummy tidak
    # pernah menulisnya, jadi setiap baris SIPETA selalu REGULER dan tidak ada yang
    # tahu apakah nilai sungguhan akan sampai.
    kol = HEADER.index("Skema")
    skema = {r[0]: r[kol] for r in isi[1:]}
    assert skema.get("1301220001") == "HMS", f"skema tidak sampai ke SIPETA: {skema}"
    assert skema.get("1301220002") == "REGULER", (
        f"baris tanpa skema harus jatuh ke REGULER: {skema}")
    tujuan.unlink()
    with SessionLocal() as s:
        assert all(j.status == StatusJadwal.final for j in s.scalars(
            select(Jadwal).where(Jadwal.periode_id == pid)))
    print(f"{jumlah} sidang keluar sebagai berkas SIPETA, statusnya final")

    print(f"\n{'=' * 62}\nOK, seluruh alur Tahap 1 sampai 7 lulus\n{'=' * 62}")


if __name__ == "__main__":
    main()
