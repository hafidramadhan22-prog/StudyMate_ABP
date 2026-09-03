"""
Write dummy data into a Google Sheet, using the REAL column layout.

Nothing here is real data. Names, codes, NIMs are all invented. But the structure is
copied exactly from the source workbooks, including the awkward parts: the duplicated
"Calon Dosen Penguji 2 dari KK lain" header, the Ruangan tab with no header row, and
lecturer rank living in a different table from lecturer contacts.

The rows deliberately reproduce the nine defects found in the real files. Each is
marked CACAT. If you tidy them up, the importer stops being tested by this fixture.

Two fixtures, selected by flag, because they test different things.

  python -m scripts.buat_dummy           clean data, every row valid
  python -m scripts.buat_dummy --cacat   the same data with 11 real defects seeded

Clean is the default because most testing is about the happy path: linking, availability,
blasting. Broken rows just get in the way there.

The defective fixture still matters, and its defects are copies of what is actually in
the source file today, not invented: #N/A across 193 students, one shifted row, a
duplicate NIM, a lecturer master split across two files. Validation is what found the
broken lookup formula blocking 40 percent of the real data, and a fixture that is always
clean would let that check rot unnoticed.

Standard format is the admin's responsibility. Catching a breach of it is ours.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import sheet_format as F  # noqa: E402
from app.config import need  # noqa: E402
from app.sheets import open_sheet, write_tab  # noqa: E402

# Tab tujuan dicari lewat awalannya, bukan disebut namanya. Nama tab di sheet admin
# membawa suffix semester: "DATA DOSEN 2526-1", bukan "DATA DOSEN". Menulis nama
# telanjang membuat tab KEDUA di sebelah miliknya, dan sesudah itu importir menolak
# jalan sama sekali karena dua tab menjawab awalan yang sama.
#
# Itu bukan dugaan, itu yang terjadi tanggal 5 Agustus: empat tab kembar muncul di
# spreadsheet admin dan harus dihapus tangan. Nama dasar di sebelah kanan hanya dipakai
# kalau tabnya memang belum ada.
TUJUAN = [
    (F.AWALAN_DOSEN, "DATA DOSEN"),
    (F.AWALAN_RUANG, "RUANGAN"),
    (F.AWALAN_MAHASISWA, "PENGUJI"),
]

# ---------------------------------------------------------------- lecturers, rank
# Mirrors sheet "Dosen FIF25725". Note it has no email or phone: those live in a
# different workbook entirely, which is where the missing-data gap comes from.
# Delapan kolom, sama persis dengan tab admin yang sungguhan. Email dan Status ada DI
# SINI, bukan di tab terpisah: dua berkas dosen disatukan admin pada 30 Juli, dan berkas
# ini masih menulis tata letak sebelum penyatuan itu.
DOSEN_JFA_HEADER = ["KODE", "NAMA PEGAWAI FULL GELAR", "PROGRAM STUDI",
                    "Pendidikan Terakhir", "Kelompok Keahlian Baru", "JFA",
                    "Email", "Status"]
DOSEN_JFA = [
    ["AAA", "Dr. Andi Pratama",      "PRODI S1 INFORMATIKA", "S3", "CITI", "Lektor", "andi@example.ac.id"    , "Aktif"],
    ["BBB", "Budi Santoso, M.T.",    "PRODI S1 INFORMATIKA", "S2", "CITI", "Asisten Ahli", "budi@example.ac.id"    , "Aktif"],
    ["CCC", "Dr. Citra Dewi",        "PRODI S1 INFORMATIKA", "S3", "DSIS", "Lektor Kepala", "citra@example.ac.id"   , "Aktif"],
    ["DDD", "Dedi Kurniawan, M.Kom", "PRODI S1 INFORMATIKA", "S2", "DSIS", "NJAD", "dedi@example.ac.id"    , "Aktif"],
    ["EEE", "Prof. Endah Wulandari", "PRODI S1 INFORMATIKA", "S3", "SEAL", "Guru Besar", "endah@example.ac.id"   , "Aktif"],
    ["FFF", "Fajar Nugroho, M.T.",   "PRODI S1 INFORMATIKA", "S2", "SEAL", "Lektor", "fajar@example.ac.id"   , "Aktif"],
    ["GGG", "Gita Permata, M.Kom",   "PRODI S1 INFORMATIKA", "S2", "CITI", "Asisten Ahli", "gita@example.ac.id"    , "Aktif"],
    ["HHH", "Dr. Hadi Saputra",      "PRODI S1 INFORMATIKA", "S3", "DSIS", "Lektor", "hadi@example.ac.id"    , "Aktif"],
    # CACAT 1: no JFA. Rule C3 cannot be evaluated, so the API must say so, not guess.
    ["III", "Indra Maulana, M.T.",   "PRODI S1 INFORMATIKA", "S2", "SEAL", "", "indra@example.ac.id"   , "Aktif"],
    ["JJJ", "Joko Waluyo, M.Kom",    "PRODI S1 INFORMATIKA", "S2", "CITI", "Asisten Ahli", "joko@example.ac.id"    , "Aktif"],
    ["LLL", "Dr. Lukman Hakim",      "PRODI S1 INFORMATIKA", "S3", "SEAL", "Lektor", ""                      , "Aktif"],
    # CACAT 2: KKK is absent here entirely but present in the contacts tab below.
    # That mismatch is the real 161-versus-183 gap in miniature.
]

# ---------------------------------------------------------------- rooms
# The real Ruangan tab has NO header row. Data starts at row 1.
RUANG = [
    ["TULT 0501"], ["TULT 0502"], ["TULT 0503"], ["TULT 0504"], ["TULT 0505"],
    # CACAT 4: duplicate. Real sheet has 26 rows but 25 distinct rooms.
    ["TULT 0501"],
]

# ---------------------------------------------------------------- students
# Exact header of "PENGUJI 2526-1", including the two identically named cross-KK
# columns. Anything keyed by header name loses one of them silently.
MHS_HEADER = ["No", "NIM", "Nama", "Dosen Wali", "Judul Tugas Akhir", "KK", "Prodi",
              "Pemb 1", "Pemb 2",
              "Calon Penguji 1", "Calon Penguji 2", "Calon Penguji 3",
              "Calon Penguji 4", "Calon Penguji 5", "Calon Penguji 6",
              "Calon Dosen Penguji 2 dari KK lain",
              "Calon Dosen Penguji 2 dari KK lain",
              # Skema, dan letaknya di UJUNG dengan sengaja. Kolom calon penguji
              # dibaca lewat POSISI (`CALON_PREFIX`), jadi menyisipkan kolom baru
              # di tengah akan menggeser keenamnya diam-diam. Tab admin yang
              # sungguhan belum punya kolom ini; importir memang membolehkannya
              # tidak ada, dan fixture inilah yang membuktikan jalurnya jalan
              # ketika ada. Tanpa ini ekspor SIPETA menulis REGULER untuk semua
              # orang dan tidak ada yang tahu tebakan itu tidak pernah teruji.
              "Skema"]

P = "S1 Informatika"
MAHASISWA = [
    [1, "1301220001", "Ahmad Fauzi",     "AAA", "Deteksi Anomali Jaringan",  "CITI", P, "AAA", "BBB", "CCC", "GGG", "", "", "", "", "", "", "SIPETA"],
    [2, "1301220002", "Bella Anggraini", "BBB", "Sistem Rekomendasi Kuliah", "CITI", P, "BBB", "GGG", "AAA", "JJJ", "", "", "", "", "", "", "SIPETA"],
    [3, "1301220003", "Chandra Wijaya",  "CCC", "Klasifikasi Citra Medis",   "DSIS", P, "CCC", "DDD", "HHH", "AAA", "", "", "", "", "", "", "Formulir"],
    [4, "1301220004", "Dinda Safitri",   "HHH", "Analisis Sentimen Ulasan",  "DSIS", P, "HHH", "",    "CCC", "DDD", "", "", "", "", "", "", "SIPETA"],
    [5, "1301220005", "Eka Ramadhan",    "EEE", "Optimasi Rute Pengiriman",  "SEAL", P, "EEE", "FFF", "LLL", "III", "", "", "", "", "", "", "HMS"],
    # CACAT 5: broken lookup. In the real sheet #N/A fills both candidate columns for
    # 193 students. One formula, not 193 mistakes, and the report must say so.
    [6, "1301220006", "Fitri Handayani", "FFF", "Keamanan API Terdistribusi", "SEAL", P, "FFF", "LLL", "#N/A", "#N/A", "", "", "", "", "", "", ""],
    [7, "1301220007", "Galih Prasetyo",  "GGG", "Prediksi Kelulusan",        "CITI", P, "GGG", "AAA", "BBB", "JJJ", "", "", "", "", "", "", "SIPETA"],
    # CACAT 6: both supervisors the same person. One row like this made the whole real
    # instance INFEASIBLE in 0.6 s without naming the row.
    [8, "1301220008", "Hana Puspita",    "DDD", "Segmentasi Pelanggan",      "DSIS", P, "DDD", "DDD", "CCC", "HHH", "", "", "", "", "", "", "SIPETA"],
    # CACAT 7: supervisor code not in the lecturer master.
    [9, "1301220009", "Irfan Hidayat",   "",    "Kompresi Data Sensor",      "SEAL", P, "ZZZ", "EEE", "FFF", "LLL", "", "", "", "", "", "", "sipeta"],
    # CACAT 8: boolean True where a code belongs, plus "pengganti sidang" text.
    [10, "1301220010", "Joko Susilo",    "JJJ", "Chatbot Layanan Akademik",  "CITI", P, "JJJ", "BBB", True, "pengganti sidang", "AAA", "", "", "", "", "", "Formulir"],
    # CACAT 9: supervisor listed as candidate examiner for their own student (C11).
    # Only CCC is dropped, leaving DDD alone, so the row is rejected for too few.
    [11, "1301220011", "Kirana Melati",  "CCC", "Visualisasi Data Akademik", "DSIS", P, "CCC", "HHH", "CCC", "DDD", "", "", "", "", "", "", "SIPETA"],
    # CACAT 10: shifted row. Judul sits in Dosen Wali, prodi sits in KK, True in Pemb 2.
    [12, "1301220012", "Lintang Cahya",  "Deteksi Plagiarisme Kode", "SEAL", P, "LLL", "EEE", True, "III", "FFF", "", "", "", "", "", "", "HMS"],
    # CACAT 11: duplicate NIM. Real file repeats some. The second must be reported,
    # not stored, or one student ends up with two defences.
    [13, "1301220001", "Ahmad Fauzi",    "AAA", "Deteksi Anomali Jaringan",  "CITI", P, "AAA", "BBB", "CCC", "GGG", "", "", "", "", "", "", "SIPETA"],
    # Both cross-KK columns filled. A dict keyed by header would keep only one.
    [14, "1301220014", "Maya Larasati",  "AAA", "Analisis Beban Server",     "CITI", P, "AAA", "", "", "", "", "", "", "", "BBB", "DDD", ""],
]


def _bersihkan():
    """Strip the seeded defects so every row is valid."""
    import copy
    djfa = copy.deepcopy(DOSEN_JFA)
    for d in djfa:
        if not d[5]:
            d[5] = "Lektor"                      # CACAT 1: missing JFA
    djfa.append(["KKK", "Kartika Sari, M.T.", "PRODI S1 INFORMATIKA", "S2",
                 "DSIS", "Lektor", "kartika@example.ac.id", "Aktif"])
    for d in djfa:
        if not d[6]:
            d[6] = f"{d[0].lower()}@example.ac.id"   # CACAT 3: no contact
    ruang = [r for i, r in enumerate(RUANG) if r not in RUANG[:i]]  # CACAT 4: duplicate

    baik = []
    for row in MAHASISWA:
        r = list(row)
        if r[1] == "1301220006":
            r[9], r[10] = "JJJ", "BBB"           # CACAT 5: #N/A
        if r[1] == "1301220008":
            r[8] = "AAA"                         # CACAT 6: both supervisors the same
        if r[1] == "1301220009":
            r[7] = "III"                         # CACAT 7: unknown code
        if r[1] == "1301220010":
            r[9], r[10] = "AAA", "GGG"           # CACAT 8: True and status text
        if r[1] == "1301220011":
            r[9] = "AAA"                         # CACAT 9: own supervisor as candidate
        if r[1] == "1301220012":                 # CACAT 10: shifted columns
            r = [12, "1301220012", "Lintang Cahya", None, "Deteksi Plagiarisme Kode",
                 "SEAL", P, "LLL", "EEE", "III", "FFF", "", "", "", "", "", "",
                 "HMS"]
        if r[1] == "1301220009":
            r[17] = "SIPETA"                     # CACAT 12: skema huruf kecil
        if r[0] == 13:
            continue                             # CACAT 11: duplicate NIM
        baik.append(r)
    return djfa, ruang, baik


def periksa_bentuk() -> None:
    """Setiap baris selebar headernya, dan kolom Skema benar-benar ada.

    Dijalankan sebelum menulis, bukan sesudah, karena tujuannya spreadsheet admin yang
    sungguhan: satu baris yang kelebihan atau kekurangan sel menggeser seluruh kolom di
    sebelah kanannya, dan yang membaca hasilnya orang, bukan uji.

    Lebar barisnya diperiksa karena kolom calon penguji dibaca lewat POSISI. Baris yang
    bergeser satu sel tetap terbaca dan menghasilkan penguji yang salah, tanpa error.
    """
    from app import sheet_format as F
    assert F.kolom_skema(MHS_HEADER) is not None, \
        "kolom Skema hilang dari header, importir tidak akan pernah membacanya"
    for judul, baris in (("cacat", MAHASISWA), ("bersih", _bersihkan()[2])):
        for r in baris:
            assert len(r) == len(MHS_HEADER), (
                f"fixture {judul}: baris {r[1]} punya {len(r)} sel, "
                f"header {len(MHS_HEADER)}")


def main() -> None:
    import sys
    cacat = "--cacat" in sys.argv
    periksa_bentuk()
    djfa, ruang, mhs = ((DOSEN_JFA, RUANG, MAHASISWA) if cacat else _bersihkan())

    # --email you@telkomuniversity.ac.id memasang alamat itu pada dosen AAA.
    #
    # Tanpa ini menguji penautan akun mustahil: alamat dummy berakhiran example.ac.id,
    # SMTP-nya sungguhan, jadi kode OTP dikirim ke domain yang tidak ada dan dosennya
    # tidak pernah menerima apa pun. Uji A2 sampai A8 mati di situ, dan seluruh bagian
    # lain yang butuh akun tertaut ikut mati bersamanya.
    if "--email" in sys.argv:
        alamat = sys.argv[sys.argv.index("--email") + 1]
        djfa = [list(b) for b in djfa]
        for b in djfa:
            if b[0] == "AAA":
                b[6] = alamat
        print(f"Dosen AAA memakai alamat {alamat}, jadi kode OTP-nya benar-benar sampai.")
    sh = open_sheet(need("SHEET_ID"))
    isi = {F.AWALAN_DOSEN: (DOSEN_JFA_HEADER, djfa),
           F.AWALAN_RUANG: ([], ruang),          # no header, as in the real file
           F.AWALAN_MAHASISWA: (MHS_HEADER, mhs)}
    n = {}
    for awalan, dasar in TUJUAN:
        judul = F.judul_tab_tulis(sh, awalan, dasar)
        header, baris = isi[awalan]
        n[judul] = write_tab(sh, judul, header, baris)
    print(f"OK, ditulis ke '{sh.title}' ({'DENGAN CACAT' if cacat else 'DATA BERSIH'}):")
    for tab, jml in n.items():
        print(f"  {tab}: {jml} baris")
    if cacat:
        # Angka yang diharapkan disebut sejelas ini karena "11 cacat" lalu "6 ditolak"
        # terbaca seperti ada yang bocor. Tidak. Cacat yang bukan tentang satu baris
        # mahasiswa memang tidak boleh menolak baris mana pun, dan penguji perlu tahu
        # itu sebelum melapor bug yang tidak ada.
        print("\n11 cacat sengaja ditanam, semuanya salinan dari berkas asli.")
        print("Yang diharapkan muncul di laporan impor:")
        print("   7 mahasiswa masuk")
        print("   6 baris DITOLAK   cacat 5, 6, 7, 8, 9, 10 (masing-masing satu baris)")
        print("   1 NIM ganda       cacat 11, dihitung terpisah, bukan sebagai ditolak")
        print("   2 peringatan      cacat 8 dan 9 menyisakan catatan")
        print("   1 ruang duplikat  cacat 4")
        print("   1 dosen tanpa JFA cacat 1")
        print("\nCacat 2 dan 3 tidak berdampak lagi sejak data dosen disatukan admin")
        print("30 Juli: email kini satu tab dengan JFA, jadi tidak ada lagi yang bolong.")
    else:
        print("\nSemua baris sah. Harapan impor: nol penolakan.")
        print("Untuk menguji validasi: python -m scripts.buat_dummy --cacat")


if __name__ == "__main__":
    main()
