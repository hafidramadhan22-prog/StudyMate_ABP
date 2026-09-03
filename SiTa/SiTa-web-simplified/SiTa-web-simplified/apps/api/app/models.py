"""
SiTa database schema, v4.0.

Materialised from docs/ARCHITECTURE.md section 5. Replaces the 20-table M0 schema,
which was unlocked at the v4.0 pivot because it described a different product.

Conventions:
- apps/api is the SOLE writer (P-01). Hermes and scripts go through the API.
- Portable types only: no JSONB, no native PG enums. Runs on SQLite now, Postgres later
  with no model changes. SAEnum becomes VARCHAR plus CHECK on SQLite.
- Nothing is deleted. Rejected rows are kept with a reason (layak_dijadwalkan).
"""
from __future__ import annotations

import enum
from datetime import date, datetime, time

from sqlalchemy import (
    JSON, BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, SmallInteger,
    String, Text, Time, UniqueConstraint,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------- enums
# Timestamps use the application clock, not the database clock. SQLite's func.now()
# returns UTC while every other timestamp in this codebase comes from datetime.now(),
# so an audit row read "09:45" for something that happened at 16:45 and any comparison
# between the two families was silently seven hours wrong. One clock, the local one,
# because every reader of these times is in the same room as the sidang.
class StatusPeriode(str, enum.Enum):
    impor = "impor"
    kumpul_ketersediaan = "kumpul_ketersediaan"
    dijadwalkan = "dijadwalkan"
    disetujui = "disetujui"
    final = "final"


class SumberKetersediaan(str, enum.Enum):
    telegram = "telegram"
    manual = "manual"


class JenisBlast(str, enum.Enum):
    ketersediaan = "ketersediaan"
    jadwal = "jadwal"
    reminder = "reminder"


class StatusJadwal(str, enum.Enum):
    """One sitting's lifecycle, following alur-jadwal.md section 11.

    The bug worth remembering: `setujui()` used to move a sitting from draft into
    `menunggu_approval`, so "approve" left it in a state whose name says it still needs
    approving, and the same function then refused to approve it again. The transition
    was right for the WRITE step and wrong for the approve step. Writing to the sheet is
    what puts a sitting up for approval; approving is what takes it out.

    One state here is not in the diagram. The diagram goes straight from
    MENUNGGU_APPROVAL to DIBLAST on approve, but section 7 item 6 treats approve as a
    gate ("tanpa approve, tidak ada blast") and section 8 item 1 has the blast follow
    it. Approving 483 sittings and messaging every lecturer in the same keystroke is not
    something to do by accident, so `disetujui` sits between them. Needs a changelog
    entry per CLAUDE.md principle 8.
    """
    draft = "draft"                       # DISUSUN: solver produced it
    menunggu_approval = "menunggu_approval"   # written to the sheet, admin notified
    disetujui = "disetujui"               # admin approved, not yet sent
    diblast = "diblast"                   # sent to the lecturers
    diterima = "diterima"
    dispute = "dispute"
    final = "final"


class Peran(str, enum.Enum):
    pemb1 = "pemb1"
    pemb2 = "pemb2"
    penguji1 = "penguji1"
    penguji2 = "penguji2"


class Respons(str, enum.Enum):
    menunggu = "menunggu"
    terima = "terima"
    dispute = "dispute"


# ---------------------------------------------------------------- reference data
class Dosen(Base):
    __tablename__ = "dosen"

    kode: Mapped[str] = mapped_column(String(3), primary_key=True)
    nama: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    hp: Mapped[str | None] = mapped_column(Text, nullable=True)
    kk: Mapped[str | None] = mapped_column(Text, nullable=True)
    prodi: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Nullable on purpose: 74 of 242 lecturer codes have no rank in any source file.
    # Null means rule C3 cannot be evaluated, and the API must say so instead of guessing.
    jfa: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Read from the Status column the admin added on 31 July, for rule C8: a lecturer
    # with no supervising and no examining has to have their status checked (studying
    # abroad? on leave?). The bot reports it; the admin decides.
    status_kepegawaian: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Row position in DATA DOSEN. Kept so the workload tab can be written back in the
    # admin's own order: she reads it against her source tab line by line, and any
    # other order makes her hunt.
    urutan: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    # BigInteger, bukan Integer: ID Telegram melewati batas 32-bit (2147483647) sejak
    # sekitar 2021, jadi siapa pun dengan akun baru gagal menaut dengan
    # "integer out of range" di PostgreSQL. Tak terlihat berbulan-bulan karena SQLite
    # menyimpan integer secara dinamis dan selalu lolos di laptop. Ketahuan 20 Agustus
    # 2026, waktu admin penguji pertama dengan ID di atas batas itu hendak ditambahkan.
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Ruang(Base):
    __tablename__ = "ruang"
    # Deduplicate on import: the source sheet has 26 rows but 25 distinct rooms.
    nama: Mapped[str] = mapped_column(Text, primary_key=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)


class Sesi(Base):
    __tablename__ = "sesi"
    # A table, not a constant, so changing session times is a data edit not a code edit.
    # Session 3 was disputed between the meeting notes and the source file (TANYA-7);
    # settled 31 July in favour of the file, 13.00-14.30.
    nomor: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    mulai: Mapped[time] = mapped_column(Time)
    selesai: Mapped[time] = mapped_column(Time)


# ---------------------------------------------------------------- per period
class Periode(Base):
    __tablename__ = "periode"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nama: Mapped[str] = mapped_column(Text)
    tanggal_mulai: Mapped[date] = mapped_column(Date)
    tanggal_selesai: Mapped[date] = mapped_column(Date)
    sheet_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Last day a lecturer may still send availability. Bu Lathifah asked for this to be
    # a third period input beside the sheet and the dates (TANYA-28): whoever has not
    # answered by then gets listed and chased by hand, one by one.
    #
    # Nullable because an admin may genuinely not have one yet, and a bot that cannot be
    # started without a date nobody has decided is a bot nobody starts. Saying so takes
    # an explicit "tanpa batas", so an absent deadline is always a choice, never a slip.
    batas_ketersediaan: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Tanggal di dalam rentang yang TIDAK boleh dipakai sidang, ISO dipisah koma.
    # Tanggal merah dan hari yang prodi memang meliburkan sidangnya.
    #
    # Akhir pekan TIDAK disimpan di sini; itu dibuang `bangun_input` karena bisa dihitung
    # dari kalender. Yang di sini justru yang tidak bisa dihitung: FIF melewati 26
    # Desember dan 1 Januari pada periode 2526-1, dan tidak ada aturan kalender yang
    # menghasilkan keduanya.
    #
    # Satu kolom teks, bukan tabel sendiri. Isinya paling banyak belasan tanggal, tidak
    # pernah ditanya balik ("periode mana saja yang menutup 1 Januari?"), dan tabel baru
    # berarti migrasi Alembic plus relasi yang harus dibaca orang berikutnya. Kalau suatu
    # saat tiap tanggal perlu membawa alasannya sendiri, barulah tabel.
    tanggal_tutup: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[StatusPeriode] = mapped_column(
        SAEnum(StatusPeriode), default=StatusPeriode.impor
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Mahasiswa(Base):
    __tablename__ = "mahasiswa"
    __table_args__ = (UniqueConstraint("periode_id", "nim"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    periode_id: Mapped[int] = mapped_column(ForeignKey("periode.id"))
    nim: Mapped[str] = mapped_column(Text)
    nama: Mapped[str] = mapped_column(Text)
    judul: Mapped[str | None] = mapped_column(Text, nullable=True)
    kk: Mapped[str | None] = mapped_column(Text, nullable=True)
    prodi: Mapped[str | None] = mapped_column(Text, nullable=True)
    skema: Mapped[str | None] = mapped_column(Text, nullable=True)
    # C13: a Capstone defence occupies two consecutive sessions, 08.00-11.30 or
    # 13.00-16.30. Defaults False, because no column identifies these students yet
    # (TANYA-26) and scheduling a normal defence across two slots would waste a room.
    dua_sesi: Mapped[bool] = mapped_column(Boolean, default=False)
    pemb1: Mapped[str | None] = mapped_column(ForeignKey("dosen.kode"), nullable=True)
    pemb2: Mapped[str | None] = mapped_column(ForeignKey("dosen.kode"), nullable=True)
    # Holds values like "pengganti sidang" that pollute the candidate columns in the
    # CITI sheet. Pulling them out here is what stops the parser reading them as codes.
    status_khusus: Mapped[str | None] = mapped_column(Text, nullable=True)
    # A rejected row is kept, not dropped, so the admin can see and fix it.
    layak_dijadwalkan: Mapped[bool] = mapped_column(Boolean, default=True)
    alasan_tidak_layak: Mapped[str | None] = mapped_column(Text, nullable=True)
    sheet_row: Mapped[int | None] = mapped_column(Integer, nullable=True)


class CalonPenguji(Base):
    __tablename__ = "calon_penguji"
    # A table, not columns: the source has up to 6 candidate columns plus 2 cross-KK
    # columns, and that count keeps changing.
    mahasiswa_id: Mapped[int] = mapped_column(ForeignKey("mahasiswa.id"), primary_key=True)
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"), primary_key=True)
    urutan: Mapped[int] = mapped_column(SmallInteger)
    dari_kk_lain: Mapped[bool] = mapped_column(Boolean, default=False)


class Ketersediaan(Base):
    __tablename__ = "ketersediaan"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    periode_id: Mapped[int] = mapped_column(ForeignKey("periode.id"))
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    tanggal: Mapped[date] = mapped_column(Date)
    sesi: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # null = whole day
    bisa: Mapped[bool] = mapped_column(Boolean, default=False)
    sumber: Mapped[SumberKetersediaan] = mapped_column(SAEnum(SumberKetersediaan))
    # The lecturer's original sentence, kept so a wrong parse can be traced later.
    pesan_asli: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Nothing counts until this is set. Human-in-the-loop made physical (P-04).
    dikonfirmasi_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class JenisPermintaan(str, enum.Enum):
    tunggu_loa = "tunggu_loa"       # schedule this student late, paper not accepted yet
    plot_khusus = "plot_khusus"     # put this student on this date, or with this examiner
    lainnya = "lainnya"


class StatusPermintaan(str, enum.Enum):
    baru = "baru"
    dibaca = "dibaca"
    diterapkan = "diterapkan"
    ditolak = "ditolak"


class Permintaan(Base):
    __tablename__ = "permintaan"
    # Free-form requests from lecturers, stored verbatim first and parsed second.
    #
    # The real form has one catch-all box, and lecturers put three different things in
    # it: pin a student to a date, ask for a particular examiner, and plain availability
    # that leaked out of the box above. Anything we cannot parse still has to reach the
    # admin, so the original sentence is the record and the parsed fields are a bonus.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    periode_id: Mapped[int] = mapped_column(ForeignKey("periode.id"))
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    jenis: Mapped[JenisPermintaan] = mapped_column(SAEnum(JenisPermintaan))
    teks_asli: Mapped[str] = mapped_column(Text)
    nim: Mapped[str | None] = mapped_column(Text, nullable=True)
    tanggal: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Session, and only when the lecturer demanded one rather than suggested it (Iqbal,
    # 11 August). "harus sesi 2" and "hanya bisa sesi 2" bind; "usul sesi 2" does not and
    # stays a note for the admin in `catatan`.
    #
    # Null therefore means two different things that are the same thing in practice: no
    # session was mentioned, or one was mentioned without insisting. Both leave the solver
    # free to choose, which is the safe direction. The obligation test is a third guessing
    # layer on a path that already has two, so its word list is small, closed, and
    # defaults to NOT binding: unsure means free.
    sesi_wajib: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    catatan: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[StatusPermintaan] = mapped_column(
        SAEnum(StatusPermintaan), default=StatusPermintaan.baru)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class SesiDosen(Base):
    __tablename__ = "sesi_dosen"
    # Which question a lecturer is currently answering. Kept in the database rather
    # than in memory so a restart does not drop someone mid-sentence, which for a
    # lecturer looks like the bot ignoring them.
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"), primary_key=True)
    mode: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Verifikasi(Base):
    __tablename__ = "verifikasi"
    # A pending claim: this Telegram account says it belongs to this lecturer code, and
    # a code was emailed to that lecturer's address to prove it.
    #
    # Keyed by telegram_id, not by lecturer code, because the claim belongs to the
    # account making it. Keying by code would let one person's pending attempt block
    # everyone else's, and would lose track of who is actually waiting.
    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    otp: Mapped[str] = mapped_column(String(6))
    dikirim_ke: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Counted so a six-digit code cannot be brute forced. A million combinations is a
    # lot for a person and nothing at all for a script.
    percobaan: Mapped[int] = mapped_column(Integer, default=0)
    lewat_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Blast(Base):
    __tablename__ = "blast"
    # dibalas_at still null after N days is what makes automatic reminders possible.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    periode_id: Mapped[int] = mapped_column(ForeignKey("periode.id"))
    jenis: Mapped[JenisBlast] = mapped_column(SAEnum(JenisBlast))
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    dikirim_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    dibalas_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    isi: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------------------------------------------------------------- schedule
class Jadwal(Base):
    __tablename__ = "jadwal"
    # A slot is the triple (tanggal, sesi, ruang). versi increments on every re-solve
    # so dispute history is not lost.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    periode_id: Mapped[int] = mapped_column(ForeignKey("periode.id"))
    mahasiswa_id: Mapped[int] = mapped_column(ForeignKey("mahasiswa.id"))
    tanggal: Mapped[date] = mapped_column(Date)
    sesi: Mapped[int] = mapped_column(SmallInteger)
    ruang: Mapped[str] = mapped_column(ForeignKey("ruang.nama"))
    penguji1: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    penguji2: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    status: Mapped[StatusJadwal] = mapped_column(SAEnum(StatusJadwal), default=StatusJadwal.draft)
    versi: Mapped[int] = mapped_column(Integer, default=1)
    # C: what this sitting looked like before it moved, or null when it never moved.
    # Bu Lathifah asked for changes to be MARKED, twice (13:43, 45:06), and her reason
    # was not tidiness: one moved sitting changes the room booking, the snack order, and
    # the honorarium for four lecturers. Whoever handles those needs to see which rows
    # moved without diffing two spreadsheets by eye.
    #
    # Only set when the sitting had already been sent out and then changed. A draft that
    # shifts before anyone saw it has not changed anything in the world, and marking it
    # would bury the handful of real changes in hundreds of meaningless ones.
    #
    # One previous value, not a chain, and on the row itself rather than in a history
    # table: what anyone actually asks is "did this move, and from where", read at the
    # same moment as the sitting. AuditLog already keeps the coarse trail per re-solve.
    sebelumnya: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    sheet_row: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class ResponsJadwal(Base):
    __tablename__ = "respons_jadwal"
    # The Accept/Dispute matrix. Answers the admin's real question: who has not replied.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jadwal_id: Mapped[int] = mapped_column(ForeignKey("jadwal.id"))
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    peran: Mapped[Peran] = mapped_column(SAEnum(Peran))
    respons: Mapped[Respons] = mapped_column(SAEnum(Respons), default=Respons.menunggu)
    alasan: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Undangan(Base):
    __tablename__ = "undangan"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jadwal_id: Mapped[int] = mapped_column(ForeignKey("jadwal.id"))
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    email: Mapped[str | None] = mapped_column(Text, nullable=True)
    ics_uid: Mapped[str | None] = mapped_column(Text, nullable=True)
    dikirim_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str | None] = mapped_column(Text, nullable=True)


class Riwayat(Base):
    __tablename__ = "riwayat"
    # One past sitting. The input rules C2 and C6 both need, and neither had.
    #
    # Stored per sitting rather than as ready-made counts, because the two rules ask
    # different questions of the same rows: C2 asks who examines in this KK at all, C6
    # asks who tends to sit beside whom. Counts made for one answer the other badly.
    #
    # Deliberately NOT tied to periode.id. History outlives the periods in this database
    # and the first load is a spreadsheet from a semester the system never ran.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sumber: Mapped[str] = mapped_column(Text)          # label semester, apa adanya
    nim: Mapped[str] = mapped_column(Text)
    kk: Mapped[str | None] = mapped_column(Text, nullable=True)
    pemb1: Mapped[str | None] = mapped_column(Text, nullable=True)
    pemb2: Mapped[str | None] = mapped_column(Text, nullable=True)
    penguji1: Mapped[str] = mapped_column(Text)
    penguji2: Mapped[str] = mapped_column(Text)
    tanggal: Mapped[date | None] = mapped_column(Date, nullable=True)
    # One sitting per student per source. The real file keeps three tabs of the same
    # schedule at different stages of editing, so importing it twice, or importing all
    # three tabs, would triple every pair and make C6 prefer an artefact.
    __table_args__ = (UniqueConstraint("sumber", "nim"),)


class TopikDosen(Base):
    __tablename__ = "topik_dosen"
    # Topik keahlian dosen dari Data Sipprop.xlsx (principle 6: SiPProp satu-satunya
    # sumber untuk data topik). Dipakai C17 dan C18 saat mencari penguji pengganti.
    #
    # TIDAK ber-foreign-key ke dosen.kode, dengan alasan yang sama seperti riwayat: ini
    # data rujukan yang hidup lebih lama daripada satu periode, dan harus bisa diimpor
    # sebelum data dosen sungguhan masuk (TANYA-40 masih menunggu SDM).
    #
    # BELUM TERSAMBUNG KE APA PUN, DAN ITU DISENGAJA (keputusan Iqbal, 10 Agustus).
    # Pencocokan topik otomatis tidak masuk lingkup KP ini: penguji pengganti dicari
    # admin, `ganti_penguji` yang memvalidasi. Tabel ini terisi supaya datanya tidak
    # hilang, bukan karena ada yang memakainya. Lihat Tahap 3b di LANGKAH-BERIKUTNYA.md
    # sebelum menyambungkannya — ada dua syarat yang harus benar dulu.
    #
    # DATANYA TIDAK LENGKAP, dan itu menentukan cara pakainya kalau nanti dipakai.
    # Diukur 10 Agustus: 110 dari 183 dosen resmi punya topik, 73 tidak. Jadi topik boleh
    # MENGURUTKAN calon yang sudah sah, tidak boleh MENGGUGURKAN. Menyaring dengan kolom
    # yang kosong pada 40 persen orang akan melenyapkan mereka tanpa suara, persis
    # jebakan yang sudah ditulis di C3 solver soal 74 kode tanpa JFA.
    dosen_kode: Mapped[str] = mapped_column(Text, primary_key=True)
    kk: Mapped[str | None] = mapped_column(Text, nullable=True)
    topik: Mapped[str] = mapped_column(Text)
    deskripsi: Mapped[str | None] = mapped_column(Text, nullable=True)


class Tautan(Base):
    __tablename__ = "tautan"
    # Deep link: satu tautan di email yang, sekali diketuk, menautkan akun Telegram
    # dosen tanpa mengetik kode dan tanpa OTP (temuan demo butir 1).
    #
    # Tokennya SETARA KUNCI. Siapa pun yang bisa membaca email itu bisa menjawab atas
    # nama dosen tersebut, dan itu memang lebih longgar daripada jalur kode plus OTP.
    # Iqbal memilihnya dengan sadar 12 Agustus, dengan dua pagar yang membuatnya bisa
    # diterima: sekali pakai, dan hangus tujuh hari.
    #
    # `dipakai_at` tidak pernah dikosongkan lagi dan barisnya tidak dihapus, supaya
    # pertanyaan "tautan ini pernah dipakai atau tidak" tetap bisa dijawab sesudahnya.
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    dosen_kode: Mapped[str] = mapped_column(ForeignKey("dosen.kode"))
    periode_id: Mapped[int] = mapped_column(ForeignKey("periode.id"))
    dikirim_ke: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    dipakai_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # BigInteger, sebab yang sama dengan `Dosen.telegram_id` di atas: yang disimpan di
    # sini ID Telegram, dan ID di atas 2147483647 sudah lumrah sejak sekitar 2021.
    # Terlewat waktu ketiga kolom lain diperbaiki 20 Agustus 2026, dan tidak terlihat
    # karena SQLite di laptop menerima angka berapa pun. Di PostgreSQL ia gagal dengan
    # "integer out of range" tepat di detik dosen mengetuk tautan emailnya, yaitu
    # langkah yang paling tidak boleh gagal.
    dipakai_oleh: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class Admin(Base):
    __tablename__ = "admin"
    # Siapa yang boleh bicara dengan bot admin (temuan demo butir 2).
    #
    # Sebelum tabel ini, satu satunya daftarnya `TELEGRAM_ALLOWED_USERS` di berkas .env
    # profil Hermes, di luar repo dan tanpa catatan siapa maupun kenapa. Menambah orang
    # berarti menyunting berkas itu dengan tangan, dan admin prodi memang bertambah,
    # berganti, dan berkurang.
    #
    # Berkas Hermes tetap yang menjaga pintu, karena Hermes yang menerima pesannya.
    # Tabel ini yang menjadi sumber kebenarannya, dan `scripts/admin.py` yang menulis
    # ulang berkas itu dari sini. Satu arah, supaya keduanya tidak pernah berselisih.
    #
    # BOT TIDAK PUNYA ALAT UNTUK MENULIS KE SINI, dan itu disengaja: alat yang bisa
    # menambah admin adalah alat yang bisa memperluas akses bot itu sendiri, lewat satu
    # kalimat yang meyakinkan dari siapa pun yang sudah masuk.
    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nama: Mapped[str] = mapped_column(Text)
    peran: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Prodi yang diurus admin ini, dan KOSONG BERARTI TIDAK DIBATASI. Itulah super
    # admin-nya, dan sengaja bukan peran tersendiri: Pak Rifki menolak menyalin
    # tingkatan hak akses gaya web ke dalam bot (19 Agustus, 8:37). Yang ada cuma admin
    # yang punya prodi dan admin yang tidak.
    #
    # Dipakai hanya untuk menentukan ke mana bot MEMBERI TAHU, bukan untuk membatasi apa
    # yang boleh dilihat atau diubah. Tidak ada yang pernah meminta pembatasan itu, dan
    # tiap kali beliau menyebut admin prodi arahnya keluar: "dia harus dikasih tau kan
    # ke admin prodinya" (7:58).
    #
    # Nilainya kunci pendek, bukan nama panjang: IF, DS, TI, RPL, PJJ. Sebabnya diukur,
    # bukan selera. Mahasiswa menuliskan prodinya "S1 RPL" sementara dosen menuliskannya
    # "S1 Rekayasa Perangkat Lunak", jadi mencocokkan teks mentah akan gagal diam-diam
    # untuk 19 mahasiswa. Pemetaannya di `app/lapor_admin.py`.
    prodi: Mapped[str | None] = mapped_column(Text, nullable=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    catatan: Mapped[str | None] = mapped_column(Text, nullable=True)
    ditambah_oleh: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class AuditLog(Base):
    __tablename__ = "audit_log"
    # Written on every state change (P-05). Lets the admin ask "who changed this and
    # when" six weeks later.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    aktor: Mapped[str] = mapped_column(Text)
    aksi: Mapped[str] = mapped_column(Text)
    entitas: Mapped[str | None] = mapped_column(Text, nullable=True)
    entitas_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)


if __name__ == "__main__":
    # Self-check: models import cleanly and match ARCHITECTURE section 5. No DB needed.
    expected = {
        "dosen", "ruang", "sesi", "periode", "mahasiswa", "calon_penguji",
        "ketersediaan", "permintaan", "sesi_dosen", "blast", "jadwal", "respons_jadwal",
        "undangan", "audit_log", "riwayat", "verifikasi", "topik_dosen", "admin",
        "tautan",
    }
    actual = set(Base.metadata.tables)
    assert actual == expected, f"mismatch: {expected ^ actual}"
    print(f"OK, {len(actual)} tabel terdaftar:")
    for t in sorted(actual):
        print(f"  {t}")
