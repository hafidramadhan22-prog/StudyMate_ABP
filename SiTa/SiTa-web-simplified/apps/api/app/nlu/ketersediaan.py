"""
Rule-based availability parser (stage 2, SPEC A-03 and A-04).

Rules first, model second. Everything this file handles is deterministic, auditable,
and never leaves the machine. Only what it cannot handle goes to an LLM. The share it
handles is therefore both an accuracy number and a privacy number, which is why
`ukur_korpus.py` reports it.

We do not read sentences, we scan signals: dates, month names, weekday names, clock
times, session numbers, and polarity. Words in between are ignored on purpose. Trying
to understand the sentence is what an LLM is for.

Two rules that matter more than the parsing itself.

Polarity is not fixed. Most lecturers say when they CANNOT attend, but a real answer in
the corpus reads "BISA: waktu 8.00-11.30", meaning only then. Reading that backwards
would block the wrong sessions, so polarity is detected per segment, and when it is
unclear the whole answer is handed to the model rather than guessed.

Coverage is asymmetric on purpose. For "cannot", a session counts as blocked if it
OVERLAPS the stated range at all. For "can", a session counts as available only if it
sits ENTIRELY inside. Both err toward marking a lecturer unavailable, because
scheduling someone who cannot come is worse than missing a slot they could have taken.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, time, timedelta

# Session times seeded in db.py. Kept here as a constant only for range mapping; the
# database remains the source of truth. TANYA-7 once disputed session 3; settled
# 31 July at 13.00-14.30.
SESI = {1: (time(8, 0), time(9, 30)), 2: (time(10, 0), time(11, 30)),
        3: (time(13, 0), time(14, 30)), 4: (time(15, 0), time(16, 30))}

HARI = {"senin": 0, "selasa": 1, "rabu": 2, "kamis": 3, "jumat": 4, "jum'at": 4,
        "jumaat": 4, "sabtu": 5, "minggu": 6, "ahad": 6}

# Time of day, mapped onto the four sessions. Measured on the real form: 91 of 951
# answers say pagi, siang, or sore, and every one of them used to be read as the WHOLE
# DAY. That direction is the safe one — nobody gets scheduled when they cannot attend —
# but it throws away sessions the lecturer never closed, and with a period already too
# short to fit everyone, thrown-away sessions are not free.
#
# Boundaries follow the session clock, not the dictionary: session 2 starts at 10.00 and
# is still morning, session 3 at 13.00 is siang, session 4 at 15.00 is sore.
WAKTU_HARI = {"pagi": (1, 2), "siang": (3,), "sore": (4,), "petang": (4,)}
WAKTU_RE = re.compile(r"\b(pagi|siang|sore|petang)\b", re.I)

# "Selamat pagi." and "Pagi Rena." are greetings, not availability. Both appear in the
# real corpus, and one of them is followed by "saya ikut saja pengaturan jadwal dari
# prodi" — reading its "pagi" as a constraint would close two sessions on a lecturer who
# had just said yes to everything.
SAPAAN_WAKTU = re.compile(r"(?:^|[.!?]\s*)(?:selamat\s+)?(?:pagi|siang|sore)\b"
                          r"(?:\s+[A-Z][a-z]+)?[.,!]?", re.I)

# Built from the table above so the two can never drift apart. Used to tell a
# whole-period answer from one that names particular days.
HARI_RE = re.compile(r"\b(?:" + "|".join(sorted(HARI, key=len, reverse=True)) + r")\b",
                     re.I)

BULAN = {"januari": 1, "january": 1, "jan": 1, "februari": 2, "february": 2, "feb": 2,
         "maret": 3, "march": 3, "mar": 3, "april": 4, "apr": 4, "mei": 5, "may": 5,
         "juni": 6, "june": 6, "jun": 6, "juli": 7, "july": 7, "jul": 7,
         "agustus": 8, "august": 8, "agu": 8, "agt": 8, "aug": 8,
         "september": 9, "sep": 9, "sept": 9, "oktober": 10, "october": 10, "okt": 10,
         "oct": 10, "november": 11, "nov": 11, "desember": 12, "december": 12, "des": 12,
         "dec": 12}

# "no constraint at all" answers. 64 of the corpus answers are literally "-".
BEBAS = ("-", "--", "aman", "amanos", "bebas", "bisa", "tidak ada", "tdk ada", "nihil",
         "kosong", "free", "flexible", "fleksibel", "semua bisa", "kapan saja",
         "kapan pun", "tidak ada kendala", "siap", "ok", "oke", "n/a", "na", "none")

# The tuple above is matched against the WHOLE answer, so it only ever caught bare
# replies. "Bisa diplot kapanpun", "Bisa semua insyaAllah" and "Bebass" all fell through
# and the lecturer was asked to write it again, having already been perfectly clear.
BEBAS_RE = re.compile(
    r"\b(?:bebas+|kapan\s*pun|kapanpun|kapan\s*saja|semua\s*(?:bisa|hari|tanggal)|"
    r"bisa\s*semua|semuanya|fleksibel|flexible|available|free|nihil|kosong|"
    r"tidak\s*ada\s*kendala|tanpa\s*kendala|all\s*day|mengikuti|menyesuaikan|"
    r"ikut\s*(?:saja|jadwal|prodi|ploting|plotting)|terserah|monggo|mangga|"
    r"silakan\s*(?:jadwalkan|diplot)|silahkan\s*jadwalkan|bisa\s*diplot|dapat\s*diplot|"
    r"tiap\s*hari\s*bisa|setiap\s*hari\s*bisa|all\s*dates?|amann+)\b", re.I)

# The opposite, and it was missing entirely. A lecturer who says "tidak dapat diplot
# karena tidak di Indonesia" has answered completely, but with no date in the sentence
# there was nothing to store, so the answer was refused and the solver went on treating
# them as fully available. These reasons cover a whole period by their nature.
BLOKIR_TOTAL = re.compile(
    r"\b(?:tidak\s*(?:berada\s*)?di\s*indonesia|di\s*luar\s*negeri|luar\s*negeri|"
    r"studi\s*lanjut|"
    r"tugas\s*belajar|sekolah\s*lagi|cuti\s*besar|cuti\s*melahirkan|melahirkan|"
    r"umroh|naik\s*haji|resign|mengundurkan\s*diri|sedang\s*sakit|"
    r"all\s*days?|semua\s*hari|seluruh\s*jadwal|sepanjang\s*periode|"
    # Reasons that name the period itself, or a condition that plainly outlasts it.
    # Each of these appears in the corpus attached to a refusal carrying no date at all.
    r"cuti|alasan\s*kesehatan|masih\s*di\s*rs|di\s*rumah\s*sakit|"
    r"periode\s*(?:ini|tersebut|tsb)|semester\s*ini|kegiatan\s*prodi|"
    r"menyiapkan\s*ujian|tidak\s*bisa\s*semua|belum\s*bisa\s*menjadi)\b", re.I)

TIDAK = ("tidak bisa", "tidak dapat", "tdk bisa", "tak bisa", "gabisa", "ga bisa",
         "gak bisa", "nggak bisa", "enggak bisa", "berhalangan", "jangan", "kecuali",
         "selain", "tidak berkenan", "mohon tidak", "no ", "off",
         # Real phrasings from testing: lecturers say "do not want", not only "cannot".
         "tidak mau", "gak mau", "ga mau", "gamau", "nggak mau", "enggak mau",
         "tdk mau", "keberatan", "kurang bisa", "sulit", "susah", "hindari",
         "mohon dihindari", "usahakan tidak", "kalau bisa jangan",
         # "tidak akan bisa" is not "tidak bisa" as a substring, and it appears in the
         # corpus attached to the crucial half of a sentence: "utk tgl lain tidak akan bisa".
         "tidak akan bisa", "tdk akan bisa", "belum bisa")
BISA = ("bisa", "dapat", "available", "tersedia", "siap", "hanya", "cuma",
        # Lecturers offering dates rarely use the word "bisa". Without these, "19-20
        # bersedia di plot" and "mohon diplot di rentang 4-8" read as the opposite of
        # what they say, which is the one error class that must never pass silently.
        "bersedia", "berkenan", "sanggup", "mohon diplot", "minta diplot",
        "mohon dijadwalkan", "mohon di plot", "prefer", "silakan diplot",
        # A bare scheduling verb with nothing negating it is an OFFER, not a block.
        # "Diplot jam 8-11.30" was being stored as UNAVAILABLE at exactly the time the
        # lecturer asked for, which is the one inversion this file exists to prevent.
        # Negated forms stay safe because NEG_RE matches earlier in the sentence, and
        # whichever direction appears first governs.
        "diplot", "di plot", "diplotkan", "dijadwalkan", "di jadwalkan",
        # Plain agreement. Lecturers answer a scheduling request the way they answer any
        # request, and "Senin boleh" was being read as Monday BLOCKED for want of one word.
        "boleh", "oke", "ok ", "silakan", "silahkan", "monggo", "mangga", "sok",
        "tidak ada kendala", "tdk ada kendala", "tidak masalah", "no problem", "aman")

# Reasons a lecturer gives instead of saying "cannot". In the corpus, listing a day
# with a reason and no verb is the most common shape: "senin 19: cuti". The reason IS
# the negation.
HALANGAN = ("cuti", "rapat", "mengajar", "ngajar", "kelas", "workshop", "seminar",
            "dinas", "acara", "kegiatan", "pelatihan", "sidang", "monev", "visitasi",
            "penelitian", "konferensi", "wisuda", "libur", "umroh", "haji", "sakit",
            "keperluan", "agenda", "tugas", "studi", "kuliah", "rapim", "ramik",
            "asesmen", "akreditasi", "bimbingan", "yudisium", "proktor", "pengawas",
            "luar kota", "keluar kota", "camp", "riset", "menguji", "visa", "lpdp",
            "melahirkan", "operasi", "menikah", "keluarga", "perjalanan", "tesis",
            "disertasi", "training", "sertifikasi", "audit", "kunjungan", "reviewer",
            # Two corpus answers block a whole week over the school run and say so without
            # a single negative word: "Senin-Kamis sesi 1, harus antar jemput anak".
            "jemput", "antar anak", "sekolah", "dokter", "bedrest", "hamil",
            "toefl", "promotor", "hajatan", "pernikahan", "medical")

# Bare days with the month left implicit: "tanggal 3", "tgl 13,14,15", "tanggal 17 dan 23".
# The month comes from the sidang period, which is normally a single month. A single bare
# day is the most common shape of all, so the list part is optional.
TGL_TELANJANG = re.compile(
    r"(?:tanggal|tgl|tg)\s*:?\s*((?:\d{1,2}\s*(?:[,&/]|\s+dan\s+)\s*)*\d{1,2})", re.I)

# 3 Feb, 3 februari 2025, 3-5 februari, 22 - 24 Desember
TGL_BULAN = re.compile(
    r"\b(\d{1,2})\s*(?:s/?d|sd|sampai|hingga|[-–—])\s*(\d{1,2})\s+([a-z']+)\s*(\d{4})?"
    r"|\b(\d{1,2})\s+([a-z']+)\s*(\d{4})?", re.I)
# 28/7, 24/12/2025, 4-8-2026
TGL_ANGKA = re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{2,4}))?\b")
# Bare day range with the month left implicit: "19-21", "4 - 8", "tgl 19 s/d 21".
# The lookarounds are what keep it away from clock times: in "8.00-11.30" the candidate
# pair 00-11 sits next to a dot and is refused.
TGL_RENTANG = re.compile(
    r"(?<![\d.:/])(\d{1,2})\s*(?:s/?d|sd|sampai(?:\s+dengan)?|hingga|[-–—])\s*"
    r"(\d{1,2})(?![\d.:/])")
# "Januari sampai dengan Februari 2024", "bulan Juni - Juli". A whole-month block, which
# for a one-week sidang period resolves to either the whole period or nothing.
BULAN_RENTANG = re.compile(
    r"\b([a-z]+)\s*(?:s/?d|sd|sampai(?:\s+dengan)?|hingga|[-–—])\s*([a-z]+)"
    r"\s*(\d{4})?", re.I)
# jam 08.00 - 15.00, 8.00-11.30, 09.00 s/d 16.00
JAM = re.compile(r"(\d{1,2})(?:[.:](\d{2}))?\s*(?:s/?d|sd|sampai|hingga|[-–—])\s*"
                 r"(\d{1,2})(?:[.:](\d{2}))?")
# A list of separate clock times rather than a range: "pukul 10.00, 13.00, 15.00".
# Requires the minutes, so a bare day number can never be mistaken for a time.
JAM_DAFTAR = re.compile(r"\b(\d{1,2})[.:](\d{2})\b")
# The lookaheads matter: without them "sesi 10.00-11.30" is read as "sesi 1", which is the
# one session that phrase rules out.
SESI_RE = re.compile(r"sesi\s*([1-4])(?![\d.:])"
                     r"(?:\s*(?:dan|,|&|/|-|–|sampai|s/?d)\s*([1-4])(?![\d.:]))?"
                     r"(?:\s*(?:dan|,|&|/)\s*([1-4])(?![\d.:]))?", re.I)
# True when the two captured numbers are a range rather than a list: "sesi 1-3" means
# 1, 2 and 3, while "sesi 1 dan 3" means only those two.
SESI_RENTANG = re.compile(r"sesi\s*[1-4]\s*(?:-|–|sampai|s/?d)\s*[1-4]", re.I)
# Also splits on a full stop followed by a capital. "Senin dan Selasa boleh. Kamis
# sampai Jumat digunakan berobat" carries two directions in one line, and read as a
# single segment the first direction swallows the second.
PISAH = re.compile(r"\s*[\n;]\s*|\s+dan\s+|\s*,\s*(?=[a-zA-Z])|\.\s+(?=[A-Z])")

# Splitting on every " dan " tore "sesi 1 dan 2" into "sesi 1" and a bare "2", and
# "sesi 1 dan sesi 2" left a fragment holding a session and no date. A dateless segment
# falls back to the whole period, so that fragment blocked session 2 on every day of the
# period from an answer that named one afternoon.
#
# The joiner is rewritten to a comma before splitting, because PISAH only breaks on a
# comma followed by a letter. It must require the "sesi" prefix: session numbers and
# day-of-month numbers 1 to 4 are indistinguishable, and a lookahead broad enough to
# protect "sesi 1 dan 2" also swallowed "tanggal 3 dan 4 agustus", dropping the 3.
#
# Group 1 absorbs any commas already rewritten, which is what lets a chain of three
# resolve in successive passes.
SESI_DAN = re.compile(
    r"(sesi\s*[1-4](?![\d.:])(?:\s*,\s*[1-4](?![\d.:]))*)"
    r"\s*dan\s*(?:sesi\s*)?([1-4])(?![\d.:])", re.I)

# The same wound on the other side, reported from a real chat on 3 August.
#
# PISAH tore "tanggal 14 dan 15" into "tanggal 14" and a bare "15". A fragment with no
# date word is not read as a date at all, so the 15 vanished without a trace: the
# lecturer named two days and the bot confirmed one. Worse when a session follows, as in
# "tanggal 14 dan 15 sesi 2" — the orphaned fragment carried a session and no date, and a
# dateless segment falls back to the WHOLE PERIOD, so one afternoon became session 2 on
# all 31 days.
#
# It survived this long because both neighbouring forms already worked: "tanggal 14, 15"
# and "tanggal 14 dan tanggal 15". Nothing in the 951-answer corpus happened to use the
# one broken shape, which is a reminder that a corpus proves what it contains and nothing
# about what it lacks.
#
# The tanggal prefix is required for the same reason SESI_DAN requires "sesi": bare
# numbers 1 to 4 are both day-of-month and session number, and a rewrite loose enough to
# catch this would also fire inside "sesi 1 dan 2". The lookahead keeps it off "14 dan
# 15/8" and "14 dan 15.30", where the second number belongs to a date or a clock time.
#
# It must also keep away from "tanggal 3 dan 4 agustus", which already worked by
# accident: the split leaves "tanggal 3" and "4 agustus", and BOTH halves happen to parse
# on their own. Merging them into one segment makes the bare-day reader and the
# day-month reader fight over the same text, and the 3 is the one that loses. Where the
# old shape already works, the safest rewrite is none.
TGL_DAN = re.compile(
    r"((?:tanggal|tgl|tg)\s*:?\s*\d{1,2}(?:\s*,\s*\d{1,2})*)"
    r"\s+dan\s+(\d{1,2})(?!\s*[-–/.:]?\d)"
    r"(?!\s*(?:" + "|".join(sorted(BULAN, key=len, reverse=True)) + r")\b)", re.I)


@dataclass
class Hasil:
    """One parsed answer. `tertangani` False means hand it to the model."""
    bebas: bool = False                       # no constraint at all
    entri: list[tuple[date, int | None, bool]] = field(default_factory=list)
    tertangani: bool = False
    alasan_gagal: str | None = None
    catatan: list[str] = field(default_factory=list)

    def ringkas(self) -> str:
        if self.bebas:
            return "bisa kapan saja selama periode"
        if not self.entri:
            return "tidak ada yang bisa diurai"
        b = []
        for tgl, sesi, bisa in sorted(self.entri, key=lambda e: (e[0], e[1] or 0)):
            s = f"sesi {sesi}" if sesi else "sehari penuh"
            b.append(f"{tgl:%d %b %Y} {s}: {'bisa' if bisa else 'tidak bisa'}")
        return "; ".join(b)


def _sesi_dari_jam(h1: time, h2: time, bisa: bool) -> list[int]:
    """Map a clock range onto session numbers, erring toward unavailable."""
    out = []
    for n, (a, b) in SESI.items():
        if bisa:
            if h1 <= a and b <= h2:       # fully inside the stated availability
                out.append(n)
        else:
            if h1 < b and a < h2:         # any overlap blocks it
                out.append(n)
    return out


# Negation, as a shape rather than a list of exact phrases.
#
# TIDAK below holds whole phrases, so "mohon tidak" matched but "Mohon untuk tidak
# diplot" did not: one filler word between the negator and the verb was enough to lose
# the entire sentence. And losing the direction loses everything, because a segment whose
# direction is unknown is refused outright even when its dates parsed perfectly.
#
# This allows up to two words in between, and covers the abbreviations and typos that
# actually appear in the corpus: "tidak bs", "tidak isa", "jgn", "gk bisa".
NEG_RE = re.compile(
    r"\b(?:tidak|tdk|tak|ga|gak|gk|nggak|enggak|jangan|jgn|belum|blm)\b"
    r"(?:\s+\w+){0,2}?\s*"
    r"(?:bisa|bs|isa|dapat|dpt|di\s*plot|diplot|plot|di\s*jadwal|dijadwalkan|jadwal|"
    r"hadir|menguji|mengujikan|masuk|available|sempat|berkenan|bersedia)\b",
    re.I)


def _polaritas(seg: str) -> bool | None:
    """True = can attend, False = cannot, None = unclear.

    The form asks "jelaskan tidak bisa diplot pada tanggal berapa", so an answer that
    names a date without a verb is stating an obstacle, not an offer. When an obstacle
    word is present we read it as "cannot" rather than giving up. Erring this way keeps
    a lecturer off a slot they may not want, which is the cheaper mistake.
    """
    s = seg.lower()
    kandidat_t = [s.find(k) for k in TIDAK if k in s]
    m = NEG_RE.search(s)
    if m:
        kandidat_t.append(m.start())
    pos_t = min(kandidat_t, default=-1)
    pos_b = min((s.find(k) for k in BISA if k in s), default=-1)
    if pos_t >= 0 and pos_b >= 0:
        # Both appear: whichever comes first governs, since "tidak bisa" contains "bisa".
        return pos_b < pos_t
    if pos_t >= 0:
        return False
    if pos_b >= 0:
        return True
    if any(k in s for k in HALANGAN):
        return False
    return None


# "20, 22, 27, 29, 30 agustus" — a comma list where only the LAST number carries the
# month. Measured on the real form: 45 of 597 parsed answers silently lost two or more
# dates this way, because TGL_BULAN could only bind the month to the number touching it
# and the early return below then skipped the bare-number path entirely.
#
# That is the worst failure this parser can have. A refusal reaches a human; this one
# reads "20, 22, 27, 29, 30 agustus" as the 30th alone, and the lecturer is scheduled on
# four days they had just blocked. It is also exactly what was reported from a live chat:
# "tidak bisa di tanggal 14 dan 15" came back as the 14th only.
#
# Two or more numbers required, so "5 Agustus" is untouched. The month name must follow
# the list directly, which is what keeps "jam 8, 9, 10" and "sesi 1, 2" out of it.
DAFTAR_TGL_BULAN = re.compile(
    r"(?<![\d.:/])(\d{1,2}(?:\s*(?:,|&|dan)\s*\d{1,2})+)\s+(" +
    "|".join(sorted(BULAN, key=len, reverse=True)) + r")\b\s*(\d{4})?", re.I)


def _ratakan_daftar(seg: str) -> str:
    """Give every number in such a list its own month, so each one is read."""
    def ganti(m):
        bln, thn = m.group(2), m.group(3) or ""
        angka = [x for x in re.split(r"[,&\s]+", m.group(1)) if x]
        # Trailing space matters: the match may have eaten the one that separated the
        # month from the next word, and without it "28 Agustus tidak" became
        # "28 Agustustidak" and the date was lost again, one word further along.
        return ", ".join(f"{a} {bln} {thn}".strip() for a in angka) + " "
    return DAFTAR_TGL_BULAN.sub(ganti, seg)


def _tanggal(seg: str, mulai: date, selesai: date) -> list[date]:
    """Dates mentioned explicitly, clipped to the period."""
    seg = _ratakan_daftar(seg)
    def _tanggal(thn: int | None, bln: int, d: int,
                 mulai: date = mulai, selesai: date = selesai) -> date | None:
        """Tanggal di dalam periode, dengan tahun ditebak bila dosen tidak menyebutnya.

        PERIODE YANG MELEWATI PERGANTIAN TAHUN. Sebelum 16 Agustus 2026 tahunnya selalu
        diambil dari `mulai.year`, dan itu benar untuk sepuluh dari sebelas periode. Untuk
        periode Ganjil ia salah setiap kali: periode 2526-1 berjalan 22 Desember 2025
        sampai 9 Januari 2026, jadi dosen yang menulis "5 Januari" diberi tahun 2025,
        tanggalnya jatuh di luar periode, dan jawabannya DIBUANG diam-diam lalu diteruskan
        ke model seolah kalimatnya tidak terpahami.

        Tidak terlihat oleh `ukur_korpus` karena alat itu sengaja memakai jendela lebar
        2023 sampai 2027 untuk menjawab pertanyaan yang berbeda, yaitu apakah kalimatnya
        BISA dibaca. Di jendela selebar itu 5 Januari 2025 tetap di dalam, jadi terhitung
        berhasil walau tahunnya keliru. Ditemukan lewat periode sungguhan, bukan lewat
        korpus.

        Tahun yang dicoba hanya tahun yang benar-benar disentuh periode, dan yang pertama
        cocok yang dipakai. Periode sidang tidak pernah lebih panjang dari sebulan, jadi
        tidak mungkin ada dua tanggal sah dengan hari dan bulan yang sama.
        """
        for y in ([thn] if thn is not None else sorted({mulai.year, selesai.year})):
            try:
                t = date(y, bln, d)
            except ValueError:
                continue
            if mulai <= t <= selesai:
                return t
        return None

    out: list[date] = []
    for m in TGL_BULAN.finditer(seg):
        if m.group(1):                                   # a range: 3-5 februari
            d1, d2, nb, th = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
        else:
            d1, nb, th = int(m.group(5)), m.group(6), m.group(7)
            d2 = d1
        bln = BULAN.get(nb.lower())
        if not bln:
            continue
        for d in range(d1, d2 + 1):
            if t := _tanggal(int(th) if th else None, bln, d, mulai, selesai):
                out.append(t)
    for m in TGL_ANGKA.finditer(seg):
        d, bln = int(m.group(1)), int(m.group(2))
        th = m.group(3)
        thn = int(th) if th else None
        if thn is not None and thn < 100:
            thn += 2000
        if t := _tanggal(thn, bln, d, mulai, selesai):
            out.append(t)

    # Bare day numbers with the month left implicit. Only accepted when the number
    # resolves to exactly one date inside the period; if the period straddles two
    # months a bare "17" is genuinely ambiguous and we refuse to pick one.
    #
    # Skipped entirely when a month name was already found, so "tanggal 3 Agustus"
    # is not counted twice by two different patterns.
    if out:
        return out

    # A named month range with no day numbers: the block is the whole month.
    for m in BULAN_RENTANG.finditer(seg):
        b1, b2 = BULAN.get(m.group(1).lower()), BULAN.get(m.group(2).lower())
        if not b1 or not b2:
            continue
        thn = int(m.group(3)) if m.group(3) else mulai.year
        t = mulai
        while t <= selesai:
            if t.year == thn and (b1 <= t.month <= b2 if b1 <= b2
                                  else t.month >= b1 or t.month <= b2):
                out.append(t)
            t += timedelta(days=1)
    if out:
        return out

    # A bare number range is a date range only when nothing says otherwise. "jam 8-15" and
    # "sesi 1-2" are the same shape and mean something else entirely, and reading them as
    # dates would block days on a lecturer who was talking about hours.
    for m in TGL_RENTANG.finditer(seg):
        if re.search(r"\b(jam|pukul|pkl|jm|sesi|session)\s*$", seg[:m.start()], re.I):
            continue
        d1, d2 = int(m.group(1)), int(m.group(2))
        if d1 <= d2:
            out += _hari_unik(range(d1, d2 + 1), mulai, selesai)
    if out:
        return out

    for m in TGL_TELANJANG.finditer(seg):
        out += _hari_unik((int(a) for a in re.findall(r"\d{1,2}", m.group(1))),
                          mulai, selesai)
    if out:
        return out

    # Last resort: a comma-separated run of day numbers with no "tanggal" in front of it.
    # "19, 23, 26, 30 tdk bisa" and "5, 6, karna 7 dan 8 ada IcoICT" are perfectly clear
    # to a human and were being thrown away for want of one word.
    #
    # Three or more, because two numbers are too easy to find by accident, and only when
    # no clock time or session appears anywhere in the segment: "jam 8, 9, 10" is the same
    # shape and means hours. Everything here still goes through echo-and-confirm.
    if not JAM.search(seg) and not SESI_RE.search(seg) \
            and not re.search(r"\b(jam|pukul|pkl|jm|sesi)\b", seg, re.I):
        m = re.search(r"(?<![\d.:/])\d{1,2}(?:\s*(?:,|&|\s+dan\s+)\s*\d{1,2}){2,}", seg)
        if m:
            out += _hari_unik((int(a) for a in re.findall(r"\d{1,2}", m.group(0))),
                              mulai, selesai)
    return out


def _hari_unik(hari, mulai: date, selesai: date) -> list[date]:
    """Bare day numbers resolved against the period.

    Only accepted when a number lands on exactly one date inside the period. If the
    period straddles two months a bare "17" is genuinely ambiguous, and guessing a month
    is how a lecturer ends up blocked on a day they never mentioned.
    """
    out = []
    for d in hari:
        cocok = []
        t = mulai
        while t <= selesai:
            if t.day == d:
                cocok.append(t)
            t += timedelta(days=1)
        if len(cocok) == 1:
            out.append(cocok[0])
    return out


def _hari_berulang(seg: str, mulai: date, selesai: date) -> list[date]:
    """Weekday names expanded to every matching date inside the period."""
    idx = {HARI[k] for k in HARI if re.search(rf"\b{re.escape(k)}\b", seg, re.I)}
    # "Senin-Kamis" means four days, not two. Naming only the endpoints is the normal way
    # to write a weekday range, and reading it as a pair leaves Tuesday and Wednesday
    # open on a lecturer who said they are busy all week.
    for m in re.finditer(r"\b([a-z']+)\s*(?:s/?d|sd|sampai(?:\s+dengan)?|hingga|[-–—])"
                         r"\s*([a-z']+)\b", seg, re.I):
        a, b = HARI.get(m.group(1).lower()), HARI.get(m.group(2).lower())
        if a is None or b is None:
            continue
        idx |= set(range(a, b + 1)) if a <= b else (set(range(a, 7)) | set(range(0, b + 1)))
    if not idx:
        return []
    out, t = [], mulai
    while t <= selesai:
        if t.weekday() in idx:
            out.append(t)
        t += timedelta(days=1)
    return out


def urai(teks: str, mulai: date, selesai: date,
         polaritas_bawaan: bool | None = None) -> Hasil:
    """Parse one lecturer answer. Returns tertangani=False when the model should take it.

    `polaritas_bawaan` supplies the direction when the text itself carries none. A
    lecturer typing a bare "4 Agustus" into a chat is genuinely ambiguous and must not
    be guessed at, which is why the default stays None. But a cell in a column headed
    "Tidak dapat hadir" is not ambiguous at all: the column already said it, and
    demanding that the admin also write "tidak bisa" inside it rejected the very
    examples our own error message offered as correct.
    """
    h = Hasil()
    bersih = " ".join((teks or "").split())
    if not bersih:
        h.tertangani, h.bebas = True, True
        return h
    if bersih.lower().strip(".!") in BEBAS or len(bersih) <= 2:
        h.tertangani, h.bebas = True, True
        return h
    if re.search(r"\b(semua|setiap)\s+(tanggal|hari|waktu)\b", bersih, re.I) and \
            _polaritas(bersih) is True:
        h.tertangani, h.bebas = True, True
        return h

    # Whole-period answers, both directions. Checked before the date machinery because
    # neither shape carries a date, and without this both were refused: the free ones
    # asked the lecturer to repeat themselves, and the blocked ones left the solver
    # believing a lecturer on maternity leave was available every day of the period.
    #
    # Polarity decides between them, and it has to: "pas tidak bisa semua" contains the
    # same words as "bisa semua" and means the opposite.
    if not _tanggal(bersih, mulai, selesai) and not HARI_RE.search(bersih):
        arah = _polaritas(bersih)
        # Deliberately keyword-driven rather than "any refusal without a date". That
        # broader rule was tried and swept 123 sentences including ones that plainly
        # carried dates, and it broke an existing assertion guarding "Selain jadwal
        # mengajar, Ok." — a sentence that is genuinely ambiguous and must stay refused.
        # A named reason is the evidence that the whole period is meant.
        # Three guards, each earned by a sentence this rule got wrong:
        #
        # arah must be explicitly False, not merely "not True". "Gass semua hari" is
        # slang for go-ahead-any-day and carries no negation, and reading it as a refusal
        # inverted a lecturer who was saying yes.
        #
        # No session may be named. "Semua hari sesi 1 - sesi 3" blocks three sessions on
        # every day, not every session; the session path below handles it properly.
        #
        # No list of bare day numbers. "24, 30, 31 Cuti keperluan keluarga" names three
        # days, and blocking the whole month for it takes twenty-eight days the lecturer
        # never asked for.
        angka_hari = re.findall(r"(?<![\d.:/])([12]?\d|3[01])(?![\d.:/])", bersih)
        if (BLOKIR_TOTAL.search(bersih) and arah is False
                and not SESI_RE.search(bersih) and len(angka_hari) < 2):
            hari = (selesai - mulai).days + 1
            h.entri = [(mulai + timedelta(days=i), None, False) for i in range(hari)]
            h.tertangani = True
            h.catatan.append("dibaca sebagai tidak bisa sepanjang periode")
            return h
        # Same guard on the way in. "Semua hari sesi 1 - sesi 3" contains "semua hari"
        # but names sessions, and declaring it free is the mirror of the mistake above:
        # it hands the solver three slots a day the lecturer had just closed.
        if (BEBAS_RE.search(bersih) and arah is not False
                and not SESI_RE.search(bersih) and not JAM.search(bersih)):
            h.tertangani, h.bebas = True, True
            return h

    # Before anything splits the sentence. PISAH breaks on " dan ", so "23 dan 26
    # agustus" would already be two fragments by the time the date reader sees it, and
    # the fragment holding "23" has lost the month standing next to the 26.
    bersih = _ratakan_daftar(bersih)

    while SESI_DAN.search(bersih):        # repeated: "sesi 1 dan 2 dan 4" needs two passes
        bersih = SESI_DAN.sub(r"\1, \2", bersih)
    while TGL_DAN.search(bersih):         # "tanggal 14 dan 15 dan 20", same trick
        bersih = TGL_DAN.sub(r"\1, \2", bersih)

    ada_sinyal = False
    for seg in PISAH.split(bersih):
        seg = seg.strip()
        if not seg:
            continue
        pol = _polaritas(seg)
        if pol is None:
            pol = _polaritas(bersih)      # fall back to the whole answer's direction
        if pol is None:
            pol = polaritas_bawaan        # then to what the caller's context implies
        if pol is None:
            continue
        sesi: list[int | None] = []
        # Every mention, not just the first. "sesi 1 dan sesi 2" produces two separate
        # matches, and search() kept only one of them, silently halving the answer.
        cocok = list(SESI_RE.finditer(seg))
        if cocok:
            sesi = sorted({int(g) for m in cocok for g in m.groups() if g})
            if SESI_RENTANG.search(seg) and len(sesi) >= 2:
                sesi = list(range(min(sesi), max(sesi) + 1))
        else:
            # Every range, not just the first: "sesi 10.00-11.30 dan 15.00-16.30" names two
            # windows, and taking one of them drops a session the lecturer offered.
            #
            # A range only counts as a clock range if it says so, either by carrying
            # minutes or by following the word jam. Without this, "diplot 4 - 6 agustus"
            # is read as 04:00 to 06:00, which covers no session at all, and a lecturer
            # offering three days gets a shrug.
            rentang = [j for j in JAM.finditer(seg)
                       if j.group(2) or j.group(4)
                       or re.search(r"\b(jam|pukul|pkl|jm)\s*$", seg[:j.start()], re.I)]
            if rentang:
                sesi = sorted({n for j in rentang for n in _sesi_dari_jam(
                    time(int(j.group(1)) % 24, int(j.group(2) or 0)),
                    time(int(j.group(3)) % 24, int(j.group(4) or 0)), pol)})
                if not sesi:
                    h.catatan.append(f"rentang jam '{rentang[0].group(0)}' tidak "
                                     "menutup sesi mana pun")
            else:
                # Separate clock times, not a range: "pukul 10.00, 13.00, 15.00". Each is
                # mapped to the session it falls in. Reading this as a whole day would
                # hand the solver a session the lecturer never offered.
                jam = [time(int(a) % 24, int(b)) for a, b in JAM_DAFTAR.findall(seg)]
                sesi = sorted({n for n, (a, b) in SESI.items()
                               for t in jam if a <= t <= b})

                # Last resort: "pagi", "siang", "sore". Only when no clock and no
                # session number was found, so an explicit "jam 10" always wins over a
                # vague word in the same sentence. Greetings are cut out first.
                if not sesi:
                    tanpa_sapaan = SAPAAN_WAKTU.sub(" ", seg)
                    ditemu = {m.group(1).lower()
                              for m in WAKTU_RE.finditer(tanpa_sapaan)}
                    sesi = sorted({n for w in ditemu for n in WAKTU_HARI[w]})

        tgl = _tanggal(seg, mulai, selesai) or _hari_berulang(seg, mulai, selesai)
        if not tgl:
            # A session or clock signal with no date means it applies to the whole
            # period: "jangan dijadwalkan pada sesi 1" is a standing constraint, not a
            # one-off. Without a session signal either, there is nothing to anchor to.
            if not sesi:
                continue
            tgl = [mulai + timedelta(days=i) for i in range((selesai - mulai).days + 1)]
            h.catatan.append("tanpa tanggal, dianggap berlaku sepanjang periode")
        ada_sinyal = True

        if not sesi:
            sesi = [None]                 # whole day

        for t in tgl:
            for s in sesi:
                h.entri.append((t, s, pol))

    if not ada_sinyal:
        h.alasan_gagal = "tidak ada tanggal atau hari yang bisa dikenali"
        return h

    # Contradiction check: same slot claimed both ways means we misread something.
    lihat: dict[tuple, bool] = {}
    for t, s, b in h.entri:
        if (t, s) in lihat and lihat[(t, s)] != b:
            h.alasan_gagal = f"jawaban bertentangan untuk {t} sesi {s}"
            return h
        lihat[(t, s)] = b

    h.tertangani = True
    return h


def lengkapi_komplemen(h: Hasil, mulai: date, selesai: date) -> Hasil:
    """Turn "I can only attend on X" into the blocked slots the solver actually reads.

    penjadwalan.py queries rows with bisa=False and nothing else, so a purely positive
    answer reaches the solver as silence, and a lecturer who offered exactly two dates is
    scheduled as though the whole week were open. When the meaning lives in the
    complement, the complement has to be written down.

    Only when nothing negative was said. If both directions appear, the negatives are the
    constraint and the positives are commentary, and complementing there would block dates
    the lecturer explicitly offered.
    """
    if h.bebas or not h.entri or not all(bisa for _, _, bisa in h.entri):
        return h
    ditawarkan: dict[date, set[int]] = {}
    for tgl, sesi, _ in h.entri:
        ditawarkan.setdefault(tgl, set()).update(SESI if sesi is None else {sesi})
    t = mulai
    while t <= selesai:
        punya = ditawarkan.get(t)
        if not punya:
            h.entri.append((t, None, False))       # whole day: one row, not four
        else:
            h.entri += [(t, n, False) for n in SESI if n not in punya]
        t += timedelta(days=1)
    h.catatan.append("hanya waktu yang disebutkan dianggap tersedia, sisanya "
                     "ditandai tidak bisa")
    return h


if __name__ == "__main__":
    M, S = date(2026, 1, 20), date(2026, 2, 28)
    kasus = [
        ("-", "bebas"),
        ("aman", "bebas"),
        ("bisa diplot di semua tanggal", "bebas"),
        ("Tidak bisa tanggal 3-5 February 2026, karena cuti", "3 hari penuh, tidak bisa"),
        ("tidak bisa pada tanggal 17-21 februari krn cuti", "5 hari penuh, tidak bisa"),
        ("Jangan di plot di tgl 13 februari: workshop", "1 hari, tidak bisa"),
        ("Tidak bisa setiap selasa dan rabu karena rapat", "semua selasa+rabu"),
        ("Tidak bisa di plot 2 februari jam 08.00 s/d 15.00", "sesi 1,2,3 kena"),
        ("BISA: 4 februari waktu 8.00-11.30", "sesi 1,2 saja"),
        ("jangan dijadwalkan pada sesi 1 tanggal 5 februari", "sesi 1"),
        ("Selain jadwal mengajar, Ok.", "GAGAL, harus ke model"),
        ("kemungkinan ada ramik", "GAGAL, harus ke model"),
    ]
    for teks, harap in kasus:
        r = urai(teks, M, S)
        tag = "bebas " if r.bebas else ("OK    " if r.tertangani else "KE-LLM")
        print(f"{tag} | {teks[:52]:54} | {r.ringkas()[:70]}")

    r = urai("Tidak bisa di plot 2 februari jam 08.00 s/d 15.00", M, S)
    assert r.tertangani and {s for _, s, _ in r.entri} == {1, 2, 3}, r.ringkas()
    r = urai("BISA: 4 februari waktu 8.00-11.30", M, S)
    assert r.tertangani and {s for _, s, _ in r.entri} == {1, 2}, r.ringkas()
    assert all(b for _, _, b in r.entri), "polaritas terbalik"
    r = urai("Tidak bisa setiap selasa dan rabu karena rapat", M, S)
    assert r.tertangani and len({t for t, _, _ in r.entri}) == 12, len(r.entri)
    assert not urai("Selain jadwal mengajar, Ok.", M, S).tertangani
    assert urai("-", M, S).bebas

    # Daftar tanggal yang cuma angka terakhirnya berdampingan dengan nama bulan. Diukur
    # di formulir sungguhan: 45 dari 597 jawaban yang "berhasil" diurai justru kehilangan
    # dua tanggal atau lebih seperti ini, dan itu lebih berbahaya daripada gagal. Yang
    # gagal sampai ke manusia; yang ini menjadwalkan dosen pada hari yang baru saja
    # ditutupnya.
    def _hari(teks, a=M, b=S, bawaan=False):
        return sorted({t.day for t, _, _ in urai(teks, a, b,
                                                 polaritas_bawaan=bawaan).entri})

    assert _hari("20, 22, 27, 29, 30 februari".replace("30 ", "26 ")) == [20, 22, 26, 27]
    assert _hari("tidak bisa pada tanggal 5,6,7 februari") == [5, 6, 7]
    assert _hari("23 dan 26 februari 2026 rencana cuti") == [23, 26]
    assert _hari("tidak bisa diplot di tanggal 19 & 26 februari") == [19, 26]
    assert _hari("26, 27, 28 Februari tidak bisa karena pelatihan") == [26, 27, 28], \
        "spasi sesudah nama bulan harus tetap ada, atau tanggal terakhir hilang lagi"
    # Yang bukan daftar tanggal tidak boleh ikut terbaca jadi tanggal.
    assert _hari("jam 8, 9, 10") == []
    assert _hari("Jangan di plot di tgl 13 februari: workshop") == [13]

    # Pagi, siang, sore. 91 dari 951 jawaban dosen memakainya, dan semuanya dulu dibaca
    # sebagai sehari penuh: aman arahnya, tapi menutup sesi yang dosennya tidak pernah
    # tutup, dan periode kita sudah terlalu pendek untuk memboroskan sesi.
    def _sesi(teks, a=M, b=S):
        return sorted({s for _, s, _ in urai(teks, a, b, polaritas_bawaan=False).entri})

    assert _sesi("tanggal 5 februari pagi tidak bisa") == [1, 2]
    assert _sesi("tanggal 5 februari siang tidak bisa") == [3]
    assert _sesi("tanggal 5 februari sore tidak bisa") == [4]
    # Jam yang disebut tegas selalu menang atas kata yang samar di penggalan yang sama.
    assert _sesi("5 februari pagi jam 10.00 tidak bisa") == [2]
    # Dan kalau keduanya memang bertentangan, ditolak, bukan dipilih salah satu:
    # "pagi tidak bisa" lalu "jam 10.00 masih oke" mustahil keduanya benar.
    assert not urai("5 februari pagi tidak bisa, jam 10.00 masih oke", M, S,
                    polaritas_bawaan=False).tertangani
    # Sapaan bukan ketersediaan. Kalimat ini ada di korpus sungguhan, dan membacanya
    # sebagai batasan akan menutup dua sesi pada dosen yang baru saja bilang bebas.
    r = urai("Selamat pagi. Mangga, saya ikut saja pengaturan jadwal dari prodi", M, S,
             polaritas_bawaan=False)
    assert r.bebas, r.ringkas()

    # ---- shapes taken from the 951-answer corpus, against a realistic one-week period.
    # A bare "19" is only unambiguous when the period does not straddle two months, which
    # a real sidang period never does.
    P1, P2 = date(2026, 8, 3), date(2026, 8, 7)          # Monday to Friday
    print()
    kasus2 = [
        ("mohon tidak diplot antara tanggal 4-6, ada hajatan keluarga", "3 hari penuh"),
        ("Tidak dapat menguji pada bulan Juli sampai dengan Agustus 2026", "seluruh periode"),
        ("Senin-Kamis sesi 1, harus antar jemput anak", "4 hari, sesi 1"),
        ("Mohon diplot di rentang 4 - 6 agustus pukul 10.00, 13.00", "sesi 2,3 saja"),
        ("prefer sesi 10.00-11.30 dan 15.00-16.30", "sesi 2 dan 4"),
    ]
    for teks, harap in kasus2:
        r = urai(teks, P1, P2)
        tag = "bebas " if r.bebas else ("OK    " if r.tertangani else "KE-LLM")
        print(f"{tag} | {teks[:52]:54} | {r.ringkas()[:70]}")

    r = urai("mohon tidak diplot antara tanggal 4-6, ada hajatan keluarga", P1, P2)
    assert r.tertangani and {t.day for t, _, _ in r.entri} == {4, 5, 6}, r.ringkas()
    assert not any(b for _, _, b in r.entri), "rentang telanjang terbaca sebagai bisa"

    r = urai("Tidak dapat menguji pada bulan Juli sampai dengan Agustus 2026", P1, P2)
    assert r.tertangani and len(r.entri) == 5, r.ringkas()

    r = urai("Senin-Kamis sesi 1, harus antar jemput anak", P1, P2)
    assert r.tertangani and {s for _, s, _ in r.entri} == {1}, r.ringkas()
    assert {t.day for t, _, _ in r.entri} == {3, 4, 5, 6}, "rentang hari tidak mekar"

    # A day range must not be mistaken for a clock range, and separate clock times must
    # not widen into a whole day.
    r = urai("Mohon diplot di rentang 4 - 6 agustus pukul 10.00, 13.00", P1, P2)
    assert r.tertangani and {s for _, s, b in r.entri if b} == {2, 3}, r.ringkas()
    assert {t.day for t, _, _ in r.entri} == {4, 5, 6}, r.ringkas()

    r = urai("prefer sesi 10.00-11.30 dan 15.00-16.30", P1, P2)
    assert r.tertangani and {s for _, s, _ in r.entri} == {2, 4}, r.ringkas()

    # A clock range must never become a date range. With a period covering days 4 to 8,
    # "jam 8-15" once produced five blocked dates out of thin air.
    r = urai("tidak bisa jam 8-15", date(2026, 8, 4), date(2026, 8, 8))
    assert {t.day for t, _, _ in r.entri} == {4, 5, 6, 7, 8}, r.ringkas()
    assert {s for _, s, _ in r.entri} == {1, 2, 3}, r.ringkas()

    # The complement: a purely positive answer must leave blocked rows behind, because the
    # solver reads nothing else. Without this the lecturer below is treated as free.
    r = lengkapi_komplemen(urai("saya hanya bisa tanggal 3 dan 4 agustus", P1, P2), P1, P2)
    tutup = {(t, s) for t, s, b in r.entri if not b}
    assert (date(2026, 8, 5), None) in tutup, "komplemen tidak terbentuk"
    assert (date(2026, 8, 7), None) in tutup, "komplemen tidak sampai akhir periode"
    assert not any(t.day in (3, 4) and not b for t, _, b in r.entri), \
        "hari yang ditawarkan justru ikut ditutup"

    # Mixed polarity must NOT be complemented: the negatives already carry the meaning,
    # and complementing would block a date the lecturer explicitly offered.
    r0 = urai("bisa tanggal 3, tidak bisa tanggal 5 agustus", P1, P2)
    assert len(lengkapi_komplemen(r0, P1, P2).entri) == len(r0.entri)
    # Session enumerations, all of them regressions. "sesi 1 dan 2" used to yield one
    # session, and "sesi 1 dan sesi 2" used to block session 2 on every day of the
    # period from an answer that named one afternoon.
    def sesi_dari(teks):
        return sorted({(t.day, se) for t, se, _b
                       in urai(teks, M, S, polaritas_bawaan=False).entri})

    assert sesi_dari("5 februari sesi 1 dan 2") == [(5, 1), (5, 2)]
    assert sesi_dari("5 februari sesi 1 dan sesi 2") == [(5, 1), (5, 2)]
    assert sesi_dari("5 februari sesi 1 dan 2 dan 4") == [(5, 1), (5, 2), (5, 4)]
    assert sesi_dari("5 februari sesi 1-3") == [(5, 1), (5, 2), (5, 3)]
    assert sesi_dari("5 februari sesi 2, 4") == [(5, 2), (5, 4)]
    # The clock lookahead must still win over the session number.
    assert sesi_dari("5 februari sesi 10.00-11.30") == [(5, 2)]

    # Mixed polarity in one sentence must still split, because "dan" is followed by a
    # word rather than a session number.
    h = urai("bisa 3 februari dan tidak bisa 4 februari", M, S)
    assert sorted((t.day, b) for t, _se, b in h.entri) == [(3, True), (4, False)], h.entri

    # The default polarity exists for exactly one caller: a sheet column already headed
    # "Tidak dapat hadir". Without it, the reader rejected a bare date, which was the
    # very example our own error message offered as correct.
    assert not urai("5 februari", M, S).tertangani
    assert urai("5 februari", M, S, polaritas_bawaan=False).tertangani

    # Reported from a real chat, 3 August: "tanggal 14 dan 15" confirmed only the 14.
    # These shapes are kept together because fixing one broke another. Merging the
    # segments is right for bare days and wrong when a month name follows, where the old
    # split already parsed both halves on its own, so the merge made the two date readers
    # fight over the same text and the first day lost.
    # One whole month, so a bare day number has only one place it can land and the test
    # is about the enumeration rather than about which month a loose number belongs to.
    AGU, AGU_AKHIR = date(2026, 8, 1), date(2026, 8, 31)
    for kal, harap in [
        ("tidak bisa di tanggal 14 dan 15 saja", {14, 15}),
        ("tidak bisa tanggal 14 dan 15 dan 20", {14, 15, 20}),
        ("tidak bisa tanggal 14 dan 15 sesi 2", {14, 15}),
        ("tanggal 3 dan 4 agustus tidak bisa", {3, 4}),
        ("tidak bisa tanggal 5 dan 6 agt", {5, 6}),
    ]:
        h = urai(kal, AGU, AGU_AKHIR)
        assert {t.day for t, _, _ in h.entri} == harap, (kal, h.entri)
    # And the session enumeration must not be swallowed by the date rewrite.
    h = urai("tidak bisa sesi 1 dan 2 tanggal 5", AGU, AGU_AKHIR)
    assert {(t.day, se) for t, se, _ in h.entri} == {(5, 1), (5, 2)}, h.entri

    # Direction, the failure class that matters most. Bu Lathifah watched the bot get one
    # of these wrong during the 4 August demo, so each line here is a shape that must
    # never invert again.
    AGU_A, AGU_B = date(2026, 8, 1), date(2026, 8, 31)
    for kal, arah in [
        ("mohon untuk tidak diplot di tanggal 6 - 8 agustus", False),
        ("tidak bs diplot tanggal 12 agustus", False),
        ("Diplot jam 8 - 11.30 tanggal 5 agustus", True),
        ("5 agustus boleh", True),
    ]:
        h = urai(kal, AGU_A, AGU_B, polaritas_bawaan=False)
        assert h.entri, kal
        assert {b for _, _, b in h.entri} == {arah}, (kal, h.entri[:3])

    # A bare date answers the question the bot just asked, which is "when can you NOT".
    # Refusing it cost a whole round trip on 87 of the 951 real answers.
    assert urai("6 - 8 agustus", AGU_A, AGU_B, polaritas_bawaan=False).tertangani
    assert not urai("6 - 8 agustus", AGU_A, AGU_B).tertangani
    print("OK, arah kalimat terbaca benar pada bentuk yang pernah salah")

    print("\nOK, semua uji lulus")
