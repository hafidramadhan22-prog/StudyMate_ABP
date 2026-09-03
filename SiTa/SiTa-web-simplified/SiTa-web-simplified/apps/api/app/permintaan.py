"""
The two lecturer questions besides availability (form columns 4 and 6).

The real form asks three things, not one. Besides "when can you not attend" it asks
which supervised students should be scheduled late because a paper acceptance is still
pending, and whether the lecturer wants a particular student on a particular date or
with a particular examiner.

Reading 386 real answers to the "request" box shows lecturers put three different
things in it: pinning a student to a date, asking for a named examiner, and plain
availability that leaked out of the box above. One box cannot separate those, so we
ask three separate questions and still store every answer verbatim.

Verbatim first, parsed second. A NIM or a date we can extract is a bonus; the sentence
itself is the record. Nothing a lecturer writes may be lost because our parser did not
understand it, because the admin has to act on it either way.
"""
from __future__ import annotations

import re
from datetime import date

from sqlalchemy import select

from .models import Dosen, JenisPermintaan, Mahasiswa, Periode, Permintaan

# NIM without word boundaries and without a fixed length, because the real sheet has
# both: "1301223368MUHAMAD AKMAL INSAN" glues a 10-digit NIM straight onto the name, and
# "103012480042" is the newer 12-digit form. A \b would refuse the first (digit next to a
# letter is no boundary) and \d{10} would refuse the second. Neither is a typo we may
# reject: the admin pastes cells exactly like this.
NIM_RE = re.compile(r"\d{9,13}")
KODE_RE = re.compile(r"\b([A-Z]{3})\b")

# Words that turn a suggested session into a required one (Iqbal, 11 August). "usul sesi
# 2" leaves the solver free; "harus sesi 2" does not.
#
# Deliberately small and deliberately biased towards NOT binding. This is a third layer
# of guessing on a path that already has two, and the two failure directions are not
# equal: reading a suggestion as a demand hands the solver a constraint nobody asked for
# and can make a week infeasible, while reading a demand as a suggestion costs the
# lecturer a session they wanted. The first is silent, the second is visible and can be
# fixed by the admin. So when in doubt, do not bind.
WAJIB_SESI = re.compile(
    r"\b(?:harus|wajib|hanya\s+bisa|cuma\s+bisa|hanya\s+di|cuma\s+di|"
    r"tidak\s+bisa\s+selain|nggak\s+bisa\s+selain|gabisa\s+selain)\b", re.I)


def sesi_diwajibkan(teks: str) -> int | None:
    """The session number the lecturer INSISTED on, or None when they only suggested one.

    The obligation word has to sit near the session mention, not merely somewhere in the
    sentence. "harus datang pagi, usul sesi 2" contains both and demands neither.
    """
    from .nlu.ketersediaan import SESI_RE
    for m in SESI_RE.finditer(teks or ""):
        angka = [x for x in m.groups() if x]
        # More than one session named means the lecturer offered a choice, and pinning
        # them to the first would be STRICTER than what they said. Left free.
        if len(angka) != 1:
            continue
        awal = max(0, m.start() - 40)
        w = WAJIB_SESI.search(teks[awal:m.start()])
        if not w:
            continue
        # The obligation word must attach to THIS session rather than to something
        # earlier. "harus datang pagi, usul sesi 2" contains both and demands neither,
        # so a comma or a softening word in between cancels it.
        antara = teks[awal + w.end():m.start()]
        if "," in antara or re.search(r"\b(usul|mohon|kalau|prefer)\b", antara, re.I):
            continue
        return int(angka[0])
    return None

TIDAK_ADA = ("-", "--", "tidak ada", "tidak", "tdk ada", "nihil", "belum ada", "kosong",
             "tidak ada.", "belum ada mahasiswa bimbingan", "belum ada mahasiswa",
             "aman", "none", "n/a", "na", "bebas", "belum")


def kosong(teks: str) -> bool:
    """Roughly a third of real answers mean "nothing to report"."""
    t = " ".join((teks or "").lower().split()).strip(".! ")
    return not t or t in TIDAK_ADA or len(t) <= 2


# Answers that carry a real constraint but not a date. In the corpus these are the
# largest group the parser cannot use, and they are not parser failures: no amount of NLU
# turns "please put my students on one day" into a set of blocked slots, because it is a
# preference about the shape of the schedule, not about a lecturer's calendar.
#
# Forcing them into dates is worse than admitting we cannot. Storing them verbatim for the
# admin is the honest handling, and it keeps the most sensitive sentences off any model.
MINTA = ("disatukan", "dikumpulkan", "dijadikan satu", "satu hari saja", "sehari saja",
         "berurutan", "longkap", "berdekatan", "tidak terpisah",
         "online", "daring", "offline", "onsite", "zoom", "hybrid",
         "prefer", "diutamakan", "diusahakan", "sebisanya", "kalau bisa di",
         "diinfokan", "dikabari", "diberi tahu", "mau plot", "minta penguji",
         "pascasarjana", "magister", "doktor")

# Kept apart because they need word boundaries: as bare substrings "s2" also fires on
# "kelas2" and "wfh" on nothing useful.
MINTA_KATA = re.compile(r"\b(s1|s2|s3|wfh|luring)\b", re.I)


def sepertinya_permintaan(teks: str) -> bool:
    """True when an unparsed answer is a request rather than a broken availability answer.

    Only consulted after the rules have already failed to find a date, so a sentence that
    contains both a date and a preference is still read as availability first.
    """
    t = " ".join((teks or "").lower().split())
    return any(k in t for k in MINTA) or bool(MINTA_KATA.search(t))


def _cari_tanggal(teks: str, p: Periode) -> date | None:
    from .nlu.ketersediaan import _tanggal
    tgl = _tanggal(teks, p.tanggal_mulai, p.tanggal_selesai)
    return tgl[0] if tgl else None


# "semua mahasiswa bimbingan saya", dan ejaannya yang meleset. Diukur di korpus: dari 538
# jawaban permintaan, hanya 31 persen menyebut NIM. Sisanya menyebut mahasiswanya dengan
# cara lain, dan yang paling sering adalah menunjuk seluruh bimbingannya sekaligus.
#
# Ini justru kasus yang TIDAK boleh diserahkan ke model. Siapa saja mahasiswa bimbingan
# seorang dosen adalah hal yang basis data kami tahu dengan pasti; model hanya bisa
# menebaknya. Menebak di sini berarti menaruh mahasiswa orang lain di tanggal yang
# diminta dosen ini.
SEMUA_BIMBINGAN = re.compile(
    r"\b(?:semua|seluruh|smua|sluruh|sema)\b[^.]{0,40}?"
    r"\b(?:bimbingan|mahasiswa|mahasiswea|mhs|anak\s*bimbing)\b", re.I)


def bimbingan(s, dosen_kode: str, p: Periode) -> list[str]:
    """NIM mahasiswa yang dibimbing dosen ini di periode berjalan."""
    return [n for (n,) in s.execute(
        select(Mahasiswa.nim).where(
            Mahasiswa.periode_id == p.id,
            (Mahasiswa.pemb1 == dosen_kode) | (Mahasiswa.pemb2 == dosen_kode))
        .order_by(Mahasiswa.nim))]


def catat(s, dosen_kode: str, p: Periode, jenis: JenisPermintaan,
          teks: str, nim: str | None = None,
          tanggal: date | None = None) -> list[Permintaan]:
    """Store the request, one row per student named in it.

    One row per NIM rather than one row per message, because the admin acts per student
    and the solver constrains per student. A lecturer listing two students waiting on a
    LoA is stating two facts, and a comma-joined string would only have to be split
    again by every reader.

    Unknown NIMs are stored too, not dropped. A NIM absent from the period data is a
    finding the admin needs (the student may not be in the sheet yet), and silently
    discarding it would make the bot the reason a student went unscheduled.
    """
    catatan = None
    if jenis is JenisPermintaan.plot_khusus:
        # Examiner codes, if the lecturer named any. Kept as a note rather than a
        # constraint: the solver has no rule for "this examiner please" yet, and
        # pretending otherwise would silently drop the request.
        # Dicocokkan ke tabel dosen, bukan disaring dengan daftar-larang. Daftar-larang
        # bertiga membuat teks pembungkus "[usulan pengganti, sidang 12] minta tolong ke
        # Pak Rio" menghasilkan "penguji diminta: PAK, RIO", dan PAK bukan siapa-siapa.
        # Daftar-larang selalu ketinggalan satu kata; daftar dosen tidak bisa.
        dikenal = {k for (k,) in s.execute(select(Dosen.kode))}
        kode = [k for k in KODE_RE.findall(teks.upper()) if k in dikenal]
        if kode:
            catatan = "penguji diminta: " + ", ".join(dict.fromkeys(kode))

    # A caller that already knows the student says so, instead of hoping the sentence
    # happens to mention a NIM. The dispute path does know it: the lecturer pressed the
    # button on ONE sitting, so `jadwal.mahasiswa_id` gives the NIM directly. Before this,
    # that path wrote the sitting id into the text, the NIM regex found nothing, and the
    # request was stored with nim=None. `tanggal_wajib` skips those, so a date that parsed
    # perfectly well was discarded and the bot asked the lecturer to type what it held.
    nim_list = [nim] if nim else list(dict.fromkeys(NIM_RE.findall(teks)))
    # Tidak ada NIM tapi menunjuk seluruh bimbingannya: dijawab dari basis data, bukan
    # ditebak. Tanpa ini kalimat sejelas "semua mahasiswa bimbingan saya di plot di
    # akhir" berakhir sebagai satu baris teks yang harus dikerjakan admin dengan tangan,
    # padahal maksudnya tidak ambigu sama sekali.
    if not nim_list and SEMUA_BIMBINGAN.search(teks):
        nim_list = bimbingan(s, dosen_kode, p)
        if nim_list:
            catatan = "; ".join(x for x in (
                catatan, f"dibaca sebagai seluruh {len(nim_list)} mahasiswa bimbingan "
                         f"{dosen_kode}") if x)
    nim_list = nim_list or [None]
    # A caller with a better answer says so. The dispute path has one: `usul_waktu` reads
    # only the text after a move marker, so it returns the date the lecturer wants to move
    # TO. Parsing here would return the first date in the sentence, which on "tidak bisa
    # tanggal 27, usul pindah ke 28" is the day they just refused.
    tgl = tanggal or _cari_tanggal(teks, p)
    # Only a session the lecturer INSISTED on. A suggestion is left free and reaches the
    # admin through the raw text instead.
    wajib_sesi = sesi_diwajibkan(teks)
    out = []
    for nim in nim_list:
        pr = Permintaan(periode_id=p.id, dosen_kode=dosen_kode, jenis=jenis,
                        teks_asli=teks[:1000], nim=nim, tanggal=tgl, catatan=catatan,
                        sesi_wajib=wajib_sesi)
        s.add(pr)
        out.append(pr)
    return out


def ringkas_untuk_dosen(s, prs: list[Permintaan] | Permintaan) -> str:
    """Echo back only what we actually understood, never more.

    The name is read from the period data, never from the lecturer's message. If the two
    disagree the sheet wins and the lecturer sees the sheet's version, which is exactly
    when a wrong NIM becomes visible instead of silently scheduling the wrong student.
    """
    if not isinstance(prs, list):
        prs = [prs]
    b = []
    for pr in prs:
        if not pr.nim:
            continue
        nama = s.scalar(select(Mahasiswa.nama).where(
            Mahasiswa.periode_id == pr.periode_id, Mahasiswa.nim == pr.nim))
        b.append(f"- {pr.nim} " + (nama if nama else
                                   "(NIM ini belum ada di data periode ini, "
                                   "mohon dicek kembali)"))
    satu = prs[0]
    if satu.tanggal:
        from .dosen_bot import tgl_id
        b.append(f"- Tanggal: {tgl_id(satu.tanggal)}")
    if satu.catatan:
        b.append(f"- {satu.catatan}")
    if not b:
        b.append("- Belum ada bagian yang dapat saya uraikan otomatis.")
    return "\n".join(b)


if __name__ == "__main__":
    # The shape a lecturer actually sends: cells pasted straight out of the spreadsheet,
    # NIM glued to the name, mixed 10 and 12 digit forms, one per line.
    asli = ("diplot akhir -> menunggu LoA\n"
            "103012480042MUHAMMAD FATHAN AKBAR\n"
            "1301223368MUHAMAD AKMAL INSAN")
    assert NIM_RE.findall(asli) == ["103012480042", "1301223368"], NIM_RE.findall(asli)
    assert NIM_RE.findall("Budi 1301220001 mohon diplot 5 Agustus") == ["1301220001"]
    # A year must never be read as a NIM.
    assert NIM_RE.findall("tidak bisa 5 Agustus 2026") == []

    assert sepertinya_permintaan("mohon jadwalnya disatukan di satu hari saja")
    assert sepertinya_permintaan("bisa, tapi online saja")
    assert sepertinya_permintaan("tidak diplot nguji S1, untuk S2 bersedia")
    assert not sepertinya_permintaan("tidak bisa 4 agustus"), "jawaban tanggal biasa"
    assert not sepertinya_permintaan("kelas2 pagi saya penuh"), "s2 kena di dalam kata"
    assert kosong("-") and kosong("tidak ada") and not kosong("1301223368")

    # "semua mahasiswa bimbingan saya" harus terjawab dari basis data, bukan ditebak.
    # Dari 538 jawaban permintaan sungguhan hanya 31 persen menyebut NIM, dan menunjuk
    # seluruh bimbingan sekaligus adalah cara yang paling sering dipakai sisanya.
    assert SEMUA_BIMBINGAN.search("semua mahasiswa bimbingan saya di plot di akhir")
    assert SEMUA_BIMBINGAN.search("semua mahasiswea bimbingan saya")     # salah ketik asli
    assert SEMUA_BIMBINGAN.search("disamakan saja harinya semua bimbingan saya")
    assert SEMUA_BIMBINGAN.search("Semua mhs bimbingan saya mohon di tanggal awal")
    # Tidak boleh kena pada kalimat yang bukan menunjuk bimbingan sendiri.
    assert not SEMUA_BIMBINGAN.search("semua tanggal saya bisa")
    assert not SEMUA_BIMBINGAN.search("bebas semua hari")

    from datetime import date as _date

    from .db import SessionLocal, init_db, pakai_db_uji
    from .models import Dosen, Mahasiswa as _M, Periode as _P
    print(f"basis data uji: {pakai_db_uji('permintaan')}")
    init_db()
    with SessionLocal() as s:
        s.add_all([Dosen(kode="AAA", nama="Dr. Andi", aktif=True),
                   Dosen(kode="BBB", nama="Budi", aktif=True)])
        p = _P(nama="uji", tanggal_mulai=_date(2026, 8, 24),
               tanggal_selesai=_date(2026, 8, 28))
        s.add(p)
        s.commit()
        for i in (1, 2, 3):
            s.add(_M(periode_id=p.id, nim=f"130122000{i}", nama=f"Mahasiswa {i}",
                     pemb1="AAA", layak_dijadwalkan=True))
        # Bimbingan dosen LAIN tidak boleh ikut terbawa.
        s.add(_M(periode_id=p.id, nim="1301229999", nama="Bukan bimbingan AAA",
                 pemb1="BBB", layak_dijadwalkan=True))
        s.commit()
        p = s.get(_P, p.id)
        prs = catat(s, "AAA", p, JenisPermintaan.tunggu_loa,
                    "semua mahasiswa bimbingan saya di plot di akhir")
        s.flush()
        assert [x.nim for x in prs] == ["1301220001", "1301220002", "1301220003"], \
            [x.nim for x in prs]
        assert "seluruh 3 mahasiswa bimbingan AAA" in prs[0].catatan, prs[0].catatan
        # Dan dosennya melihat siapa saja yang dipahami, bukan cuma diberi tahu "tercatat".
        rk = ringkas_untuk_dosen(s, prs)
        assert "Mahasiswa 1" in rk and "Bukan bimbingan" not in rk, rk
    print("OK, uji permintaan lulus")
