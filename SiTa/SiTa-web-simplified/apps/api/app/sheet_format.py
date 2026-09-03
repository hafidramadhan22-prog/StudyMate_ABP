"""
Column names of the real sheet, in one place.

Verified 30 July 2026 against the spreadsheet the admin actually restructured, not
guessed. Six tabs, each suffixed with the academic term:

  DATA DOSEN {TA-Sem}         code, name, prodi, education, KK, JFA, email
  RUANGAN {TA-Sem}            room names, NO header row
  PENGUJI {TA-Sem}            students plus their candidate examiners
  PENJADWALAN {TA-Sem}        where the finished schedule goes
  DISTRIBUSI DOSEN {TA-Sem}   workload summary (W-02)
  KETERSEDIAAN DOSEN {TA-Sem} what the lecturers answered, and where the admin may
                              type answers collected outside Telegram

Tabs are found by PREFIX, never by full name. The suffix changes every term, and one
spreadsheet holds exactly one term: the admin hands over a new sheet link each
semester, which is also why the bot asks for that link when it starts.

Candidate examiner columns are read by POSITION. The cross-KK candidate column used to
appear twice with identical header text, and anything keyed by header silently lost one
of them. It is one column in the current sheet, but reading by position costs nothing
and survives the next restructure.

What changed on 30 July, and what it cost:
  - the lecturer master is no longer split across two files. One tab now carries rank
    and email together, so the two-source merge is gone.
  - phone numbers are gone entirely. Email is the only way to reach a lecturer who has
    not linked Telegram, which is what makes the email OTP the verification path rather
    than one option among several.
"""
from __future__ import annotations

# ---------------------------------------------------------------- tabs
# Prefixes, not names. Matched case-insensitively against the start of the tab title,
# so "DATA DOSEN 2526-1" and "DATA DOSEN 2627-2" both resolve without a code change.
AWALAN_DOSEN = "data dosen"
AWALAN_RUANG = "ruangan"
AWALAN_MAHASISWA = "penguji"
AWALAN_PENJADWALAN = "penjadwalan"
AWALAN_DISTRIBUSI = "distribus"        # tolerates the missing I seen in the real sheet
AWALAN_KETERSEDIAAN = "ketersediaan"

# Names used when a tab has to be CREATED, which only ever happens for the three tabs
# the bot writes. The term suffix is appended by the caller from the period.
NAMA_PENJADWALAN = "PENJADWALAN"
NAMA_DISTRIBUSI = "DISTRIBUSI DOSEN"
NAMA_KETERSEDIAAN = "KETERSEDIAAN DOSEN"

VALID_KK = {"CITI", "DSIS", "SEAL"}

# ---------------------------------------------------------------- field aliases
# field -> accepted headers. First match wins. Case and spacing are ignored.
DOSEN_JFA = {
    "kode": ["kode"],
    # "nama full gelar dosen" ditambahkan 23 Agustus 2026, dan bukan karena rapi-rapi.
    # Itu judul kolom di `Data Pegawai FIF per 19 Agustus 2026.xlsx`, berkas SDM yang
    # jadi sumber kolam penguji menurut C21. Tanpa alias ini `extract` mengembalikan
    # None, dan `importer.impor` memakai `nama or kode`, sehingga seluruh dosen
    # tersimpan bernama kode tiga hurufnya sendiri. Tidak ada galat, cuma 183 nama
    # hilang.
    "nama": ["nama pegawai full gelar", "nama full gelar dosen", "nama pegawai", "nama"],
    "prodi": ["program studi", "prodi"],
    "pendidikan": ["pendidikan terakhir"],
    "kk": ["kelompok keahlian baru", "kelompok keahlian", "kk"],
    "jfa": ["jfa", "jad", "jabatan fungsional"],
    "email": ["email", "e-mail", "e-mail tel-u"],
    # Added by the admin on 31 July so rule C8 has something to check against. A
    # lecturer with zero load is not necessarily an error: they may be studying, on
    # leave, or newly hired. Without this column the bot could only report the zero.
    #
    # "status saat ini" ditambahkan 23 Agustus 2026, judul kolom di berkas SDM yang
    # sama. Ini yang C20 pakai untuk mengeluarkan dosen tugas belajar dari kolam
    # penguji, jadi alias yang meleset berarti aturannya tidak punya bahan dan 27 dosen
    # yang sedang sekolah tetap dijadwalkan menguji.
    #
    # Ditambahkan sebagai ALIAS, bukan dengan melonggarkan pencocokan. `pick` sengaja
    # mencocokkan persis: kalau ia dilonggarkan jadi awalan, "STATUS" dan "STATUS SAAT
    # INI" di sheet yang punya keduanya akan saling mencuri, dan yang menang tergantung
    # urutan kolom.
    "status": ["status", "status kepegawaian", "status saat ini", "keterangan"],
}

# Kept as a separate alias map even though it reads the same tab, because the two
# groups of fields answer different questions and one of them is now allowed to be
# empty: a lecturer with no email cannot be verified and cannot be reached at all.
DOSEN_KONTAK = {
    "kode": ["kode"],
    "nama": ["nama pegawai full gelar", "nama pegawai", "nama"],
    "email": ["email", "e-mail", "e-mail tel-u"],
    # `Dosen FIF 2025.xlsx` has carried these all along and nothing read them, so every
    # one of the 184 lecturers had a blank phone number in the database while the number
    # sat in a file we already open. It matters at exactly one moment: the lecturers who
    # never linked Telegram can only be reached by phone, and they are the ones the
    # admin has to chase by hand.
    "hp": ["hp utama (+62)", "hp utama", "hp", "no hp", "nomor hp", "telepon"],
    "hp2": ["hp alternatif (+62)", "hp alternatif"],
}

MAHASISWA = {
    "nim": ["nim"],
    "nama": ["nama"],
    "dosen_wali": ["dosen wali"],
    "judul": ["judul tugas akhir", "judul"],
    "kk": ["kk", "kelompok keahlian"],
    "prodi": ["prodi", "program studi"],
    "pemb1": ["pemb 1", "pembimbing 1"],
    "pemb2": ["pemb 2", "pembimbing 2"],
}

# C13. Which students sit for two sessions.
#
# Answered 4 August: the marker is the column headed "Topik TA Capstone/Wrap Entre",
# which in the source workbook sits on the SEAL sheet between Dosen Wali and Judul.
# **Any content at all means two sessions**; an empty cell means a normal defence.
#
# Found by SUBSTRING, not by exact header, and read by presence, not by value. Both
# choices come from what the real column actually holds: the header is a mouthful nobody
# will retype identically, and the values are free text like "WRAP Entrepreneurship
# (Topik: LivinHome)" which no list of expected words would have matched. Six of the
# seventy SEAL rows are filled, which matches "paling beberapa orang doang" (meet 50:25).
CAPSTONE_HEADER = "capstone"


def kolom_capstone(header: list) -> int | None:
    """Index of the Capstone column, or None when the sheet has no such column."""
    for i, h in enumerate(header):
        if CAPSTONE_HEADER in norm(h):
            return i
    return None


# Skema: keterangan administratif, BUKAN masukan penjadwalan (Iqbal, 10 Agu). Isinya
# menandai dari mana kelengkapan berkas mahasiswa datang — SIPETA, formulir (biasanya
# karena telat), atau HMS. Tidak ada aturan C1-C18 yang membacanya, dan tidak perlu ada.
#
# Dicari lewat nama seperti Capstone, dan boleh tidak ada: tab PENGUJI yang admin pakai
# sekarang BELUM punya kolom ini. Selama belum ada, ekspor SIPETA menulis REGULER untuk
# semua orang, dan itu tebakan yang harus berhenti begitu kolomnya muncul.
SKEMA_HEADER = "skema"


def kolom_skema(header: list) -> int | None:
    """Index of the Skema column, or None when the sheet has no such column."""
    for i, h in enumerate(header):
        if SKEMA_HEADER in norm(h):
            return i
    return None

# Read by position. Header prefix is used only to locate the block.
CALON_PREFIX = "calon penguji"                       # Calon Penguji 1 .. 6
CALON_KK_LAIN_PREFIX = "calon dosen penguji 2"       # appears TWICE, same text

# publish-s1if layout. Columns 8 and 9 carry no header but hold day-of-month and
# session number; "Tanggal Sidang" is a formula column and is left alone.
# Columns 8 and 9 carried no header in the source layout, and the admin opening the tab
# saw two nameless columns of loose numbers. They are named now. The reader finds them by
# POSITION, so naming them changes nothing mechanical and only makes the tab readable.
PUBLISH_HEADER = [
    "NIM", "Nama", "Judul", "Pembimbing 1", "Pembimbing 2", "Penguji 1", "Penguji 2",
    "Hari", "Sesi", "Tanggal Sidang", "Waktu Sidang", "Ruang Sidang", "Skema",
]
PUBLISH_COL_HARI = 8      # day of month, 1-indexed
PUBLISH_COL_SESI = 9      # session number 1 to 4

# ---------------------------------------------------------------- availability form
# Form Pendataan Kesediaan..xlsx / Form1, 893 responses. This is the NLU corpus
# Pak Rifki handed us (meeting 28 July, 54:10). Headers repeat per period with a
# 2/3/4 suffix, so match by prefix.
FORM_KODE_DOSEN = "kode dosen"
FORM_TIDAK_BISA = "konfirmasi waktu sebagai pembimbing atau penguji"
FORM_REQUEST_PLOT = "konfirmasi sebagai pembimbing jika ingin request"
FORM_TUNGGU_LOA = "masukkan nama dan nim mahasiswa bimbingan"


def norm(s) -> str:
    """Normalise a header for comparison: lowercase, collapse all whitespace."""
    return " ".join(str(s or "").strip().lower().split())


def pick(row: dict, aliases: list[str]) -> str | None:
    """First non-empty value whose header matches one of the aliases."""
    lookup = {norm(k): v for k, v in row.items()}
    for a in aliases:
        v = lookup.get(norm(a))
        if v not in (None, ""):
            return str(v).strip()
    return None


def extract(row: dict, spec: dict[str, list[str]]) -> dict[str, str | None]:
    """Map one row onto our field names using a spec above."""
    return {field: pick(row, aliases) for field, aliases in spec.items()}


def calon_columns(header: list) -> list[tuple[int, bool]]:
    """Locate candidate-examiner columns by position: (index, dari_kk_lain).

    By position because the two cross-KK columns share one header text. Keying by
    name would drop one of them without any error.
    """
    out = []
    for i, h in enumerate(header):
        n = norm(h)
        if n.startswith(CALON_KK_LAIN_PREFIX):
            out.append((i, True))
        elif n.startswith(CALON_PREFIX):
            out.append((i, False))
    return out


def baris_bergeser(row: dict) -> bool:
    """True when a row's columns are shifted, detected via an impossible KK value.

    One row in the real file (NIM 1303220027) is shifted one column left: the judul
    sits in Dosen Wali, the prodi sits in KK, and Pemb 2 holds the boolean True. Left
    unchecked, `True` gets read as a lecturer and the row is scheduled from garbage.
    """
    kk = pick(row, MAHASISWA["kk"])
    return bool(kk) and kk not in VALID_KK


def cari_tab(sheet, awalan: str, wajib: bool = True):
    """Find a worksheet whose title starts with `awalan`. One place, no guessing.

    Two failures are named rather than left to a stack trace, because both are things
    the admin can fix in ten seconds and neither is a bug in the code: a tab renamed
    past recognition, and two tabs answering to the same prefix after an old term was
    copied into the same file.
    """
    a = awalan.lower().strip()
    cocok = [w for w in sheet.worksheets() if w.title.lower().strip().startswith(a)]
    if len(cocok) == 1:
        return cocok[0]
    judul = [w.title for w in sheet.worksheets()]
    if not cocok:
        if not wajib:
            return None
        raise ValueError(
            f"Tidak ada tab yang namanya dimulai dengan '{awalan}'. "
            f"Tab yang ada: {judul}")
    raise ValueError(
        f"Ada {len(cocok)} tab yang namanya dimulai dengan '{awalan}': "
        f"{[w.title for w in cocok]}. Satu spreadsheet hanya untuk satu semester, "
        "jadi mohon sisakan satu saja.")


def judul_tab_tulis(sheet, awalan: str, nama_dasar: str) -> str:
    """Title to write to: the existing tab if there is one, otherwise a new name.

    Reusing the existing title rather than the canonical one is deliberate. The real
    sheet has "DISTRIBUS DOSEN 2526-1", missing an I, and writing to the canonical
    spelling would leave her tab orphaned while a near-identical twin appeared beside
    it. Her spelling wins; ours is only used when the tab does not exist yet.
    """
    ws = cari_tab(sheet, awalan, wajib=False)
    if ws:
        return ws.title
    suf = suffix_semester(cari_tab(sheet, AWALAN_MAHASISWA).title, AWALAN_MAHASISWA)
    return f"{nama_dasar} {suf}".strip()


def suffix_semester(judul: str, awalan: str) -> str:
    """Pull "2526-1" out of "PENGUJI 2526-1", used to name tabs the bot creates."""
    return judul.strip()[len(awalan):].strip() if (
        judul.lower().strip().startswith(awalan.lower().strip())) else ""


if __name__ == "__main__":
    r = {"KODE": "ABK", "NAMA PEGAWAI FULL GELAR": "Budi", "JFA": "Lektor",
         "Kelompok Keahlian Baru": "CITI", "e-mail Tel-U": ""}
    got = extract(r, DOSEN_JFA)
    assert got["kode"] == "ABK" and got["nama"] == "Budi" and got["jfa"] == "Lektor", got
    assert got["kk"] == "CITI", got

    # Header berkas SDM, disalin APA ADANYA dari baris pertama
    # `Data Pegawai FIF per 19 Agustus 2026.xlsx`, spasi di ujung dan semuanya.
    #
    # Ditulis begini, bukan dikarang mendekati, karena persis itu kesalahannya selama
    # ini: aliasnya cocok dengan header yang kita bayangkan dan meleset dari header yang
    # ada. Uji yang memakai header karangan sendiri akan lulus terhadap kesalahan yang
    # sedang diperbaiki.
    sdm = {"NAMA FULL GELAR DOSEN ": "Dr. Ade Romadhony, S.T., M.T.",
           "KODE": "ADE",
           "PROGRAM STUDI": "S2 Informatika",
           "Pendidikan Terakhir": "S3",
           "STATUS SAAT INI": "Aktif",
           "Kelompok Keahlian Baru": "Data Science and Intelligent System",
           "JFA": "Lektor",
           "e-mail Tel-U": "aderomadhony@telkomuniversity.ac.id"}
    got = extract(sdm, DOSEN_JFA)
    for kolom in ("kode", "nama", "prodi", "pendidikan", "kk", "jfa", "email", "status"):
        assert got[kolom], f"kolom {kolom} tidak terbaca dari header SDM: {got}"
    assert got["nama"].startswith("Dr. Ade"), got["nama"]
    assert got["status"] == "Aktif", got["status"]
    print("OK, kedelapan kolom berkas SDM terbaca dari header aslinya")

    hdr = ["No", "NIM", "Nama", "Dosen Wali", "Judul Tugas Akhir", "KK", "Prodi",
           "Pemb 1", "Pemb 2", "Calon Penguji 1", "Calon Penguji 2", "Calon Penguji 3",
           "Calon Penguji 4", "Calon Penguji 5", "Calon Penguji 6",
           "Calon Dosen Penguji 2 dari KK lain", "Calon Dosen Penguji 2 dari KK lain"]
    cols = calon_columns(hdr)
    assert len(cols) == 8, cols                      # 6 same-KK plus 2 cross-KK
    assert [i for i, x in cols if x] == [15, 16], cols  # both duplicates survive

    assert baris_bergeser({"KK": "S1 Teknologi Informasi"}) is True
    assert baris_bergeser({"KK": "CITI"}) is False

    # C13. Header sungguhannya "Topik TA Capstone/Wrap Entre", jadi dicari lewat
    # potongan kata. Sheet selain SEAL tidak punya kolom ini sama sekali.
    assert kolom_capstone(["No", "NIM", "Dosen Wali",
                           "Topik TA Capstone/Wrap Entre", "Judul"]) == 3
    assert kolom_capstone(["No", "NIM", "Judul"]) is None

    # Tab lookup, with a fake sheet: the behaviour worth testing is the two refusals,
    # and neither of them needs Google.
    class W:
        def __init__(self, t): self.title = t

    class S:
        def __init__(self, *t): self._w = [W(x) for x in t]
        def worksheets(self): return self._w

    sh = S("DATA DOSEN 2526-1", "PENGUJI 2526-1", "DISTRIBUS DOSEN 2526-1")
    assert cari_tab(sh, AWALAN_MAHASISWA).title == "PENGUJI 2526-1"
    assert cari_tab(sh, AWALAN_DISTRIBUSI).title == "DISTRIBUS DOSEN 2526-1",         "awalan harus memaafkan huruf I yang hilang di sheet asli"
    assert cari_tab(sh, AWALAN_KETERSEDIAAN, wajib=False) is None
    try:
        cari_tab(sh, AWALAN_KETERSEDIAAN)
        raise AssertionError("tab wajib yang tidak ada harus melempar")
    except ValueError as e:
        assert "Tab yang ada" in str(e)
    try:
        cari_tab(S("PENGUJI 2526-1", "PENGUJI 2526-2"), AWALAN_MAHASISWA)
        raise AssertionError("dua tab dengan awalan sama harus melempar")
    except ValueError as e:
        assert "satu semester" in str(e).lower()
    assert suffix_semester("PENGUJI 2526-1", AWALAN_MAHASISWA) == "2526-1"

    print("OK, header asli terpetakan, kolom calon penguji terbaca, "
          "geser kolom terdeteksi, pencarian tab lulus")
