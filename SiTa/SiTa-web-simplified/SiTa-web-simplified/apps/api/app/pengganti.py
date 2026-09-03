"""
C17: a lecturer names their own replacement, and the admin applies it.

From the 4 August meeting (39:30), in Bu Lathifah's own example: "Pak Rifki tidak bisa,
minta tolong ke Pak Gama". This already happens between colleagues; the system's job is to
carry it, check it, and let the admin decide, not to pretend it never happens.

Two halves, and the second is the dangerous one.

READING the nomination is a convenience. The lecturer's sentence is stored verbatim
either way, so a missed name costs the admin a read, not a fact.

APPLYING it changes who sits in a room. So it goes through every hard rule the solver
would have enforced, and refuses with a reason rather than producing a schedule the
independent checker would reject. One sitting is swapped in place instead of re-solving
the period, because re-solving to honour one personal arrangement would move other
people's sittings for no reason they could ever be told.

The nominee is often NOT in the candidate list (C2). That is not a bug in the nomination;
it is what "minta tolong ke" means. It is reported to the admin as the deviation it is,
and she decides.
"""
from __future__ import annotations

import re

from sqlalchemy import select

from .db import SessionLocal
from .models import (AuditLog, CalonPenguji, Dosen, Jadwal, Ketersediaan, Mahasiswa,
                     Peran, Periode, Respons, ResponsJadwal, StatusJadwal)

# Phrases that hand a sitting to someone else. Each must be followed by a name, which is
# what keeps "tolong" alone from firing on every polite sentence.
MINTA_GANTI = re.compile(
    r"(?:minta\s+tolong|tolong\s+(?:digantikan|diganti|ke)|di\s*gantikan|digantikan|"
    r"diganti|diwakil(?:kan|i)|dititip(?:kan)?|titip\s+ke|dialihkan|"
    r"(?:bisa|boleh)\s+(?:diganti|digantikan)|mohon\s+diganti)"
    r"[^a-zA-Z]{0,4}(?:oleh|ke|kepada|sama|dengan)?\s*"
    r"(?:pak|bu|bapak|ibu|dr\.?|prof\.?|mas|mbak)?\s*"
    r"([A-Za-z][A-Za-z.\- ]{1,40})", re.I)

# Titles and academic suffixes, stripped before a name is compared. The lecturer master
# stores "RIO GUNTUR UTOMO, S.T., M.T., Ph.D." and a colleague writes "Pak Rio".
GELAR = re.compile(r"\b(?:prof|dr|drs|ir|s\.?t|s\.?si|s\.?kom|m\.?t|m\.?si|m\.?sc|"
                   r"m\.?kom|ph\.?d|se|mm|pak|bu|bapak|ibu|mas|mbak)\b\.?", re.I)

# Trailing filler the capture picks up after the name. Left in, they would be compared
# against lecturer names, and "saja" matching someone would be a very quiet disaster.
BUKAN_NAMA = {"saja", "aja", "dulu", "nya", "ya", "sih", "dong", "kah", "terima",
              "kasih", "mohon", "tolong", "untuk", "atau", "dan", "yang", "bisa"}


def _kata(nama: str) -> set[str]:
    """Name words worth matching on: no titles, no initials, nothing under three letters."""
    bersih = GELAR.sub(" ", (nama or "").lower())
    return {w for w in re.split(r"[^a-z]+", bersih)
            if len(w) >= 3 and w not in BUKAN_NAMA}


# Time words, because "diganti" means two different things in Indonesian: replacing a
# PERSON and changing a THING. MINTA_GANTI only knows the first, so "mohon diganti ke hari
# jumat 28 agustus" captured "hari jumat" as somebody's name, and the lecturer was told
# "I cannot work out who hari jumat is". They had written a perfectly clear sentence.
#
# A closed class, not an arbitrary blocklist. Day names are reused from the availability
# parser rather than retyped, because a second copy would drift from the one that matters.
#
# This is only ever the SECOND test. A phrase that resolves to a real lecturer is a name
# whatever words it contains, which is what protects "Pak Hari": a genuine Indonesian
# given name that also means "day". Only lecturers in the master can stand in, so a match
# against that table is the strongest evidence available.
WAKTU = re.compile(
    r"\b(?:hari|tanggal|tgl|minggu|pekan|bulan|besok|lusa|depan|berikutnya|besoknya|"
    r"awal|akhir|pagi|siang|sore|petang|malam|sesi|jam|pukul)\b", re.I)


def sebut_waktu(frasa: str) -> bool:
    """Whether a captured phrase is a time expression rather than a person."""
    from .nlu.ketersediaan import HARI_RE
    return bool(HARI_RE.search(frasa or "") or WAKTU.search(frasa or ""))


def cari_dosen(s, teks: str, kecuali: set[str] = frozenset()) -> tuple[list[str], str]:
    """Resolve a written name to lecturer codes. Returns (codes, what was read).

    Returns every match rather than the best one. Two lecturers sharing a name is not
    something to resolve by guessing: the admin is shown both and picks. A guess here
    puts the wrong person in a room.
    """
    m = MINTA_GANTI.search(teks or "")
    if not m:
        return [], ""
    sebut = m.group(1).strip(" .,-")
    kunci = _kata(sebut)
    if not kunci:
        return [], sebut
    # Any word of the phrase may be the code itself: colleagues write "digantikan GMO"
    # as readily as "minta tolong ke Pak Rio".
    token = {w.upper() for w in re.split(r"[^A-Za-z]+", sebut) if len(w) == 3}
    cocok = []
    for d in s.scalars(select(Dosen).where(Dosen.aktif.is_(True))):
        if d.kode in kecuali:
            continue
        if d.kode in token or kunci & _kata(d.nama):
            cocok.append(d.kode)
    return cocok, sebut


def periksa(s, j: Jadwal, lama: str, baru: str) -> list[str]:
    """Every reason this swap must not happen. Empty list means it is safe.

    Deliberately the same rules the solver enforces, checked here because this path
    never goes through the solver. Skipping any of them would produce a sitting the
    independent checker would reject, stored as if it were valid.
    """
    salah = []
    m = s.get(Mahasiswa, j.mahasiswa_id)
    d = s.get(Dosen, baru)
    if not d or not d.aktif:
        return [f"{baru} tidak ada di daftar dosen aktif."]
    if baru == lama:
        salah.append("Penggantinya orang yang sama dengan yang diganti.")
    if lama not in (j.penguji1, j.penguji2):
        salah.append(f"{lama} bukan penguji sidang ini.")
    # C11: never the student's own supervisor.
    if baru in (m.pemb1, m.pemb2):
        salah.append(f"{baru} pembimbing {m.nim} sendiri, tidak boleh menguji (C11).")
    if baru in (j.penguji1, j.penguji2):
        salah.append(f"{baru} sudah menjadi penguji di sidang ini.")

    # C10: not already in another sitting at the same time. Supervising counts, because
    # a supervisor has to be in that room too.
    bentrok = []
    for lain in s.scalars(select(Jadwal).where(
            Jadwal.periode_id == j.periode_id, Jadwal.tanggal == j.tanggal,
            Jadwal.sesi == j.sesi, Jadwal.id != j.id)):
        m2 = s.get(Mahasiswa, lain.mahasiswa_id)
        if baru in (lain.penguji1, lain.penguji2, m2.pemb1, m2.pemb2):
            bentrok.append(m2.nim)
    if bentrok:
        salah.append(f"{baru} sudah ada di sidang lain pada waktu yang sama "
                     f"({', '.join(bentrok)}), aturan C10.")

    # C1: not on a slot they have declared closed.
    tutup = s.scalars(select(Ketersediaan).where(
        Ketersediaan.periode_id == j.periode_id, Ketersediaan.dosen_kode == baru,
        Ketersediaan.tanggal == j.tanggal, Ketersediaan.bisa.is_(False),
        Ketersediaan.dikonfirmasi_at.is_not(None))).all()
    if any(k.sesi is None or k.sesi == j.sesi for k in tutup):
        salah.append(f"{baru} menyatakan tidak bisa pada {j.tanggal} sesi {j.sesi} "
                     "(aturan C1). Menempatkannya di situ berarti mengabaikan "
                     "jawabannya sendiri.")

    # C3 applies only to Examiner 1, so it is checked only when that is the seat.
    if lama == j.penguji1:
        # The solver's own rank table, imported rather than retyped: a second copy
        # would drift, and the drift would seat someone the solver would have refused.
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solver"))
        from penjadwal.solver import JFA_URUT
        peringkat = JFA_URUT.get((d.jfa or "").strip().lower())
        if peringkat is None:
            salah.append(f"JFA {baru} tidak diketahui, jadi syarat Penguji 1 "
                         "(minimal Asisten Ahli) tidak bisa dipastikan (C3).")
        elif peringkat < JFA_URUT["asisten ahli"]:
            salah.append(f"JFA {baru} di bawah Asisten Ahli, tidak memenuhi syarat "
                         "Penguji 1 (C3).")
    return salah


def catatan(s, j: Jadwal, baru: str) -> list[str]:
    """Things the admin should know but that do not forbid the swap."""
    catat = []
    calon = {c for (c,) in s.execute(select(CalonPenguji.dosen_kode).where(
        CalonPenguji.mahasiswa_id == j.mahasiswa_id))}
    if baru not in calon:
        m = s.get(Mahasiswa, j.mahasiswa_id)
        catat.append(f"{baru} TIDAK ada di daftar calon penguji {m.nim} yang disusun "
                     "KK (aturan C2). Ini memang yang terjadi kalau dosen menitipkan "
                     "ke rekannya sendiri, tapi keputusannya di Ibu.")
    return catat


def ganti(jadwal_id: int, lama: str, baru: str, konfirmasi: bool = False,
          kirim_pesan: bool = True, aktor: str = "admin") -> str:
    """Swap one examiner on one sitting. Nothing is written unless konfirmasi is True."""
    lama, baru = (lama or "").strip().upper(), (baru or "").strip().upper()
    with SessionLocal() as s:
        j = s.get(Jadwal, jadwal_id)
        if not j:
            return f"Sidang nomor {jadwal_id} tidak ada."
        m = s.get(Mahasiswa, j.mahasiswa_id)
        salah = periksa(s, j, lama, baru)
        if salah:
            return (f"Penggantian {lama} dengan {baru} pada sidang {m.nim} TIDAK bisa "
                    "dilakukan:\n\n" + "\n".join(f"- {x}" for x in salah))
        catat = catatan(s, j, baru)

        peran = Peran.penguji1 if lama == j.penguji1 else Peran.penguji2
        panel_lama = (j.penguji1, j.penguji2)
        if not konfirmasi:
            b = [f"Penggantian yang akan saya lakukan pada sidang {m.nim} "
                 f"({m.nama}):", "",
                 f"- {j.tanggal:%d-%m-%Y} sesi {j.sesi}, ruang {j.ruang}",
                 f"- {'Penguji 1' if peran is Peran.penguji1 else 'Penguji 2'}: "
                 f"{lama} diganti {baru}", "",
                 "Sudah diperiksa: tidak bentrok jadwal, bukan pembimbing sendiri, "
                 "tidak menabrak ketersediaan penggantinya."]
            if catat:
                b += ["", "Perlu Ibu ketahui:"] + [f"- {x}" for x in catat]
            b.append("\nJadwalnya tidak berubah waktu maupun ruangnya, hanya pengujinya. "
                     "Bila sudah benar, konfirmasikan.")
            return "\n".join(b)

        # The sitting keeps its slot; only the seat changes. Its status goes back to
        # awaiting the new examiner's answer, because nobody has asked them yet.
        if peran is Peran.penguji1:
            j.penguji1 = baru
        else:
            j.penguji2 = baru
        # Panel berubah, jadi ini perubahan yang dosen lain berhak lihat sebagai
        # perubahan, dan berkas .ics-nya harus mengalahkan yang lama. `versi` adalah
        # SEQUENCE di berkas itu, dan kalender mengabaikan pembaruan yang nomornya
        # tidak lebih tinggi. Waktu dan ruangnya sengaja disalin apa adanya: yang
        # bergeser memang cuma orangnya.
        j.sebelumnya = {"tanggal": j.tanggal.isoformat(), "sesi": j.sesi,
                        "ruang": j.ruang, "penguji1": panel_lama[0],
                        "penguji2": panel_lama[1], "versi": j.versi or 0}
        j.versi = (j.versi or 0) + 1
        for r in s.scalars(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id == j.id, ResponsJadwal.dosen_kode == lama)):
            s.delete(r)
        s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode=baru, peran=peran,
                            respons=Respons.menunggu))
        # AFTER the rows change, not before: the status follows from the answers that
        # remain. Deciding it first forced `diblast` even when a SECOND examiner still
        # had an objection standing, which hid that objection from every admin tool.
        from .status_jadwal import perbarui
        perbarui(s, j)
        s.add(AuditLog(aktor=aktor, aksi="ganti_penguji", entitas="jadwal",
                       entitas_id=str(j.id),
                       detail={"nim": m.nim, "dari": lama, "ke": baru,
                               "peran": peran.value}))
        s.commit()
        tgl, sesi, ruang = j.tanggal, j.sesi, j.ruang

        # Yang MASUK dikabari, karena dia belum tahu sama sekali. Yang KELUAR juga,
        # karena dia mungkin masih memblokir jam itu di kalendernya untuk sidang yang
        # tidak lagi jadi tanggung jawabnya. Sebelum ini keduanya tidak dikabari dan
        # tidak ada alat yang bisa mengabari, meski pesan di bawah menyuruh admin
        # "kirimkan jadwalnya".
        gagal = []
        if kirim_pesan:
            from .blast import _kirim
            from .blast_jadwal import kirim_satu
            j = s.get(Jadwal, j.id)
            gagal = kirim_satu(s, j, [baru],
                               f"Bapak/Ibu menggantikan {lama} sebagai "
                               f"{'Penguji 1' if peran is Peran.penguji1 else 'Penguji 2'}.")
            d_lama = s.get(Dosen, lama)
            if d_lama and d_lama.telegram_id:
                _kirim(d_lama.telegram_id,
                       f"Bapak/Ibu tidak lagi menjadi penguji sidang {m.nama} "
                       f"({m.nim}) pada {tgl:%d-%m-%Y} sesi {sesi}. "
                       f"Penggantinya {baru}. Jamnya bisa dilepas dari kalender "
                       "Bapak/Ibu.")

    b = [f"Penguji sidang {m.nim} sudah diganti: {lama} menjadi {baru}.",
         f"Waktu dan ruangnya tetap: {tgl:%d-%m-%Y} sesi {sesi}, ruang {ruang}."]
    if kirim_pesan and not gagal:
        b += ["", f"{baru} sudah saya beri tahu dan bisa menerima atau menyampaikan "
                  f"kendala lewat tombolnya. {lama} juga sudah diberi tahu bahwa "
                  "jamnya bisa dilepas."]
    elif kirim_pesan:
        b += ["", f"{baru} BELUM tersampaikan karena akun Telegram-nya belum "
                  "terhubung. Mohon dihubungi terpisah."]
    else:
        b += ["", f"{baru} belum diberi tahu, sesuai permintaan Ibu."]
    if catat:
        b += [""] + [f"Catatan: {x}" for x in catat]
    return "\n".join(b)


def naikkan_pemb2(nim: str, konfirmasi: bool = False, aktor: str = "admin") -> str:
    """C4. Pembimbing 2 takes the Pembimbing 1 seat for this defence.

    Iqbal, 4 August: when Pembimbing 1 genuinely cannot attend, Pembimbing 2 stands in as
    Pembimbing 1 at the sitting. This started life as a solver relaxation and was moved
    out of the solver deliberately: what changes is not who sits in the room but **who is
    recorded as Pembimbing 1**, and that shifts a person's formal role on the record of
    the defence. A solver is not allowed to decide that quietly.

    The two are swapped rather than one being overwritten, so the original Pembimbing 1
    stays on the record as Pembimbing 2 instead of disappearing from the student's file.
    """
    nim = (nim or "").strip()
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                             Mahasiswa.nim == nim))
        if not m:
            return f"NIM {nim} tidak ada di periode ini."
        if not m.pemb2:
            return (f"{nim} ({m.nama}) tidak punya Pembimbing 2, jadi tidak ada yang "
                    "bisa naik menggantikan Pembimbing 1.")
        if m.pemb1 == m.pemb2:
            return f"{nim} Pembimbing 1 dan 2 orang yang sama, tidak ada yang berubah."

        lama1, lama2 = m.pemb1, m.pemb2
        j = s.scalar(select(Jadwal).where(Jadwal.mahasiswa_id == m.id))
        halangan = []
        if j:
            # The new Pembimbing 1 must actually be able to attend the slot that already
            # exists, or the swap trades one absent supervisor for another.
            tutup = s.scalars(select(Ketersediaan).where(
                Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == lama2,
                Ketersediaan.tanggal == j.tanggal, Ketersediaan.bisa.is_(False),
                Ketersediaan.dikonfirmasi_at.is_not(None))).all()
            if any(k.sesi is None or k.sesi == j.sesi for k in tutup):
                halangan.append(f"{lama2} menyatakan tidak bisa pada {j.tanggal} "
                                f"sesi {j.sesi}, jadi menaikkannya cuma memindahkan "
                                "masalahnya.")
            for lain in s.scalars(select(Jadwal).where(
                    Jadwal.periode_id == p.id, Jadwal.tanggal == j.tanggal,
                    Jadwal.sesi == j.sesi, Jadwal.id != j.id)):
                m2 = s.get(Mahasiswa, lain.mahasiswa_id)
                if lama2 in (lain.penguji1, lain.penguji2, m2.pemb1):
                    halangan.append(f"{lama2} sudah ada di sidang {m2.nim} pada jam "
                                    "yang sama (C10).")
        if halangan:
            return (f"{lama2} tidak bisa naik jadi Pembimbing 1 untuk {nim}:\n\n"
                    + "\n".join(f"- {x}" for x in halangan))

        if not konfirmasi:
            b = [f"Untuk {m.nim} ({m.nama}):", "",
                 f"- Pembimbing 1: {lama1} menjadi {lama2}",
                 f"- Pembimbing 2: {lama2} menjadi {lama1}", ""]
            if j:
                b.append(f"Sidangnya tetap {j.tanggal:%d-%m-%Y} sesi {j.sesi} ruang "
                         f"{j.ruang}, dan {lama2} memang bisa hadir di situ.")
            b.append("Yang berubah bukan siapa yang duduk di ruangan, tapi siapa yang "
                     "TERCATAT sebagai Pembimbing 1 di sidang ini. Karena itu saya "
                     "tidak melakukannya sendiri.")
            b.append("\nBila sudah benar, konfirmasikan.")
            return "\n".join(b)

        m.pemb1, m.pemb2 = lama2, lama1
        if j:
            for r in s.scalars(select(ResponsJadwal).where(
                    ResponsJadwal.jadwal_id == j.id,
                    ResponsJadwal.dosen_kode.in_([lama1, lama2]))):
                r.peran = Peran.pemb1 if r.dosen_kode == lama2 else Peran.pemb2
        s.add(AuditLog(aktor=aktor, aksi="pemb2_naik", entitas="mahasiswa",
                       entitas_id=m.nim,
                       detail={"pemb1_lama": lama1, "pemb1_baru": lama2}))
        s.commit()
    return (f"{nim}: {lama2} sekarang tercatat sebagai Pembimbing 1, dan {lama1} "
            f"sebagai Pembimbing 2.\n\n"
            "Sidangnya tidak dipindahkan. Bila Ibu ingin jadwalnya disusun ulang "
            "sekarang ketersediaannya berubah, jalankan penyusunan seperti biasa.")


if __name__ == "__main__":
    from datetime import date

    from sqlalchemy import delete

    from .db import init_db, pakai_db_uji
    from .models import Ruang
    print(f"basis data uji: {pakai_db_uji('pengganti')}")
    init_db()

    with SessionLocal() as s:
        for t in (ResponsJadwal, Jadwal, CalonPenguji, Mahasiswa, Periode, Ruang, Dosen):
            s.execute(delete(t))
        s.add_all([
            Dosen(kode="AAA", nama="Dr. ANDI PRATAMA, S.T., M.T.", aktif=True,
                  jfa="Lektor"),
            Dosen(kode="BBB", nama="BUDI SANTOSO, M.T.", aktif=True, jfa="Lektor"),
            Dosen(kode="GMO", nama="RIO GUNTUR UTOMO, S.T., M.T., Ph.D.", aktif=True,
                  jfa="Lektor"),
            Dosen(kode="NJD", nama="NANDA JAYA, S.Kom.", aktif=True, jfa="NJAD"),
            Dosen(kode="SBK", nama="SIBUK SELALU, M.T.", aktif=True, jfa="Lektor"),
            Dosen(kode="BSY", nama="BENAR SIBUK, M.T.", aktif=True, jfa="Lektor"),
        ])
        s.add(Ruang(nama="R1", aktif=True))
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7))
        s.add(p)
        s.commit()
        m = Mahasiswa(periode_id=p.id, nim="1301220001", nama="Mahasiswa Satu",
                      pemb1="AAA", layak_dijadwalkan=True)
        m2 = Mahasiswa(periode_id=p.id, nim="1301220002", nama="Mahasiswa Dua",
                       pemb1="AAA", layak_dijadwalkan=True)
        s.add_all([m, m2])
        s.commit()
        s.add(CalonPenguji(mahasiswa_id=m.id, dosen_kode="BBB", urutan=0))
        j = Jadwal(periode_id=p.id, mahasiswa_id=m.id, tanggal=date(2026, 8, 5), sesi=1,
                   ruang="R1", penguji1="BBB", penguji2="GMO",
                   status=StatusJadwal.diterima)
        # Sidang lain di jam yang sama, dipakai untuk menguji bentrok C10.
        j2 = Jadwal(periode_id=p.id, mahasiswa_id=m2.id, tanggal=date(2026, 8, 5),
                    sesi=1, ruang="R1", penguji1="SBK", penguji2="BSY",
                    status=StatusJadwal.diterima)
        s.add_all([j, j2])
        s.commit()
        jid = j.id

        # Membaca nama dari kalimat asli Bu Lathifah.
        kode, sebut = cari_dosen(s, "saya tidak bisa, minta tolong ke Pak Rio")
        assert kode == ["GMO"] and "rio" in sebut.lower(), (kode, sebut)
        assert cari_dosen(s, "besok saya ada rapat, tolong dijadwalkan ulang")[0] == [], \
            "kalimat tanpa nama tidak boleh menghasilkan pengganti"
        assert cari_dosen(s, "digantikan GMO saja")[0] == ["GMO"]

    # Empat penolakan, dan keempatnya aturan keras yang sama dengan yang dijaga solver.
    assert "pembimbing" in ganti(jid, "BBB", "AAA")           # C11
    assert "sidang lain pada waktu yang sama" in ganti(jid, "BBB", "SBK")   # C10
    assert "Asisten Ahli" in ganti(jid, "BBB", "NJD")          # C3, kursi Penguji 1
    assert "sudah menjadi penguji" in ganti(jid, "BBB", "GMO")

    # NJAD boleh jadi Penguji 2, karena C3 hanya mengikat kursi Penguji 1.
    pratinjau = ganti(jid, "GMO", "NJD")
    assert "akan saya lakukan" in pratinjau, pratinjau
    assert "TIDAK ada di daftar calon penguji" in pratinjau, "C2 harus disebut"

    hasil = ganti(jid, "GMO", "NJD", konfirmasi=True, aktor="uji")
    assert "sudah diganti" in hasil, hasil
    with SessionLocal() as s:
        jj = s.get(Jadwal, jid)
        assert jj.penguji2 == "NJD" and jj.penguji1 == "BBB", (jj.penguji1, jj.penguji2)
        assert (jj.tanggal, jj.sesi, jj.ruang) == (date(2026, 8, 5), 1, "R1"), \
            "waktu dan ruang tidak boleh ikut berubah"
        kode = {r.dosen_kode for r in s.scalars(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid))}
        assert kode == {"NJD"} and "GMO" not in kode, kode
    print("OK, C17: nama terbaca, empat aturan keras menolak, penggantian sah tersimpan")

    # C4 (item 2.17). Yang berubah bukan siapa yang duduk di ruangan, tapi siapa yang
    # tercatat sebagai Pembimbing 1.
    assert "tidak punya Pembimbing 2" in naikkan_pemb2("1301220001")
    # SBK menguji di sidang LAIN pada jam yang sama, jadi menaikkannya cuma memindah
    # masalahnya ke orang berikutnya.
    with SessionLocal() as s:
        mm = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "1301220001"))
        mm.pemb2 = "SBK"
        s.commit()
    assert "sudah ada di sidang" in naikkan_pemb2("1301220001")

    # GMO sudah dikeluarkan dari sidang ini oleh uji C17 di atas, jadi ia bebas.
    with SessionLocal() as s:
        mm = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "1301220001"))
        mm.pemb2 = "GMO"
        s.commit()
    pratinjau = naikkan_pemb2("1301220001")
    assert "TERCATAT sebagai Pembimbing 1" in pratinjau, pratinjau
    hasil = naikkan_pemb2("1301220001", konfirmasi=True, aktor="uji")
    assert "sekarang tercatat sebagai Pembimbing 1" in hasil, hasil
    with SessionLocal() as s:
        mm = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "1301220001"))
        # Ditukar, bukan ditimpa: pembimbing lama tetap ada di berkas mahasiswanya.
        assert (mm.pemb1, mm.pemb2) == ("GMO", "AAA"), (mm.pemb1, mm.pemb2)
    print("OK, C4: Pembimbing 2 naik jadi Pembimbing 1, dan yang lama tidak hilang")
