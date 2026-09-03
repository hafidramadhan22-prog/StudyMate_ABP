"""
Deterministic lecturer flow (alur-jadwal.md section 5, SPEC A-01).

No model touches anything here. Identity, linking, and every fixed reply are plain
code, because this is the surface facing 183 lecturers who cannot check whether the
bot is telling the truth. Today alone the model invented ten students, invented a
spreadsheet tab, and recited stale numbers with full confidence. None of that is
survivable when the reader is a lecturer deciding whether to show up.

The model is still used, but only where the work is genuinely fuzzy: turning a free
sentence into dates and sessions. That result is always echoed back and confirmed by
the lecturer before it is stored, which converts a probabilistic step into a checked
one.

This module is pure: it takes a Telegram user id and a message, and returns what to
say. The Hermes plugin does the talking. That separation is what makes it testable
without a bot, a gateway, or a network.

"""
from __future__ import annotations

import os

import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select

from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Jadwal, JenisPermintaan, Ketersediaan,
                     Mahasiswa, Periode, Permintaan, Respons, ResponsJadwal,
                     Sesi, SesiDosen, StatusJadwal, StatusPeriode,
                     SumberKetersediaan, Verifikasi)
from .verifikasi import mulai as verif_mulai
from .verifikasi import periksa as verif_periksa
from .nlu.ketersediaan import lengkapi_komplemen, urai

KODE_RE = re.compile(r"^[A-Za-z]{3}$")
# Six digits, and nothing else, so a code can never be mistaken for an answer
# to a pending verification or the other way round.
OTP_RE = re.compile(r"^\d{6}$")

# Every dead end must offer a human. A lecturer who cannot get what they need
# from a bot and is not given a person will simply stop replying, and a silent
# lecturer is the failure mode this whole system is built around.
from .config import KONTAK_ADMIN  # noqa: E402

# Written out rather than taken from the system locale: the server's locale is not the
# lecturer's, and "Monday, 03 Aug" reads as broken Indonesian to the people this bot
# exists for.
HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN_ID = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
            "Agustus", "September", "Oktober", "November", "Desember"]


def tgl_id(d, pakai_hari: bool = True) -> str:
    inti = f"{d.day} {BULAN_ID[d.month]} {d.year}"
    return f"{HARI_ID[d.weekday()]}, {inti}" if pakai_hari else inti

YA = ("ya", "iya", "benar", "betul", "sudah benar", "ok", "oke", "sesuai", "y",
      "sip", "siap", "cocok", "setuju", "ya, sudah benar")
UBAH = ("ubah", "salah", "keliru", "tidak", "belum benar", "revisi", "koreksi",
        "perbaiki", "bukan", "n", "ralat", "ubah jawaban", "ubah jawaban saya",
        "ganti", "ganti jawaban", "ubah ketersediaan")
LIHAT = ("lihat jawaban saya", "lihat jawaban", "jawaban saya", "/jawaban",
         "lihat semua jawaban saya",
         "lihat ketersediaan", "lihat")
ISI = ("isi ketersediaan saya", "isi ketersediaan", "isi", "/isi")
LOA = ("loa", "titip", "titip mahasiswa", "tunggu loa", "/loa")
KHUSUS = ("khusus", "permintaan khusus", "permintaan", "/khusus")
BATAL = ("batal", "batalkan", "/batal")
MENU = ("menu", "menu utama", "/menu", "kembali", "/start", "/mulai", "/new",
        "/reset", "/home")
BANTUAN = ("bantuan", "/bantuan", "/help", "help", "panduan")
JADWAL = ("/jadwal", "jadwal saya", "sidang saya", "kapan sidang saya")
PERIODE = ("/periode", "periode", "kapan periodenya")
ADMIN = ("/admin", "hubungi admin", "kontak admin", "admin")
LEPAS = ("/lepas", "/ganti", "lepas tautan", "ganti akun", "bukan saya",
         "ini bukan saya", "salah kode")

# Phrases that mark a proposed replacement slot rather than a statement of
# unavailability. Matched as substrings because they arrive mid-sentence, after the
# reason. See the comment at the dispute branch for why the distinction is not cosmetic.
USUL = ("usul", "dipindah", "pindah ke", "geser", "digeser", "tukar ke", "ditukar",
        "minta di", "mohon di", "bisakah di", "kalau bisa di", "diganti ke")

# Derived from the lists above rather than written out, so adding a command in one
# place cannot leave this set behind. An unknown slash command used to fall through
# to the availability parser and then to the model, which answered "/lepas" with
# "noted, you are free any time" and deleted every stored answer to match. A command
# the bot does not know must be refused, never interpreted.
SEMUA_PERINTAH = frozenset(
    x for grup in (YA, UBAH, LIHAT, ISI, LOA, KHUSUS, BATAL, MENU, BANTUAN,
                   JADWAL, PERIODE, ADMIN, LEPAS)
    for x in grup if x.startswith("/")) | {"/siapa", "/saya", "/status"}

# Inline buttons, as (label, action) pairs. They ride on the message itself rather
# than sitting under the input box, which is what makes a flow feel guided instead of
# open-ended. Their real job is removing guesswork: a lecturer typed "uabh" during
# testing and hit a dead end. A button cannot be misspelled.
#
# The action strings are also accepted as typed text, so nothing depends on buttons
# working. That matters on old clients and when a lecturer scrolls past the message.
TOMBOL_KONFIRMASI = [[("Ya, sudah benar", "ya")], [("Ubah", "ubah")]]
TOMBOL_SUDAH = [[("Lihat jawaban saya", "lihat")], [("Ubah jawaban saya", "ubah")],
                [("Menu utama", "menu")]]
TOMBOL_ISI = [[("Isi ketersediaan saya", "isi")], [("Menu utama", "menu")]]
TOMBOL_KEMBALI = [[("Kembali", "menu")]]
# Untuk balasan SESUDAH jadwal terkirim, waktu menu ketersediaan sudah tidak
# relevan dan yang dosen cari daftar sidangnya.
TOMBOL_JADWAL = [[("Jadwal saya", "/jadwal")], [("Menu utama", "menu")]]

# Tahap sesudah jadwal terbit. Dipakai di dua tempat yang harus sepakat: menu yang
# menampilkan jadwal alih-alih pertanyaan ketersediaan, dan tombol Menu utama yang
# harus tetap hidup di tahap itu.
SESUDAH_JADWAL = (StatusPeriode.dijadwalkan, StatusPeriode.disetujui,
                  StatusPeriode.final)
TOMBOL_BATAL = [[("Batal", "batal")]]


@dataclass
class Balasan:
    teks: str
    ditangani: bool = True      # False means hand the message to the model
    tombol: list[list[str]] | None = None   # reply keyboard, buttons send plain text

    def sebagai_dict(self) -> dict:
        d = {"teks": self.teks, "ditangani": self.ditangani}
        if self.tombol:
            d["tombol"] = self.tombol
        return d


def _sapaan(nama: str) -> str:
    """Bapak or Ibu is a guess we refuse to make, so we address by name only."""
    bersih = re.sub(r"^(Prof\.?|Dr\.?|Ir\.?|Eng\.?)\s+", "", (nama or "").strip(), flags=re.I)
    return bersih.split(",")[0].strip() or nama


def _pertanyaan(p: Periode, nama: str) -> str:
    return (f"Mohon bantuannya, {_sapaan(nama)}.\n\n"
            f"Untuk periode sidang {tgl_id(p.tanggal_mulai, False)} sampai "
            f"{tgl_id(p.tanggal_selesai, False)}, mohon disampaikan "
            "kapan Bapak/Ibu TIDAK dapat hadir.\n\n"
            "Silakan ditulis dengan kalimat biasa, contoh:\n"
            "\"Senin sampai Rabu saya tidak bisa\"\n"
            "\"3 sampai 5 Agustus ada rapat\"\n"
            "\"Jangan sesi 1, saya jauh dari kampus\"\n\n"
            "Bila tidak ada kendala sama sekali, cukup balas: bebas")


# Words that introduce the time a lecturer wants to move TO, as opposed to the time they
# cannot do. Parsing only what follows one of these is what separates the two, and both
# appear in the same sentence often enough to matter: "tidak bisa tanggal 27, usul pindah
# ke 28" holds both, and reading the first date pins the lecturer to the very day they
# just refused.
KE_WAKTU = re.compile(r"\b(?:pindah|dipindah|geser|digeser|tukar|ditukar|ganti|diganti|"
                      r"undur|diundur|majukan|dimajukan|usul)\w*\s+(?:ke|jadi|di)\b", re.I)
_ANGKA_AWAL = re.compile(r"^\s*(\d{1,2})(?!\d)")


def usul_waktu(pesan: str, p: Periode) -> tuple[date | None, int | None]:
    """The (date, session) a lecturer is asking to move TO. None when they named none.

    Reads `urai` rather than `permintaan._cari_tanggal`, because only `urai` resolves a
    day name: "ganti ke hari jumat sesi 2" is the exact sentence Iqbal typed, and
    `_cari_tanggal` returns nothing for it.

    And it reads only the text AFTER the move marker. Whole-sentence parsing fails twice
    over on real messages: it picks the refused date instead of the proposed one, and on
    a two-clause sentence it merged them into a period-wide availability reading that
    returned four unrelated dates.

    A bare number right after the marker is a day of month. The parser refuses bare
    numbers on their own, correctly, because they are ambiguous anywhere else; after
    "pindah ke" they are not.

    Returns None for a field when the answer is not exactly one value. Two dates means
    the lecturer offered a choice, and choosing for them would be stricter than what they
    said.
    """
    m = KE_WAKTU.search(pesan or "")
    # No move marker, no proposal. Without one a date means the opposite: "ada rapat
    # prodi, saya tidak bisa hari Senin" names the day the lecturer CANNOT do, and
    # reading it as a destination would move the sitting onto it. The marker is what
    # separates "move it to X" from "not X", and nothing else in the sentence does.
    if not m:
        return None, None
    bagian = pesan[m.end():]
    if _ANGKA_AWAL.match(bagian):
        bagian = " tanggal" + bagian
    h = urai(bagian, p.tanggal_mulai, p.tanggal_selesai, polaritas_bawaan=False)
    tgl = sorted({d for d, _, _ in h.entri})
    ses = sorted({x for _, x, _ in h.entri if x})
    return (tgl[0] if len(tgl) == 1 else None), (ses[0] if len(ses) == 1 else None)


def _nim_dari(s, j) -> str:
    """NIM mahasiswa sidang ini, untuk ditempelkan ke data tombol.

    Ada supaya tombol bisa diverifikasi setelah jadwal disusun ulang: id sidang dipakai
    ulang oleh SQLite, NIM tidak.
    """
    m = s.get(Mahasiswa, j.mahasiswa_id) if j else None
    return m.nim if m else ""


def _sidang_teks(s, j) -> str:
    """One sitting, written out. Used in both the accept reply and the dispute prompt."""
    m = s.get(Mahasiswa, j.mahasiswa_id)
    sesi = s.get(Sesi, j.sesi)
    jam = f" ({sesi.mulai:%H.%M}-{sesi.selesai:%H.%M})" if sesi else ""
    return (f"{m.nama} ({m.nim})\n"
            f"{tgl_id(j.tanggal)}\n"
            f"Sesi {j.sesi}{jam}, ruang {j.ruang}")


def _belum_dijawab(s, saya: Dosen) -> list:
    """Baris jawaban dosen ini yang masih menunggu, DI PERIODE BERJALAN.

    Saringan periodenya yang penting, dan ketiadaannya adalah bug sungguhan: cabang
    "terima semua" dulu memungut setiap baris menunggu milik dosen itu tanpa peduli
    periode, jadi satu tekan akan ikut menerima sidang semester lalu yang tertinggal
    belum dijawab. Selama periode cuma satu selamanya itu tidak kelihatan; B1 baru saja
    membuat periode baru jadi hal biasa.

    `_jadwal_saya` sudah menyaring dengan benar sejak dulu, jadi yang dosen LIHAT dan
    yang tombolnya KERJAKAN pernah berbeda isi.
    """
    p = s.scalar(select(Periode).order_by(Periode.id.desc()))
    return list(s.scalars(select(ResponsJadwal)
                          .join(Jadwal, Jadwal.id == ResponsJadwal.jadwal_id)
                          .where(ResponsJadwal.dosen_kode == saya.kode,
                                 ResponsJadwal.respons == Respons.menunggu,
                                 Jadwal.periode_id == (p.id if p else -1))))


def _jadwal_saya(s, saya: Dosen, halaman: int = 1) -> Balasan:
    """The most likely question a lecturer will ask. Answered from the database.

    It used to reply "not scheduled yet" unconditionally, which was honest while no
    schedule existed and becomes a lie the moment one does. Anything a lecturer can
    check for themselves must never be answered from a constant.
    """
    # Disaring ke periode berjalan. Tanpa itu, begitu ada periode kedua daftar ini
    # mencampur sidang semester lalu dengan yang sekarang, dan pengurutan di bawah
    # melempar KeyError bila ada baris jawaban yang sidangnya sudah terhapus.
    p_kini = s.scalar(select(Periode).order_by(Periode.id.desc()))
    rows = s.scalars(select(ResponsJadwal)
                     .join(Jadwal, Jadwal.id == ResponsJadwal.jadwal_id)
                     .where(ResponsJadwal.dosen_kode == saya.kode,
                            Jadwal.periode_id == (p_kini.id if p_kini else -1))).all()
    if not rows:
        return Balasan(
            "Jadwal sidang belum disusun.\n\n"
            "Setelah jadwal selesai dan disetujui admin, saya akan mengirimkannya "
            "ke Bapak/Ibu di sini beserta pilihan Terima atau Ada kendala.\n\n"
            "Bapak/Ibu tidak perlu menanyakannya, saya yang akan menghubungi.",
            tombol=TOMBOL_KEMBALI)

    from .blast_jadwal import PERAN_ID
    jad = {j.id: j for j in s.scalars(select(Jadwal).where(
        Jadwal.id.in_([r.jadwal_id for r in rows])))}
    rows.sort(key=lambda r: (jad[r.jadwal_id].tanggal, jad[r.jadwal_id].sesi))
    label = {Respons.menunggu: "belum dikonfirmasi",
             Respons.terima: "sudah diterima",
             Respons.dispute: "ada kendala, menunggu keputusan admin"}

    from .blast_jadwal import potong_halaman, tombol_halaman
    isi_hal, halaman, total_hal = potong_halaman(rows, halaman)
    kepala = f"Bapak/Ibu terjadwal pada {len(rows)} sidang"
    if total_hal > 1:
        kepala += f", halaman {halaman} dari {total_hal}"
    b = [kepala + ":", ""]
    tombol = []
    for i, r in enumerate(rows, start=1):
        # Nomor urutnya tetap nomor di daftar utuh, bukan nomor di halaman ini.
        if r not in isi_hal:
            continue
        j = jad[r.jadwal_id]
        rincian = _sidang_teks(s, j).split("\n")
        b += [f"{i}. {rincian[0]}"] + [f"   {x}" for x in rincian[1:]]
        b += [f"   Peran: {PERAN_ID.get(r.peran, r.peran.value)}",
              f"   Status: {label[r.respons]}", ""]
        if r.respons == Respons.menunggu:
            _n = _nim_dari(s, j)
            tombol.append([(f"{i}. Terima", f"terima:{j.id}:{_n}"),
                           (f"{i}. Ada kendala", f"kendala:{j.id}:{_n}")])
        elif r.respons == Respons.dispute and j.status == StatusJadwal.dispute:
            # A mis-pressed objection used to be a dead end. The Accept button is gone
            # once an answer exists, the admin has no tool to undo it, and the bot
            # correctly said so — after telling the lecturer to press a button that is
            # no longer there. Whoever pressed the wrong button is the right person to
            # take it back, and it costs one button rather than a nineteenth admin tool.
            #
            # Offered only while the sitting is still in dispute: once the admin has
            # re-solved, this response belongs to a schedule that no longer exists.
            tombol.append([(f"{i}. Batalkan kendala",
                            f"tarik:{j.id}:"
                            f"{(s.get(Mahasiswa, j.mahasiswa_id) or _Kosong).nim}")])
    # Sittings already answered carry no buttons, so the numbering skips: a list of four
    # can start at "2. Terima" and read like a missing button rather than a finished one.
    # Saying it costs one line and saves the lecturer wondering what broke.
    dijawab = [i for i, r in enumerate(rows, start=1) if r.respons != Respons.menunggu]
    if tombol and dijawab:
        b.append(f"Sidang nomor {', '.join(str(i) for i in dijawab)} sudah Bapak/Ibu "
                 "tanggapi. Yang sudah diterima tidak ada tombolnya lagi; yang ada "
                 "kendalanya masih bisa ditarik lewat tombol di bawah.")
    if not tombol:
        b.append("Semua sidang sudah Bapak/Ibu tanggapi. Terima kasih.")
    tombol += tombol_halaman(halaman, total_hal, "jadwal_hal")
    # Terima semua sudah ada sejak lama tapi hanya bisa lewat ketikan, dan tidak ada
    # dosen yang menebak kata itu. Di data asli satu orang punya 36 sidang, dan menekan
    # 36 tombol satu per satu adalah alasan orang berhenti di tengah.
    #
    # Muncul mulai dua, karena untuk satu sidang tombol Terima biasa sudah ada di
    # atasnya dan dua tombol yang mengerjakan hal sama hanya membingungkan.
    n_tunggu = sum(1 for r in rows if r.respons == Respons.menunggu)
    if n_tunggu > 1:
        tombol.append([(f"Terima semua ({n_tunggu})", "terima_semua")])
    tombol.append([("Menu utama", "menu")])
    return Balasan("\n".join(b), tombol=tombol)


def _respons_jadwal(s, saya: Dosen, pesan: str) -> Balasan | None:
    """Accept, object, and the conversation that follows (alur-jadwal.md sections 8, 9).

    Returns None when the message is not about a schedule, so the caller falls through
    to the availability flow untouched.

    The dispute conversation exists because the state machine in section 11 has three
    states between "Ada kendala" and re-scheduling: ask, wait, confirm the parse. Going
    straight from an objection to re-solving throws away the only information that gives
    the re-solve a chance of succeeding, which is when the lecturer actually can attend.
    """
    rendah = pesan.lower().strip()
    ss = s.get(SesiDosen, saya.kode)
    mode = ss.mode if ss else None

    def _urai(data: str) -> tuple[int, str | None]:
        """(jadwal_id, nim) dari data tombol "aksi:id:nim". nim None = tombol lama.

        NIM ikut karena id sidang DIPAKAI ULANG. Menyusun ulang jadwal menghapus
        seluruh baris periode itu lalu menyisipkan yang baru, dan SQLite memakai ulang
        rowid, jadi id 3 setelah susun ulang bisa milik mahasiswa yang sama sekali lain.
        Tombol di pesan yang terlanjur terkirim masih membawa id lama, dan pemeriksaan
        kepemilikan saja tidak menangkapnya: dosennya memang punya baris di id 3, cuma
        untuk mahasiswa yang berbeda dari yang dia lihat di layarnya.

        UID berkas .ics sudah dikeraskan untuk kasus yang persis sama; tombolnya belum.
        """
        bagian = data.split(":")[1:]
        jid = int(bagian[0]) if bagian and bagian[0].isdigit() else 0
        return jid, (bagian[1].strip() if len(bagian) > 1 and bagian[1].strip() else None)

    def _milik(jid: int, nim: str | None = None):
        """The lecturer's own response row for a sitting, or None if it is not theirs."""
        r = s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid, ResponsJadwal.dosen_kode == saya.kode))
        if r is None or nim is None:
            return r
        j = s.get(Jadwal, jid)
        m = s.get(Mahasiswa, j.mahasiswa_id) if j else None
        return r if (m and m.nim == nim) else None

    KEDALUWARSA = Balasan(
        "Tombol itu berasal dari pesan jadwal yang sudah tidak berlaku, jadi tidak saya "
        "pakai — daripada salah menanggapi sidang mahasiswa lain.\n\n"
        "Silakan buka Jadwal saya untuk melihat daftar terbaru beserta tombolnya.",
        tombol=TOMBOL_KEMBALI)

    # ---- accept one
    if rendah.startswith("terima:"):
        jid, nim_tombol = _urai(rendah)
        if nim_tombol is None:
            # Tombol tanpa NIM berasal dari pesan yang dikirim sebelum penanda
            # ini ada, dan justru pesan lama itu yang berisiko: id sidang dipakai
            # ulang sesudah susun ulang. Ditolak, bukan dipercaya.
            return KEDALUWARSA
        r = _milik(jid, nim_tombol)
        if not r:
            return Balasan("Sidang itu tidak ada dalam daftar Bapak/Ibu.",
                           tombol=TOMBOL_KEMBALI)
        if r.respons == Respons.terima:
            return Balasan("Sidang ini sudah Bapak/Ibu terima sebelumnya. "
                           "Terima kasih.",
                           tombol=TOMBOL_JADWAL)
        j = s.get(Jadwal, jid)
        r.respons, r.alasan, r.responded_at = Respons.terima, None, datetime.now()
        _selesaikan_jadwal(s, j)
        s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="jadwal_diterima",
                       entitas="jadwal", entitas_id=str(jid)))
        s.commit()

        # D5. Menekan tombol MENYUNTING pesan daftarnya, jadi konfirmasi ini menimpa
        # daftar yang tadi dosen baca, dan sesudah itu tidak ada jalan ke mana pun:
        # balasan ini dulu tidak membawa satu tombol pun. Dosen dengan 36 sidang harus
        # tahu sendiri untuk mengetik /jadwal, 35 kali.
        #
        # Keputusan Iqbal 12 Agustus: daftarnya dikirim ULANG di bawah, bukan sekadar
        # ditawarkan lewat tombol, supaya sisa yang belum ditanggapi langsung terlihat.
        sisa = _belum_dijawab(s, saya)
        if sisa and saya.telegram_id:
            from .blast import _kirim
            daftar = _jadwal_saya(s, saya)
            _kirim(saya.telegram_id, daftar.teks, daftar.tombol)
        return Balasan(
            "Terima kasih, konfirmasi Bapak/Ibu sudah saya catat:\n\n"
            + _sidang_teks(s, j)
            # BERKAS KALENDER TIDAK LAGI IKUT DI SINI. TANYA-12 dijawab Bu Lathifah
            # 19 Agustus: .ics keluar SESUDAH jadwal difinalkan, bukan saat Terima,
            # alasannya "kalau masih dalam rentang penjadwalan itu perubahannya cepet
            # banget" (26:11). Dosen yang memasukkan acara lalu jamnya berubah dua kali
            # akan berhenti percaya pada berkasnya.
            #
            # Yang berubah cuma DORONGANNYA. Tarikan tetap terbuka lewat tombol di
            # bawah, karena dosen yang sengaja meminta tahu apa yang dia minta, dan UID
            # yang tetap membuat perubahan jam menimpa acara lama alih-alih menggandakan.
            + ("\n\nBerkas kalendernya saya kirim nanti, sesudah seluruh jadwal "
               "difinalkan admin, supaya Bapak/Ibu tidak memasukkan jam yang masih "
               "bisa berubah. Kalau ingin sekarang juga, tombolnya ada di bawah.")
            + (f"\n\nMasih ada {len(sisa)} sidang yang menunggu konfirmasi Bapak/Ibu, "
               "daftarnya saya kirimkan lagi di bawah." if sisa else
               "\n\nSeluruh sidang Bapak/Ibu sudah dikonfirmasi. Terima kasih."),
            tombol=([[(f"Terima semua sisanya ({len(sisa)})", "terima_semua")]]
                    if len(sisa) > 1 else [])
            + [[("Kirim berkas kalender sekarang", "kirim_ics_semua")],
               [("Jadwal saya", "/jadwal")], [("Menu utama", "menu")]])

    # ---- accept all
    if rendah in ("terima_semua", "terima semua"):
        rows = _belum_dijawab(s, saya)
        if not rows:
            return Balasan("Tidak ada sidang yang masih menunggu konfirmasi "
                           "Bapak/Ibu.", tombol=TOMBOL_KEMBALI)
        for r in rows:
            r.respons, r.responded_at = Respons.terima, datetime.now()
            _selesaikan_jadwal(s, s.get(Jadwal, r.jadwal_id))
        s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="jadwal_diterima_semua",
                       entitas="dosen", entitas_id=saya.kode,
                       detail={"jumlah": len(rows)}))
        s.commit()
        # Berkasnya TIDAK ikut dikirim (keputusan Iqbal 12 Agustus). Dosen dengan 36
        # sidang akan menerima 36 lampiran beruntun, dan yang tidak memakai kalender
        # digital tidak menginginkan satu pun. Satu tombol, dan yang menekannya dapat
        # semuanya.
        return Balasan(
            f"Terima kasih. {len(rows)} sidang sudah Bapak/Ibu terima seluruhnya.\n\n"
            f"Berkas kalendernya belum saya kirim, karena jumlahnya {len(rows)} berkas. "
            "Bila Bapak/Ibu ingin memasukkannya ke kalender, silakan tekan tombol di "
            "bawah.",
            tombol=[[(f"Kirim berkas kalender ({len(rows)})", "kirim_ics_semua")],
                    [("Jadwal saya", "/jadwal")], [("Menu utama", "menu")]])

    # ---- the calendar files for everything already accepted
    if rendah == "kirim_ics_semua":
        p_kini = s.scalar(select(Periode).order_by(Periode.id.desc()))
        rows = list(s.scalars(select(ResponsJadwal)
                              .join(Jadwal, Jadwal.id == ResponsJadwal.jadwal_id)
                              .where(ResponsJadwal.dosen_kode == saya.kode,
                                     ResponsJadwal.respons == Respons.terima,
                                     Jadwal.periode_id == (p_kini.id if p_kini else -1))))
        if not rows:
            return Balasan("Belum ada sidang yang Bapak/Ibu terima, jadi belum ada "
                           "berkas kalender yang bisa saya kirim.",
                           tombol=TOMBOL_KEMBALI)
        jad = {j.id: j for j in s.scalars(select(Jadwal).where(
            Jadwal.id.in_([r.jadwal_id for r in rows])))}
        rows.sort(key=lambda r: (jad[r.jadwal_id].tanggal, jad[r.jadwal_id].sesi))
        # SATU berkas, bukan satu per sidang. Temuan demo 16 Agustus: dosen dengan lima
        # sidang menerima lima lampiran, dan tiap satunya harus diketuk sendiri.
        ok, gagal = _kirim_ics_banyak(s, saya, rows, jad)
        b = [f"{ok} sidang saya kirimkan dalam SATU berkas kalender di bawah."
             if ok else "Berkas kalendernya gagal saya kirim."]
        if gagal:
            # Disebutkan, bukan didiamkan. Dosen yang menghitung isinya dan menemukan
            # kurang akan menyangka sidangnya yang hilang, bukan berkasnya.
            b.append(f"{gagal} sidang tidak masuk ke berkas itu. Jadwalnya tetap "
                     "tercatat dan bisa dilihat kapan saja lewat Jadwal saya.")
        b.append("\nDi HP biasanya langsung menawarkan kalender. Di Outlook desktop, "
                 "bila diketuk dari tampilan email seolah tidak terjadi apa-apa, "
                 "silakan buka menu Calendar: berkasnya sudah menunggu di sana untuk "
                 "ditambahkan.")
        return Balasan("\n".join(b), tombol=[[("Jadwal saya", "/jadwal")],
                                             [("Menu utama", "menu")]])

    # ---- withdraw an objection that was pressed by mistake
    if rendah.startswith("tarik:"):
        jid, nim_tombol = _urai(rendah)
        if nim_tombol is None:
            # Tombol tanpa NIM berasal dari pesan yang dikirim sebelum penanda
            # ini ada, dan justru pesan lama itu yang berisiko: id sidang dipakai
            # ulang sesudah susun ulang. Ditolak, bukan dipercaya.
            return KEDALUWARSA
        r = _milik(jid, nim_tombol)
        j = s.get(Jadwal, jid)
        if not r or not j:
            return Balasan("Sidang itu tidak ada dalam daftar Bapak/Ibu.",
                           tombol=TOMBOL_KEMBALI)
        if j.status != StatusJadwal.dispute:
            return Balasan(
                "Kendala itu sudah ditindaklanjuti admin, jadi tidak bisa ditarik dari "
                "sini lagi. Silakan hubungi admin prodi bila ada yang keliru.",
                tombol=TOMBOL_KEMBALI)
        r.respons = Respons.menunggu
        r.alasan = None
        r.responded_at = None
        # Back to sent-and-waiting, not accepted: withdrawing an objection is not the
        # same as agreeing, and the lecturer still has to answer.
        j.status = StatusJadwal.diblast
        s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="kendala_ditarik",
                       entitas="jadwal", entitas_id=str(jid)))
        s.commit()
        return Balasan(
            "Kendala pada sidang ini sudah saya tarik, dan admin tidak akan "
            "menindaklanjutinya.\n\n"
            + _sidang_teks(s, j) + "\n\n"
            "Silakan pilih lagi.\n\n"
            "Catatan: bila tadi Bapak/Ibu sempat menyebutkan tanggal yang tidak bisa, "
            "catatan itu tetap tersimpan sebagai ketersediaan dan tidak ikut terhapus.",
            tombol=[[("Terima", f"terima:{jid}:{_nim_dari(s, j)}"),
                     ("Ada kendala", f"kendala:{jid}:{_nim_dari(s, j)}")],
                    [("Menu utama", "menu")]])

    # ---- object: ask, do not re-schedule yet
    if rendah.startswith("kendala:"):
        jid, nim_tombol = _urai(rendah)
        if nim_tombol is None:
            # Tombol tanpa NIM berasal dari pesan yang dikirim sebelum penanda
            # ini ada, dan justru pesan lama itu yang berisiko: id sidang dipakai
            # ulang sesudah susun ulang. Ditolak, bukan dipercaya.
            return KEDALUWARSA
        r = _milik(jid, nim_tombol)
        if not r:
            return Balasan("Sidang itu tidak ada dalam daftar Bapak/Ibu.",
                           tombol=TOMBOL_KEMBALI)
        j = s.get(Jadwal, jid)
        s.merge(SesiDosen(dosen_kode=saya.kode, mode=f"kendala:{jid}"))
        s.commit()
        return Balasan(
            "Baik, saya catat ada kendala pada sidang ini:\n\n"
            + _sidang_teks(s, j) + "\n\n"
            "Mohon disampaikan dua hal dalam satu pesan:\n"
            "1. Kendalanya apa\n"
            "2. Usulan waktu pengganti, atau kapan Bapak/Ibu tidak bisa\n\n"
            "Contoh:\n"
            "\"ada rapat prodi, usul dipindah ke 6 Agustus sesi 2\"\n"
            "\"saya tidak bisa hari Rabu sama sekali, ada kuliah\"\n\n"
            "Keputusan akhir tetap di admin prodi. Saya hanya meneruskan, dan saya "
            "tidak menjanjikan tanggal tertentu.",
            tombol=TOMBOL_BATAL)

    # ---- the answer to that question
    if mode and mode.startswith("kendala:") and rendah not in BATAL:
        jid = int(mode.split(":", 1)[1])
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))

        # Sidangnya masih ada dan masih milik dosen ini? Ketiga cabang di bawah dulu
        # menulis r.respons dan j.status tanpa memeriksanya, tidak seperti cabang
        # terima/kendala/tarik yang semuanya memeriksa. Bila admin menyusun ulang jadwal
        # selagi dosen mengetik alasannya, seluruh baris terhapus lalu jawabannya
        # menabrak AttributeError: kalimat dosen hilang dan bot terlihat rusak, tepat
        # pada orang yang sedang berusaha membantu.
        if _milik(jid) is None or s.get(Jadwal, jid) is None:
            ss.mode = None
            s.commit()
            return Balasan(
                "Mohon maaf, jadwal sidang itu baru saja diperbarui admin prodi, jadi "
                "kendala tadi tidak bisa saya tempelkan ke jadwal yang lama.\n\n"
                "Silakan buka Jadwal saya untuk melihat yang terbaru, lalu sampaikan "
                "kendalanya di sidang yang bersangkutan bila masih diperlukan.",
                tombol=TOMBOL_KEMBALI)

        # A dispute answer carries two polarities in one sentence: the reason is
        # negative ("ada rapat prodi") and the proposal is positive ("usul dipindah ke
        # 6 Agustus sesi 2"). Parsed as one, "rapat" wins and the system records the
        # lecturer as UNAVAILABLE in the very slot they asked to be moved to.
        #
        # So a proposal is not parsed into availability at all. It is a request about
        # one sitting, the admin decides it, and nothing about the lecturer's own
        # availability for the rest of the period may be inferred from it.
        # C17. "Pak Rifki tidak bisa, minta tolong ke Pak Gama" (meet 39:30). A named
        # replacement is neither a date nor a proposal to move, so it is read first and
        # answered on its own terms. Nothing is applied here: the sentence and the code
        # we resolved go to the admin, who decides and applies it.
        from .pengganti import cari_dosen, sebut_waktu
        kode_ganti, disebut = cari_dosen(s, pesan, kecuali={saya.kode})
        # A phrase that matched nothing AND reads as a time is not a nomination. Before
        # this test the condition was `if disebut:` alone, so any phrase the regex caught
        # stole the sentence from the move-proposal branch below, and the lecturer who
        # wrote "mohon diganti ke hari jumat 28 agustus" was asked who "hari jumat" is.
        #
        # Order matters: a resolved lecturer wins regardless of the words in their name.
        if disebut and not (not kode_ganti and sebut_waktu(disebut)):
            from .permintaan import catat
            r = _milik(jid)
            j = s.get(Jadwal, jid)
            r.respons, r.alasan = Respons.dispute, pesan[:500]
            r.responded_at = datetime.now()
            j.status = StatusJadwal.dispute
            catat(s, saya.kode, p, JenisPermintaan.plot_khusus,
                  f"[usulan pengganti, sidang {jid}] {pesan}")
            ss.mode = None
            s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="jadwal_dispute_pengganti",
                           entitas="jadwal", entitas_id=str(jid),
                           detail={"teks": pesan[:200], "disebut": disebut,
                                   "kode": kode_ganti}))
            s.commit()
            _lapor_kendala(s, j, saya, pesan, "Kendala dengan usulan pengganti")
            if len(kode_ganti) == 1:
                kenal = f"Saya membaca nama penggantinya sebagai {kode_ganti[0]}.\n\n"
            elif kode_ganti:
                kenal = (f"Nama \"{disebut}\" cocok dengan lebih dari satu dosen "
                         f"({', '.join(kode_ganti)}), jadi admin yang memastikan.\n\n")
            else:
                kenal = (f"Saya belum bisa memastikan siapa \"{disebut}\" di data kami, "
                         "jadi admin yang akan mencocokkannya.\n\n")
            return Balasan(
                "Kendala Bapak/Ibu beserta usulan penggantinya sudah saya catat dan "
                f"teruskan ke admin prodi apa adanya:\n\"{pesan[:250]}\"\n\n"
                + kenal +
                "Penggantinya belum saya terapkan. Admin yang memutuskan, karena "
                "penggantinya harus tidak berbenturan dengan sidang lain dan tidak "
                "boleh pembimbing mahasiswanya sendiri. Bila disetujui, beliau akan "
                "dihubungi terlebih dahulu.",
                tombol=TOMBOL_KEMBALI)

        # A dated sentence in dispute mode is a request to MOVE THIS SITTING, and that is
        # the default now rather than a special case. The lecturer pressed the button on
        # one defence; that context is stronger evidence than any verb in the sentence,
        # and reading it as availability produced the exact inversion Iqbal found in the
        # demo: "Ganti ke hari jumat sesi 2" came back as "TIDAK BISA ... sesi 2",
        # recording him as unavailable at the very time he was asking for.
        #
        # USUL still counts, but as a second way in rather than the gate, because
        # "tolong dipindah" with no date at all is still a move request.
        tgl_usul, sesi_usul = usul_waktu(pesan, p)
        if tgl_usul or sesi_usul or any(x in rendah for x in USUL):
            from .permintaan import catat
            r = _milik(jid)
            j = s.get(Jadwal, jid)
            r.respons, r.alasan = Respons.dispute, pesan[:500]
            r.responded_at = datetime.now()
            j.status = StatusJadwal.dispute
            # The NIM comes from the sitting, not the sentence. The lecturer pressed the
            # button on ONE defence, so we already know whose it is; asking them to type
            # it is asking for something we hold.
            m_usul = s.get(Mahasiswa, j.mahasiswa_id)
            catat(s, saya.kode, p, JenisPermintaan.plot_khusus,
                  f"[usulan pindah jadwal, sidang {jid}] {pesan}",
                  nim=m_usul.nim if m_usul else None, tanggal=tgl_usul)
            s.add(AuditLog(
                aktor=f"dosen:{saya.kode}", aksi="jadwal_dispute_usulan",
                entitas="jadwal", entitas_id=str(jid),
                detail={"teks": pesan[:200], "usul_sesi": sesi_usul,
                        "usul_tanggal": tgl_usul.isoformat() if tgl_usul else None}))
            s.commit()
            # Pak Rifki menyebut ini terpisah dari kendala biasa: usulan pemindahan
            # "pasti dimention ke admin prodi" untuk dikonfirmasi (19 Agustus, 9:13).
            # Bot TIDAK memindahkan apa pun sendiri; apakah pemindahan boleh auto-ACC
            # masih TANYA-53 dan belum dijawab.
            usul = []
            if tgl_usul:
                usul.append(f"tanggal {tgl_usul:%d %B %Y}")
            if sesi_usul:
                usul.append(f"sesi {sesi_usul}")
            _lapor_kendala(s, j, saya, pesan,
                           "Usulan pindah jadwal"
                           + (f", ke {' '.join(usul)}" if usul else ""))

            # The reply states WHAT WAS UNDERSTOOD, not merely that it was forwarded.
            # Two reasons, and the second is the one that catches bugs: a lecturer who
            # writes more has to see it used, and a misreading becomes visible to the
            # person who can correct it. When "diganti ke hari jumat" was read as a
            # person's name, nothing would have caught it except manual testing.
            b = ["Usulan Bapak/Ibu sudah saya catat dan teruskan ke admin prodi apa "
                 "adanya:", f'"{pesan[:250]}"', ""]
            if tgl_usul:
                b.append(f"Yang saya pahami: usul pindah ke {tgl_id(tgl_usul)}"
                         + (f", sesi {sesi_usul}." if sesi_usul else "."))
            elif sesi_usul:
                b.append(f"Yang saya pahami: usul pindah ke sesi {sesi_usul}, tanpa "
                         "menyebut tanggalnya.")
            else:
                # Nothing parsed. Said out loud rather than left implied: a lecturer who
                # believes a time was recorded will wait for something that never comes.
                b.append("Saya belum menangkap waktu penggantinya dari kalimat itu, jadi "
                         "yang diteruskan kalimatnya apa adanya dan admin yang membacanya.")

            # D2. Whether the whole day is closed cannot be read from the sentence, and
            # guessing is wrong in both directions: sweeping a day nobody closed, or
            # leaving a lecturer's other sittings standing on a day they just said they
            # cannot attend (TANYA-18). So it is asked once, after the reading is shown,
            # and the answer is what decides.
            ss.mode = f"lingkup:{jid}"
            s.commit()
            b += ["", "Satu lagi, supaya sidang Bapak/Ibu yang lain tidak salah "
                      "ditangani: apakah Bapak/Ibu tidak bisa di SELURUH hari itu, atau "
                      "hanya jam sidang ini saja?"]
            return Balasan("\n".join(b), tombol=[
                [("Hanya sidang ini", f"lingkup:sidang:{jid}"),
                 ("Seluruh hari itu", f"lingkup:hari:{jid}")]])
        h = urai(pesan, p.tanggal_mulai, p.tanggal_selesai)
        if not h.tertangani:
            from .nlu.model import tersedia, urai_model
            if tersedia():
                m = urai_model(pesan, p.tanggal_mulai, p.tanggal_selesai)
                if m.tertangani:
                    h = m
        h = lengkapi_komplemen(h, p.tanggal_mulai, p.tanggal_selesai)

        # The reason is stored whatever happens to the dates. A lecturer who explained
        # themselves must never have to explain twice because a parser missed a date.
        r = _milik(jid)
        j = s.get(Jadwal, jid)
        r.respons, r.alasan, r.responded_at = Respons.dispute, pesan[:500], datetime.now()
        j.status = StatusJadwal.dispute
        s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="jadwal_dispute",
                       entitas="jadwal", entitas_id=str(jid),
                       detail={"teks": pesan[:200], "tanggal_terurai": len(h.entri)}))
        s.commit()
        # Satu kaitan untuk kedua cabang di bawah, yang tanggalnya terurai maupun tidak.
        # Ditaruh SEBELUM percabangan supaya tidak ada jalan keluar yang melewatinya:
        # kalimat "sudah saya teruskan ke admin prodi" muncul di keduanya, dan yang
        # dilanggar diam-diam adalah yang kodenya lupa ditambahkan di salah satunya.
        _lapor_kendala(s, j, saya, pesan, "Kendala jadwal")

        if not h.entri:
            ss.mode = None
            s.commit()
            return Balasan(
                "Kendala Bapak/Ibu sudah saya catat dan teruskan ke admin prodi apa "
                f"adanya:\n\"{pesan[:250]}\"\n\n"
                "Saya belum menemukan tanggalnya di kalimat itu, jadi admin yang akan "
                "menindaklanjuti. Bila Bapak/Ibu ingin menambahkan tanggal yang tidak "
                "dapat dihadiri, silakan dikirimkan.",
                tombol=TOMBOL_KEMBALI)

        # Store as unconfirmed, then echo. Identical to the availability flow, because
        # the risk is identical: a misparsed date here moves a real sitting.
        s.execute(delete(Ketersediaan).where(
            Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == saya.kode,
            Ketersediaan.dikonfirmasi_at.is_(None)))
        for tgl, sesi, bisa in h.entri:
            s.add(Ketersediaan(periode_id=p.id, dosen_kode=saya.kode, tanggal=tgl,
                               sesi=sesi, bisa=bisa,
                               sumber=SumberKetersediaan.telegram, pesan_asli=pesan))
        ss.mode = f"kendala_konfirmasi:{jid}"
        s.commit()
        tutup = [e for e in h.entri if not e[2]]
        return Balasan(
            f"Dari kalimat: \"{pesan[:180]}\"\n\n"
            "Yang saya pahami, mohon dikoreksi bila keliru:\n\n"
            "Bapak/Ibu TIDAK BISA dijadwalkan pada:\n"
            + (_ringkas(tutup) if tutup else "- (tidak ada tanggal yang tertutup)")
            + "\n\nBila sudah benar, saya teruskan ke admin beserta permintaan "
              "penjadwalan ulang.",
            tombol=TOMBOL_KONFIRMASI)

    # ---- D2: does the objection cover the whole day, or only this sitting?
    #
    # Asked rather than guessed. TANYA-18 says a lecturer who cannot do Wednesday cannot
    # do any of their Wednesday sittings, and that rule is right; what the bot could not
    # do was tell that apart from "move this one to Friday session 2", where sweeping the
    # whole of Friday would close a day nobody closed. The sentence does not carry the
    # difference, so the lecturer supplies it in one tap.
    if rendah.startswith("lingkup:"):
        bagian = rendah.split(":")
        pilihan = bagian[1] if len(bagian) > 2 else ""
        jid = int(bagian[2]) if len(bagian) > 2 and bagian[2].isdigit() else 0
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        j = s.get(Jadwal, jid)
        r = _milik(jid)
        if not (p and j and r):
            ss.mode = None
            s.commit()
            return Balasan(
                "Sidang itu sudah tidak ada dalam daftar Bapak/Ibu, mungkin jadwalnya "
                "baru diperbarui admin. Silakan buka Jadwal saya untuk yang terbaru.",
                tombol=TOMBOL_KEMBALI)

        ss.mode = None
        if pilihan != "hari":
            s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="dispute_lingkup",
                           entitas="jadwal", entitas_id=str(jid),
                           detail={"lingkup": "sidang"}))
            s.commit()
            return Balasan(
                "Baik, saya catat hanya sidang ini yang perlu dipindah. Sidang "
                "Bapak/Ibu yang lain di hari itu tetap seperti semula.\n\n"
                "Admin prodi yang memutuskan waktu penggantinya, dan saya kabari "
                "begitu ada keputusan.",
                tombol=TOMBOL_KEMBALI)

        # The whole day is closed. Two things follow, and both matter: the lecturer's
        # availability for that day is recorded so the solver stops offering it, and
        # every other sitting they hold that day is flagged for the admin. Doing only
        # the first would leave those sittings standing on availability just withdrawn.
        sesi_semua = [n for (n,) in s.execute(select(Sesi.nomor).order_by(Sesi.nomor))]
        for se in sesi_semua:
            s.merge(Ketersediaan(periode_id=p.id, dosen_kode=saya.kode,
                                 tanggal=j.tanggal, sesi=se, bisa=False,
                                 sumber=SumberKetersediaan.telegram,
                                 pesan_asli=f"kendala sidang {jid}: seluruh hari",
                                 dikonfirmasi_at=datetime.now()))
        s.flush()
        ikut = _sidang_ikut_terdampak(s, p, saya.kode, kecuali=jid)
        for j2 in ikut:
            j2.status = StatusJadwal.dispute
            r2 = s.scalar(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id == j2.id,
                ResponsJadwal.dosen_kode == saya.kode))
            if r2 and r2.respons != Respons.dispute:
                r2.respons = Respons.dispute
                r2.responded_at = datetime.now()
                r2.alasan = f"ikut terdampak: seluruh {tgl_id(j.tanggal, False)} ditutup"
        s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="dispute_lingkup",
                       entitas="jadwal", entitas_id=str(jid),
                       detail={"lingkup": "hari", "tanggal": j.tanggal.isoformat(),
                               "ikut_terdampak": [x.id for x in ikut]}))
        s.commit()
        # Sidang yang ikut terdampak milik MAHASISWA LAIN, dan sangat mungkin prodi
        # lain. Tanpa baris ini admin prodi mereka melihat sidang mahasiswanya berubah
        # jadi kendala tanpa satu pun kabar tentang kenapa, padahal sebabnya ada di
        # percakapan dosen yang tidak pernah menyentuh prodinya.
        for j2 in ikut:
            _lapor_kendala(s, j2, saya, pesan, "Ikut terdampak kendala hari yang sama")
        s.commit()

        b = [f"Baik, saya catat Bapak/Ibu tidak bisa sepanjang "
             f"{tgl_id(j.tanggal, False)}, jadi hari itu tidak akan ditawarkan lagi."]
        if ikut:
            b += ["", f"Selain sidang tadi, {len(ikut)} sidang Bapak/Ibu yang lain jatuh "
                      "di hari itu, jadi ikut saya sampaikan untuk dijadwalkan ulang:"]
            b += [f"- {_sidang_teks(s, x).splitlines()[0]}, sesi {x.sesi}"
                  for x in ikut[:8]]
            if len(ikut) > 8:
                b.append(f"- dan {len(ikut) - 8} lagi")
        else:
            b += ["", "Tidak ada sidang Bapak/Ibu yang lain di hari itu."]
        b += ["", "Admin prodi yang memutuskan waktu penggantinya, dan saya kabari "
                  "begitu ada keputusan."]
        return Balasan("\n".join(b), tombol=TOMBOL_KEMBALI)

    # ---- confirm the parse
    if mode and mode.startswith("kendala_konfirmasi:"):
        jid = int(mode.split(":", 1)[1])
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if rendah in UBAH:
            s.execute(delete(Ketersediaan).where(
                Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == saya.kode,
                Ketersediaan.dikonfirmasi_at.is_(None)))
            ss.mode = f"kendala:{jid}"
            s.commit()
            return Balasan("Baik, mohon dituliskan ulang kapan Bapak/Ibu tidak dapat "
                           "hadir, dengan tanggal atau hari yang jelas.",
                           tombol=TOMBOL_BATAL)
        if rendah in YA:
            n = 0
            for k in s.scalars(select(Ketersediaan).where(
                    Ketersediaan.periode_id == p.id,
                    Ketersediaan.dosen_kode == saya.kode,
                    Ketersediaan.dikonfirmasi_at.is_(None))):
                k.dikonfirmasi_at = datetime.now()
                n += 1
            ss.mode = None
            # TANYA-18, answered by Bu Mita on 3 August: "kalau hari Rabu gabisa berarti
            # semua jadwal di hari itu direschedule". An objection is a statement about
            # the lecturer's week, not about one row. Marking only the sitting whose
            # button was pressed would leave their other sittings that day standing on
            # availability the lecturer has just withdrawn, and nobody would notice
            # until the day itself.
            ikut = _sidang_ikut_terdampak(s, p, saya.kode, kecuali=jid)
            for j2 in ikut:
                j2.status = StatusJadwal.dispute
                r2 = s.scalar(select(ResponsJadwal).where(
                    ResponsJadwal.jadwal_id == j2.id,
                    ResponsJadwal.dosen_kode == saya.kode))
                if r2 and r2.respons != Respons.dispute:
                    r2.respons = Respons.dispute
                    r2.responded_at = datetime.now()
                    r2.alasan = f"ikut terdampak kendala: {pesan[:180]}"
            s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="dispute_dikonfirmasi",
                           entitas="jadwal", entitas_id=str(jid),
                           detail={"baris": n, "ikut_terdampak": [x.id for x in ikut]}))
            s.commit()
            # Sama seperti cabang lingkup hari di atas: yang ikut terdampak milik
            # mahasiswa lain, dan admin prodi mereka tidak punya cara lain tahu sebabnya.
            for j2 in ikut:
                _lapor_kendala(s, j2, saya, pesan,
                               "Ikut terdampak kendala waktu yang sama")

            b = ["Terima kasih, sudah saya teruskan ke admin prodi beserta waktu yang "
                 "Bapak/Ibu sampaikan."]
            if ikut:
                b += ["", f"Selain sidang tadi, {len(ikut)} sidang Bapak/Ibu yang lain "
                          "jatuh pada waktu yang baru saja ditutup, jadi ikut saya "
                          "sampaikan untuk dijadwalkan ulang:"]
                b += [f"- {_sidang_teks(s, x).splitlines()[0]}, "
                      f"{tgl_id(x.tanggal, False)} sesi {x.sesi}" for x in ikut[:8]]
                if len(ikut) > 8:
                    b.append(f"- ...dan {len(ikut) - 8} lagi")
            b += ["", "Admin yang akan memutuskan jadwal penggantinya. Bila jadwal baru "
                      "sudah ada, saya kirimkan ke Bapak/Ibu di sini.",
                  "", "Saya tidak menjanjikan tanggal tertentu, karena penggantinya "
                      "harus cocok dengan pembimbing, penguji lain, dan ruang."]
            return Balasan("\n".join(b), tombol=TOMBOL_JADWAL)
        return Balasan("Mohon ditekan salah satu tombol di bawah: benar, atau ubah.",
                       tombol=TOMBOL_KONFIRMASI)

    return None


def _sidang_ikut_terdampak(s, p: Periode, kode: str, kecuali: int) -> list:
    """Other sittings of this lecturer that now fall on time they just closed.

    Rule from TANYA-18: an objection is about the lecturer's week, not one row. A
    lecturer who says Wednesday is impossible has said it about every sitting they hold
    that Wednesday, and the ones they were not looking at are exactly the ones that
    would otherwise survive on withdrawn availability.

    Only sittings already sent out are collected. A draft has not been promised to
    anyone yet and will be replaced wholesale by the next solve anyway.
    """
    # Flush first. The caller has just marked rows confirmed and the session is created
    # with autoflush=False, so without this the query below reads the state from before
    # the objection and finds nothing to sweep. The same trap already cost a bug in
    # _selesaikan_jadwal; it is quiet both times, because the query succeeds and simply
    # answers about a moment that has passed.
    s.flush()
    tutup: set[tuple] = set()
    for k in s.scalars(select(Ketersediaan).where(
            Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == kode,
            Ketersediaan.bisa.is_(False),
            Ketersediaan.dikonfirmasi_at.is_not(None))):
        tutup.add((k.tanggal, k.sesi))       # sesi None = the whole day

    keluar = []
    for r in s.scalars(select(ResponsJadwal).where(ResponsJadwal.dosen_kode == kode)):
        j = s.get(Jadwal, r.jadwal_id)
        if not j or j.id == kecuali or j.periode_id != p.id:
            continue
        # `final` ikut disapu, dan justru itu yang paling penting. Sidang final berkasnya
        # sudah masuk ekspor SIPETA, jadi kalau dosennya menutup harinya, itu sidang yang
        # perjalanannya paling jauh sekaligus paling mahal bila baru ketahuan di hari H.
        # Dulu ia dilewatkan, sehingga TANYA-18 gagal persis pada kasus yang paling
        # merugikan.
        if j.status not in (StatusJadwal.diblast, StatusJadwal.diterima,
                            StatusJadwal.final):
            continue
        m = s.get(Mahasiswa, j.mahasiswa_id)
        # C13: a Capstone sitting occupies two sessions, so closing either half hits it.
        sesi_dipakai = [j.sesi] + ([j.sesi + 1] if m and m.dua_sesi else [])
        if (j.tanggal, None) in tutup or any((j.tanggal, se) in tutup
                                             for se in sesi_dipakai):
            keluar.append(j)
    keluar.sort(key=lambda x: (x.tanggal, x.sesi))
    return keluar


def _lapor_kendala(s, j, saya: Dosen, pesan: str, jenis: str) -> int:
    """Teruskan kendala dosen ke admin prodi mahasiswanya. Kembalikan berapa yang masuk.

    Dipanggil SESUDAH commit di tiap cabang kendala, dan itu urutan yang disengaja:
    kendalanya harus sudah tersimpan sebelum ada yang diberi tahu, atau admin bisa
    menerima kabar tentang sesuatu yang gagal tercatat.

    Prodinya dari MAHASISWA yang disidangkan, bukan dari dosen yang mengeluh. Yang
    menentukan admin mana yang bertanggung jawab adalah mahasiswanya, dan seorang dosen
    IF sangat lazim menguji mahasiswa DS.

    Tidak pernah melempar pengecualian, karena pemanggilnya sedang menyusun balasan
    untuk dosen yang menunggu di depan layar.
    """
    try:
        from .lapor_admin import beritahu
        m = s.get(Mahasiswa, j.mahasiswa_id)
        sesi = s.get(Sesi, j.sesi)
        jam = f" sesi {j.sesi}" + (f" ({sesi.mulai:%H.%M})" if sesi else "")
        baris = [
            f"{jenis} dari {saya.nama} ({saya.kode}).",
            "",
            f"Sidang {m.nama if m else '?'} ({m.nim if m else '?'})"
            f", {j.tanggal:%d %B %Y}{jam}, ruang {j.ruang or '-'}.",
            # Prodinya disebut supaya admin yang menerima salah alamat tahu ia salah
            # alamat. Tanpa ini, kendala mahasiswa TI yang jatuh ke admin tak-terbatas
            # terlihat sama persis dengan kendala yang memang miliknya.
            f"Prodi: {(m.prodi if m else None) or 'tidak tercatat'}",
            "",
            "Kata dosennya, apa adanya:",
            f'"{pesan[:400]}"',
            "",
            "Sidang ini sekarang berstatus kendala dan menunggu keputusan Bapak/Ibu.",
        ]
        return beritahu(m.prodi if m else None, "\n".join(baris))
    except Exception:
        return 0


# `_kirim_ics`, pengirim berkas untuk SATU sidang, dihapus 23 Agustus 2026.
#
# Satu-satunya pemanggilnya jalur Terima, dan TANYA-12 melepasnya dari sana: berkas
# kalender sekarang menunggu jadwal difinalkan. Yang tersisa cuma jalur bundel, dan
# bundel berisi satu sidang bentuknya sama saja bagi dosen yang menerimanya.
#
# Dihapus, bukan disimpan untuk jaga-jaga. Fungsi yang tidak dipanggil siapa pun
# tetap harus ikut dibaca dan ikut diperbaiki tiap kali bentuk berkasnya berubah,
# dan `kalender.untuk_sidang` yang mengerjakan bagian sungguhannya tetap ada.


def _kirim_ics_banyak(s, saya: Dosen, rows, jad) -> tuple[int, int]:
    """Seluruh sidang dosen ini dalam SATU berkas. Returns (masuk, gagal). Never raises.

    Sama seperti `_kirim_ics`, kegagalan di sini tidak boleh membatalkan apa pun: dosen
    sudah menekan tombolnya dan jawabannya sudah tersimpan, jadi masalah unggah adalah
    lampiran yang hilang, bukan persetujuan yang hilang.

    Sidang yang datanya tidak lengkap dilewati dan DIHITUNG, bukan didiamkan, supaya
    pesannya bisa menyebut berapa yang tidak masuk.
    """
    if not saya.telegram_id:
        return 0, len(rows)
    try:
        from .blast import kirim_berkas
        from .blast_jadwal import PERAN_ID
        from .kalender import untuk_banyak
        bahan, gagal = [], 0
        for r in rows:
            j = jad[r.jadwal_id]
            sesi, m = s.get(Sesi, j.sesi), s.get(Mahasiswa, j.mahasiswa_id)
            if not sesi or not m:
                gagal += 1
                continue
            bahan.append((j, m, PERAN_ID.get(r.peran, str(r.peran)),
                          sesi.mulai, sesi.selesai))
        if not bahan:
            return 0, len(rows)
        nama, isi = untuk_banyak(bahan, saya.kode)
        ket = ("Seluruh sidang Bapak/Ibu ada di dalam satu berkas ini. Ketuk sekali "
               "untuk memasukkan semuanya ke kalender.")
        if not kirim_berkas(saya.telegram_id, nama, isi, keterangan=ket):
            return 0, len(rows)
        return len(bahan), gagal
    except Exception:
        return 0, len(rows)


def _selesaikan_jadwal(s, j) -> None:
    """Mark a sitting accepted once every role has accepted it (section 11: FINAL).

    Per role, not per lecturer: one examiner accepting says nothing about the other
    three, and a sitting is only settled when nobody is left to object.
    """
    if not j:
        return
    # The decision itself lives in status_jadwal, because this function used to make it
    # alone and made it wrong: it wrote the status without ever reading the current one,
    # so an accept from one examiner erased another examiner's standing objection and
    # trapped the sitting where no admin tool could reach it. Two other paths copied the
    # same mistake, which is why the rule now has one home.
    from .status_jadwal import perbarui
    perbarui(s, j)


def _menu(s, p: Periode, saya: Dosen) -> Balasan:
    """The home screen. Every path leaves from here and every path returns here.

    The three items mirror the three questions the paper form actually asks. Showing
    each one's status on the menu is what tells a lecturer they are finished, which a
    paper form could never do.

    """
    ada_kts = s.scalar(select(Ketersediaan).where(
        Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == saya.kode,
        Ketersediaan.dikonfirmasi_at.is_not(None)))
    # Disaring per periode, lewat satu fungsi bersama. Tanpa saringan itu "bebas" yang
    # diucapkan semester lalu membuat menu ini melapor sudah diisi untuk periode yang
    # dosennya belum pernah lihat, dan B1 baru saja membuat periode baru jadi hal biasa.
    from .jawaban import sudah_kosong
    bebas = sudah_kosong(s, p, saya.kode)
    n_loa = s.scalar(select(func.count()).select_from(Permintaan).where(
        Permintaan.periode_id == p.id, Permintaan.dosen_kode == saya.kode,
        Permintaan.jenis == JenisPermintaan.tunggu_loa)) or 0
    n_khusus = s.scalar(select(func.count()).select_from(Permintaan).where(
        Permintaan.periode_id == p.id, Permintaan.dosen_kode == saya.kode,
        Permintaan.jenis == JenisPermintaan.plot_khusus)) or 0

    st = ("sudah diisi" if ada_kts else
          "sudah diisi, bisa kapan saja" if bebas else "belum diisi")
    b = [f"Selamat datang, {_sapaan(saya.nama)}.",
         f"Kode dosen: {saya.kode}", "",
         f"Periode sidang {tgl_id(p.tanggal_mulai, False)} sampai "
         f"{tgl_id(p.tanggal_selesai, False)}", ""]

    # Menu mengikuti tahap periodenya (temuan demo butir 14). Sesudah jadwal terbit,
    # menu lama masih menawarkan pengisian ketersediaan, yaitu pekerjaan yang sudah
    # lewat, sementara satu-satunya hal yang dosen cari, jadwalnya, tidak ada di layar
    # sama sekali dan hanya bisa dicapai dengan mengetik /jadwal.
    sesudah_jadwal = p.status in SESUDAH_JADWAL
    if sesudah_jadwal:
        n_tunggu = len(_belum_dijawab(s, saya))
        b += ["Jadwalnya sudah disusun.", ""]
        b.append(f"Sidang yang menunggu konfirmasi Bapak/Ibu: {n_tunggu}"
                 if n_tunggu else "Semua sidang Bapak/Ibu sudah dikonfirmasi.")
        b += ["", "Pengisian ketersediaan untuk periode ini sudah ditutup, jadi "
                  "jawaban yang dulu diberikan tinggal dapat dilihat.", "",
              "Silakan pilih di bawah."]
        tombol = [[("Jadwal sidang saya", "/jadwal")]]
        if n_tunggu > 1:
            tombol.append([(f"Terima semua ({n_tunggu})", "terima_semua")])
        tombol += [[("Lihat semua jawaban saya", "lihat")],
                   [("Bantuan", "bantuan")]]
        return Balasan("\n".join(b), tombol=tombol)

    # Batas pengisian, temuan demo butir 5: dosen tidak pernah melihatnya, padahal
    # pesan blast menyebutkannya. Dipakai `blast._batas` yang sudah ada, bukan ditulis
    # ulang, karena fungsi itu menjaga aturan yang penting: batas yang admin tidak
    # pernah setel tidak boleh dikarang, dan tidak boleh diperhalus jadi "secepatnya".
    from .blast import _batas
    batas = _batas(p).strip()
    if batas:
        b += [batas, ""]

    b += ["Ada tiga hal yang kami tanyakan:", "",
          f"1. Waktu Bapak/Ibu tidak dapat hadir  [{st}]",
          f"2. Mahasiswa yang minta dijadwalkan di akhir  [{n_loa} tercatat]",
          f"3. Permintaan tanggal atau penguji tertentu  [{n_khusus} tercatat]", "",
          "Silakan pilih di bawah."]
    tombol = [[("1. Isi waktu tidak bisa", "isi")],
              [("2. Titip mahasiswa di akhir", "loa")],
              [("3. Permintaan khusus", "khusus")],
              [("Lihat semua jawaban saya", "lihat")],
              [("Bantuan", "bantuan")]]
    return Balasan("\n".join(b), tombol=tombol)


def _bantuan() -> Balasan:
    t = [
        "PANDUAN SINGKAT", "",
        "Apa yang diminta dari saya?",
        "Cukup sampaikan kapan Bapak/Ibu TIDAK dapat hadir selama periode sidang. "
        "Sisanya dianggap bisa.", "",
        "Bagaimana cara menulisnya?",
        "Dengan kalimat biasa. Contoh:",
        '"Senin sampai Rabu saya tidak bisa"',
        '"3 sampai 5 Agustus ada rapat"',
        '"Jangan sesi 1, rumah saya jauh"', "",
        "Kalau tidak ada kendala?",
        "Tekan Isi ketersediaan saya lalu balas: bebas", "",
        "Bisakah diubah setelah dikirim?",
        "Bisa, selama jadwal belum disusun. Tekan Ubah jawaban saya.", "",
        "Apa arti sesi?",
        "Sesi 1 pukul 08.00, sesi 2 pukul 10.00, sesi 3 pukul 13.00, sesi 4 pukul 15.00.", "",
        "Setelah jadwal keluar?",
        "Saya kirimkan seluruh sidang Bapak/Ibu dalam satu pesan, dengan tombol "
        "Terima dan Ada kendala untuk masing-masing. Bapak/Ibu tidak perlu menunggu "
        "atau menanyakannya.", "",
        "Kalau jadwalnya bentrok?",
        "Tekan Ada kendala pada sidang tersebut, lalu sampaikan kendalanya dan kapan "
        "Bapak/Ibu bisa. Yang memutuskan penggantinya tetap admin prodi.", "",
        "PERINTAH",
        "/jadwal - sidang Bapak/Ibu beserta statusnya",
        "/isi - isi waktu tidak dapat hadir",
        "/jawaban - lihat jawaban yang sudah tersimpan",
        "/periode - tanggal periode sidang",
        "/siapa - akun ini terhubung sebagai siapa",
        "/lepas - lepaskan tautan akun ini",
        "/admin - hubungi admin prodi", "",
        "Ada kendala lain?",
        f"Silakan hubungi admin prodi.\n{KONTAK_ADMIN}",
    ]
    return Balasan("\n".join(t), tombol=TOMBOL_KEMBALI)


def _ringkas(entri) -> str:
    """Group the parsed rows by date so a lecturer can actually check them."""
    per_tgl: dict = {}
    for tgl, sesi, _bisa in entri:
        per_tgl.setdefault(tgl, []).append(sesi)
    b = []
    for tgl in sorted(per_tgl):
        sesi = per_tgl[tgl]
        if None in sesi:
            b.append(f"- {tgl_id(tgl)}: sehari penuh")
        else:
            b.append(f"- {tgl_id(tgl)}: sesi {', '.join(str(x) for x in sorted(sesi))}")
    return "\n".join(b)


def _perintah_umum(s, saya: Dosen, p: Periode | None, pesan: str) -> Balasan | None:
    """Commands that must work in every phase, not only while collection is open.

    These used to live inside the availability flow, which runs only when collection is
    open. So the moment a schedule went out and collection closed, /jadwal, /bantuan,
    /periode and /admin all stopped answering, and a lecturer asking about the sitting
    they had just been sent got "I only handle availability". Which phase a lecturer
    happens to be in must never decide whether the bot will speak to them.
    """
    rendah = pesan.lower().strip(".!? ")

    # Cancel used to be handled inside the availability flow, so it stopped working the
    # moment collection closed — which is exactly when the objection prompt appears. The
    # lecturer was shown a Batal button that did nothing and had no way out of writing a
    # reason. Same wound as the commands above, one phase later.
    if rendah in BATAL:
        ss = s.get(SesiDosen, saya.kode)
        if ss and ss.mode:
            ss.mode = None
            s.commit()
        return _menu(s, p, saya) if p else Balasan("Dibatalkan.", tombol=TOMBOL_KEMBALI)

    if rendah in BANTUAN:
        return _bantuan()

    # Menu utama, dan sebelum ini ia HANYA hidup selama pengisian ketersediaan dibuka,
    # karena penanganannya duduk di dalam `_ketersediaan`. Begitu jadwal terbit, setiap
    # tombol "Menu utama" jatuh ke jalur "saya hanya menangani pengisian ketersediaan":
    # tombol yang ada di layar, ditekan, dan menjawab bahwa bot tidak melayani hal itu.
    #
    # Justru fase sesudah jadwal yang paling banyak tombolnya, jadi ini menyentuh
    # hampir setiap balasan di tahap dispute. Di dalam fase pengisian penanganannya
    # dibiarkan di tempat lama, karena di sana ada aturan tambahan: jawaban yang belum
    # dikonfirmasi harus diselesaikan lebih dulu.
    if rendah in MENU and p and p.status in SESUDAH_JADWAL:
        ss = s.get(SesiDosen, saya.kode)
        if ss and ss.mode:
            ss.mode = None
            s.commit()
        return _menu(s, p, saya)

    if rendah in JADWAL:
        return _jadwal_saya(s, saya)

    # Pindah halaman daftar jadwal. Pesannya disunting di tempat, bukan dikirim baru,
    # supaya menggulir halaman tidak meninggalkan tumpukan pesan di chat dosen.
    if rendah.startswith("jadwal_hal:"):
        try:
            n = int(rendah.split(":", 1)[1])
        except ValueError:
            n = 1
        return _jadwal_saya(s, saya, halaman=n)

    if rendah in PERIODE:
        if not p:
            return Balasan("Periode sidang belum ditentukan admin prodi.",
                           tombol=TOMBOL_KEMBALI)
        return Balasan(
            "Periode sidang tugas akhir:\n"
            f"{tgl_id(p.tanggal_mulai)}\n"
            f"sampai {tgl_id(p.tanggal_selesai)}\n\n"
            "Sesi 1 pukul 08.00, sesi 2 pukul 10.00, "
            "sesi 3 pukul 13.00, sesi 4 pukul 15.00.",
            tombol=TOMBOL_KEMBALI)

    if rendah in ADMIN:
        return Balasan(
            "Untuk hal di luar penjadwalan sidang, silakan menghubungi admin "
            f"prodi.\n\n{KONTAK_ADMIN}\n\n"
            "Saya hanya menangani ketersediaan dan konfirmasi jadwal sidang.",
            tombol=TOMBOL_KEMBALI)

    return None


def _ketersediaan(s, saya: Dosen, p: Periode, pesan: str) -> Balasan:
    """Collect, echo, and confirm. Nothing counts until the lecturer says it is right.

    Parsing free text is the one place a model touches this system, and a wrong parse
    silently corrupts the schedule. Echoing converts a probabilistic step into a
    human-checked one, which is why storage is split in two: rows land unconfirmed
    first, and only `dikonfirmasi_at` makes them real.

    """
    rendah = pesan.lower().strip(".!? ")

    # The one destructive confirmation in this flow, carried in the message itself
    # rather than in SesiDosen. Stored state would outlive an abandoned prompt and let
    # a later "bebas" delete without asking, which is exactly the bug being fixed.
    hapus_disetujui = rendah == "bebas_ya"
    if hapus_disetujui:
        pesan = rendah = "bebas"

    ss = s.get(SesiDosen, saya.kode)
    mode = ss.mode if ss else None

    # Batal is handled in _perintah_umum, which runs before this and in every phase.

    if rendah in LOA:
        s.merge(SesiDosen(dosen_kode=saya.kode, mode="loa"))
        s.commit()
        return Balasan(
            "Mahasiswa bimbingan yang minta dijadwalkan di AKHIR periode\n"
            "(misalnya masih menunggu LOA paper, jurnal, atau HKI).\n\n"
            "Mohon dituliskan NIM-nya. Boleh lebih dari satu, satu per baris.\n"
            "Nama boleh disertakan, boleh juga tidak: NIM sudah cukup bagi saya.\n\n"
            "Contoh:\n"
            "\"1301220001 Budi Santoso, menunggu LOA jurnal\"\n"
            "\"103012480042MUHAMMAD FATHAN AKBAR\"\n\n"
            "Tempelan langsung dari spreadsheet juga saya terima apa adanya.\n\n"
            "Bila tidak ada, balas: tidak ada", tombol=TOMBOL_BATAL)

    if rendah in KHUSUS:
        s.merge(SesiDosen(dosen_kode=saya.kode, mode="khusus"))
        s.commit()
        return Balasan(
            "Permintaan khusus untuk mahasiswa bimbingan Bapak/Ibu.\n\n"
            "Misalnya diplot pada tanggal tertentu, atau diuji oleh dosen tertentu.\n"
            "Mohon sertakan nama dan NIM mahasiswanya.\n\n"
            "Contoh:\n"
            "\"Budi 1301220001 mohon diplot 5 Agustus\"\n"
            "\"Ani 1301220002 mohon diuji oleh ABK\"\n\n"
            "Permintaan ini diteruskan ke admin, dan admin yang memutuskan.\n\n"
            "Bila tidak ada, balas: tidak ada", tombol=TOMBOL_BATAL)

    if mode in ("loa", "khusus") and rendah not in MENU and rendah not in ISI:
        from .permintaan import catat, kosong, ringkas_untuk_dosen
        jenis = (JenisPermintaan.tunggu_loa if mode == "loa"
                 else JenisPermintaan.plot_khusus)
        from .jawaban import catat_kosong, hapus_kosong
        ss.mode = None
        if kosong(pesan):
            # B3. "Tidak ada" ADALAH jawaban, dan sampai sekarang tidak tersimpan di
            # mana pun: tidak ada baris Permintaan, tidak ada jejak, jadi bot kemudian
            # bilang belum diisi dan sheet ditulis kosong. Bedanya dengan diam sangat
            # berarti bagi admin yang sedang mengejar orang.
            #
            # Permintaan yang lama ikut dihapus, karena "tidak ada" yang diucapkan
            # sesudahnya adalah ralat. Membiarkannya membuat dosen tercatat punya
            # permintaan DAN tidak punya permintaan sekaligus.
            s.execute(delete(Permintaan).where(
                Permintaan.periode_id == p.id, Permintaan.dosen_kode == saya.kode,
                Permintaan.jenis == jenis))
            catat_kosong(s, p, saya.kode, jenis, pesan)
            s.commit()
            return Balasan("Baik, saya catat tidak ada.\n\nTerima kasih.",
                           tombol=[[("Menu utama", "menu")]])
        # Dan sebaliknya: menyebutkan sesuatu membatalkan "tidak ada" yang pernah
        # diucapkan, sama seperti tanggal membatalkan "bebas".
        hapus_kosong(s, p, saya.kode, jenis)
        prs = catat(s, saya.kode, p, jenis, pesan)
        s.flush()
        rk = ringkas_untuk_dosen(s, prs)
        s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi=f"permintaan_{mode}",
                       entitas="periode", entitas_id=str(p.id),
                       detail={"teks": pesan[:200]}))
        s.commit()
        return Balasan(
            "Sudah saya catat dan akan diteruskan ke admin.\n\n"
            f"Catatan Bapak/Ibu:\n\"{pesan[:300]}\"\n\n"
            f"Yang dapat saya kenali:\n{rk}\n\n"
            "Keputusan akhir tetap di admin prodi.",
            tombol=[[("Menu utama", "menu")]])

    belum = s.scalars(select(Ketersediaan).where(
        Ketersediaan.periode_id == p.id,
        Ketersediaan.dosen_kode == saya.kode,
        Ketersediaan.dikonfirmasi_at.is_(None))).all()

    if rendah in MENU and not belum:
        ada = s.scalar(select(Ketersediaan).where(
            Ketersediaan.periode_id == p.id,
            Ketersediaan.dosen_kode == saya.kode,
            Ketersediaan.dikonfirmasi_at.is_not(None)))
        return _menu(s, p, saya)

    # ---------------- waiting for a yes or a correction
    if belum:
        if rendah in YA:
            for k in belum:
                k.dikonfirmasi_at = datetime.now()
            # Menjawab dengan tanggal membatalkan "bebas" yang pernah diucapkan, dan
            # kebalikannya sudah dijaga sejak dulu. Tanpa ini seorang dosen bisa
            # tercatat DUA duanya sekaligus: jejak "bisa kapan saja" tertinggal di log
            # sementara tanggal yang baru tersimpan di tabel. Ditemukan Iqbal 6 Agustus
            # dari keadaan sungguhan: bebas jam 01:08, lalu tanggal jam 01:12, dan
            # keduanya hidup berdampingan.
            s.execute(delete(AuditLog).where(
                AuditLog.aksi == "ketersediaan_bebas",
                AuditLog.aktor == f"dosen:{saya.kode}",
                AuditLog.entitas_id == str(p.id)))
            s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="ketersediaan_dikonfirmasi",
                           entitas="periode", entitas_id=str(p.id),
                           detail={"baris": len(belum)}))
            s.commit()
            return Balasan(
                "Terima kasih, sudah saya catat.\n\n"
                "Bila nanti ada perubahan, Bapak/Ibu dapat mengirim pesan lagi "
                "sebelum jadwal disusun.", tombol=TOMBOL_SUDAH)
        if rendah in UBAH:
            s.execute(delete(Ketersediaan).where(
                Ketersediaan.periode_id == p.id,
                Ketersediaan.dosen_kode == saya.kode,
                Ketersediaan.dikonfirmasi_at.is_(None)))
            s.commit()
            return Balasan(
                "Baik, mohon dituliskan ulang kapan Bapak/Ibu tidak dapat hadir.",
                tombol=TOMBOL_ISI)
        return Balasan(
            "Mohon maaf, saya belum menerima konfirmasinya.\n\n"
            "Silakan tekan salah satu tombol di bawah.", tombol=TOMBOL_KONFIRMASI)


    # ---------------- already answered: show it, or start over
    sudah = s.scalars(select(Ketersediaan).where(
        Ketersediaan.periode_id == p.id,
        Ketersediaan.dosen_kode == saya.kode,
        Ketersediaan.dikonfirmasi_at.is_not(None))).all()

    if rendah in LIHAT:
        # One screen with all three answers. A lecturer should be able to check
        # everything they submitted without remembering which question was which.
        # "Belum ada" dipakai untuk dua keadaan yang berlawanan, dan itu keluhan Iqbal
        # butir 7 apa adanya: dosen yang menjawab "bebas" membaca "Belum ada" lalu tidak
        # tahu apakah jawabannya masuk. Sekarang sudah menjawab dan belum menjawab
        # berbunyi berbeda, di ketiga pertanyaannya.
        from .jawaban import sudah_kosong
        b = ["RINGKASAN JAWABAN BAPAK/IBU", "", "1. WAKTU TIDAK DAPAT HADIR"]
        if sudah:
            b.append(_ringkas([(k.tanggal, k.sesi, k.bisa) for k in sudah]))
            b.append("Di luar tanggal itu, Bapak/Ibu saya anggap bisa dijadwalkan.")
        elif sudah_kosong(s, p, saya.kode):
            b.append("SUDAH DIJAWAB: bisa dijadwalkan kapan saja selama periode ini.")
        else:
            b.append("BELUM DIJAWAB. Selama belum diisi, Bapak/Ibu saya anggap bisa "
                     "dijadwalkan kapan saja.")

        for judul, jenis in (("2. DIJADWALKAN DI AKHIR PERIODE", JenisPermintaan.tunggu_loa),
                             ("3. PERMINTAAN KHUSUS", JenisPermintaan.plot_khusus)):
            b += ["", judul]
            baris = s.scalars(select(Permintaan).where(
                Permintaan.periode_id == p.id, Permintaan.dosen_kode == saya.kode,
                Permintaan.jenis == jenis).order_by(Permintaan.id)).all()
            if not baris:
                b.append("SUDAH DIJAWAB: tidak ada." if sudah_kosong(s, p, saya.kode, jenis)
                         else "BELUM DIJAWAB.")
            for pr in baris:
                b.append(f'- "{pr.teks_asli[:160]}"')
        b += ["", "Semua ini masih dapat diubah selama jadwal belum disusun."]
        return Balasan("\n".join(b),
                       tombol=[[("Ubah waktu tidak bisa", "ubah")],
                               [("Tambah titipan akhir", "loa")],
                               [("Tambah permintaan khusus", "khusus")],
                               [("Menu utama", "menu")]])

    if rendah in UBAH:
        # Nothing was reachable after confirming, which left lecturers stuck: the bot
        # told them to rewrite while refusing to accept a rewrite. Now the old answer
        # is cleared and we ask again.
        s.execute(delete(Ketersediaan).where(
            Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == saya.kode))
        s.commit()
        return Balasan(
            "Baik, jawaban sebelumnya saya hapus.\n\n" + _pertanyaan(p, saya.nama),
            tombol=TOMBOL_ISI)

    # ---------------- a fresh answer
    if rendah in ISI:
        return Balasan(_pertanyaan(p, saya.nama),
                       tombol=TOMBOL_SUDAH if sudah else TOMBOL_ISI)

    # polaritas_bawaan=False because of the question that was just asked. The bot said
    # "sebutkan kapan Bapak/Ibu TIDAK dapat hadir", so a reply of bare dates is answering
    # that question, not offering them. Refusing to read it was costing a whole round
    # trip on 87 of the 951 real answers, and giving the lecturer nothing to correct.
    #
    # Guessing is safe HERE and only here, because every parse still goes through
    # echo-and-confirm: the bot repeats what it understood and the lecturer presses Ubah
    # if it is wrong. A wrong guess costs one message; a refusal costs one message too,
    # but leaves the lecturer to compose the whole sentence again from nothing.
    #
    # NOT applied in the objection flow, where a lecturer proposing a replacement slot is
    # genuinely offering time and the same default would invert their meaning.
    h = urai(pesan, p.tanggal_mulai, p.tanggal_selesai, polaritas_bawaan=False)

    # A constraint with no date in it is not a failed availability answer, it is a request
    # about the shape of the schedule: "please group my students on one day", "only
    # online". Checked before the model, both because no model can turn it into blocked
    # slots and because these sentences are the most personal ones in the corpus and there
    # is no reason to send them anywhere.
    if not h.tertangani and not h.bebas:
        from .permintaan import catat, sepertinya_permintaan
        if sepertinya_permintaan(pesan):
            catat(s, saya.kode, p, JenisPermintaan.plot_khusus, pesan)
            s.add(AuditLog(aktor=f"dosen:{saya.kode}", aksi="permintaan_dari_ketersediaan",
                           entitas="periode", entitas_id=str(p.id),
                           detail={"teks": pesan[:200]}))
            s.commit()
            return Balasan(
                "Catatan Bapak/Ibu saya simpan apa adanya dan teruskan ke admin:\n"
                f"\"{pesan[:300]}\"\n\n"
                "Hal seperti ini diputuskan admin, bukan saya, jadi saya tidak "
                "menjanjikan apa pun.\n\n"
                "Untuk penyusunan jadwal, saya masih perlu satu hal: tanggal atau hari "
                "yang Bapak/Ibu TIDAK dapat hadiri. Bila memang tidak ada, balas: bebas.",
                tombol=TOMBOL_ISI)

    # Rules first, model only on a miss. 72 percent of the real corpus never reaches
    # this line, which is both an accuracy figure and a privacy one: those messages
    # never leave the machine. Only the sentence is sent, never the lecturer's identity.
    if not h.tertangani and not h.bebas:
        from .nlu.model import tersedia, urai_model
        if tersedia():
            m = urai_model(pesan, p.tanggal_mulai, p.tanggal_selesai)
            if m.tertangani:
                h = m

    # "I can only attend on X" carries its meaning in what it leaves out, and the solver
    # reads only the blocked rows. Applied to both parsers at one point so neither can
    # forget it.
    h = lengkapi_komplemen(h, p.tanggal_mulai, p.tanggal_selesai)

    if h.bebas:
        # This is the only write in the whole flow that destroys instead of adding, so
        # it is the only one that must ask when there is something to lose. It erased a
        # confirmed answer once, on a message that never said "bebas" at all.
        lama = s.scalars(select(Ketersediaan).where(
            Ketersediaan.periode_id == p.id,
            Ketersediaan.dosen_kode == saya.kode)).all()
        if lama and not hapus_disetujui:
            return Balasan(
                "Bapak/Ibu sudah pernah mengisi waktu yang tidak dapat dihadiri:\n\n"
                + _ringkas([(k.tanggal, k.sesi, k.bisa) for k in lama]) + "\n\n"
                "Bila sekarang Bapak/Ibu dapat dijadwalkan kapan saja, catatan di atas "
                "akan saya hapus seluruhnya.\n\n"
                "Hapus dan ganti menjadi bisa kapan saja?",
                tombol=[[("Ya, hapus dan ganti", "bebas_ya")],
                        [("Tidak, biarkan seperti itu", "lihat")]])
        # Saying "bebas" after an earlier answer must erase it. Otherwise the bot says
        # "available any time" while the solver still reads the old blocked dates, and
        # the contradiction only surfaces on the day itself.
        s.execute(delete(Ketersediaan).where(
            Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == saya.kode))
        from .jawaban import catat_kosong
        catat_kosong(s, p, saya.kode, pesan=pesan)
        s.commit()
        return Balasan(
            "Baik, saya catat Bapak/Ibu dapat dijadwalkan kapan saja selama periode ini.\n\n"
            "Terima kasih.", tombol=TOMBOL_SUDAH)

    if not h.tertangani or not h.entri:
        # Name what is missing rather than blaming the format. "saya ada acara keluarga"
        # is not badly written, it simply has no date in it, and telling the lecturer to
        # simplify sends them off to fix the wrong thing.
        return Balasan(
            "Mohon maaf, saya belum menemukan tanggalnya.\n\n"
            "Mohon disebutkan tanggal atau hari yang dimaksud, contoh:\n"
            "\"4 Agustus tidak bisa\"\n"
            "\"Senin dan Selasa tidak bisa\"\n"
            "\"5 Agustus sesi 1 dan 2 tidak bisa\"\n\n"
            f"Periode sidang: {tgl_id(p.tanggal_mulai, False)} sampai "
            f"{tgl_id(p.tanggal_selesai, False)}.", tombol=TOMBOL_ISI)

    for tgl, sesi, bisa in h.entri:
        s.add(Ketersediaan(periode_id=p.id, dosen_kode=saya.kode, tanggal=tgl,
                           sesi=sesi, bisa=bisa, sumber=SumberKetersediaan.telegram,
                           pesan_asli=pesan))
    s.commit()

    tidak_bisa = [e for e in h.entri if not e[2]]
    bisa_saja = [e for e in h.entri if e[2]]
    # A bare list of dates reads as "here is your schedule" even under a heading that
    # says the opposite. Iqbal, who wrote the spec, misread it once. Stating the
    # complement out loud is what removes the second reading.
    b = [f"Dari kalimat: \"{pesan[:180]}\"", "",
         "Yang saya pahami, mohon dikoreksi bila keliru:", ""]
    if tidak_bisa:
        b.append("Bapak/Ibu TIDAK BISA dijadwalkan pada:")
        b.append(_ringkas(tidak_bisa))
        b.append("")
        b.append("Di luar tanggal itu, Bapak/Ibu saya anggap bisa dijadwalkan.")
    if bisa_saja:
        if tidak_bisa:
            b.append("")
        b.append("Bapak/Ibu HANYA BISA dijadwalkan pada:")
        b.append(_ringkas(bisa_saja))
        b.append("")
        b.append("Di luar itu saya anggap tidak bisa.")
    b += ["", "Silakan tekan salah satu tombol di bawah."]
    return Balasan("\n".join(b), tombol=TOMBOL_KONFIRMASI)


def tangani(telegram_id: int, teks: str) -> Balasan:
    """Decide the reply for one lecturer message. Pure apart from the database."""
    init_db()
    pesan = " ".join((teks or "").split())

    with SessionLocal() as s:
        saya = s.scalar(select(Dosen).where(Dosen.telegram_id == telegram_id))

        # Deep link. Telegram menaruh muatan tautan t.me/<bot>?start=<token> sebagai
        # argumen /start, jadi inilah satu-satunya tempat token itu muncul.
        #
        # Diperiksa paling atas, sebelum cabang sudah-tertaut maupun belum. Dosen yang
        # mengetuk tautan lamanya dua minggu kemudian SUDAH tertaut, dan kalau blok ini
        # duduk di cabang belum-tertaut, ketukan itu jatuh ke jalur ketersediaan dan
        # dijawab seolah "/start k7f3a9" sebuah kalimat tentang jadwal.
        if pesan.lower().startswith(("/start ", "/mulai ")):
            muatan = pesan.split(maxsplit=1)[1]

            # Dua jenis tautan masuk lewat pintu yang sama, dan artinya berlawanan.
            # Tautan email MENAUTKAN akun yang belum dikenal; tautan web MEMAKAI akun
            # yang sudah dikenal untuk masuk ke website rapat. Dibedakan dari awalan
            # "web_", yang tidak mungkin muncul di token tautan email karena token itu
            # dibuat `secrets.token_urlsafe` dan dicocokkan persis di basis data.
            from .login_web import AWALAN as _AWALAN_WEB
            if muatan.startswith(_AWALAN_WEB):
                from .login_web import masuk as _masuk_web
                ok, kabar = _masuk_web(telegram_id, muatan)
                # Tombol menu cuma ditawarkan kalau dia memang sudah tertaut. Yang
                # belum tertaut tidak punya satu pun tombol yang berguna, dan
                # pesannya sendiri sudah menyebut jalan berikutnya.
                return Balasan(kabar, tombol=TOMBOL_KEMBALI if saya else None)

            from .tautan import pakai as _pakai
            ok, kabar = _pakai(telegram_id, muatan)
            if not ok:
                # Tanpa tombol dengan sengaja: kalau ia belum tertaut, tidak ada satu
                # pun tombol yang bisa dia tekan, dan pesannya sendiri sudah menyebut
                # jalan lainnya, yaitu mengirim kode 3 huruf.
                if saya:
                    return Balasan(kabar, tombol=TOMBOL_KEMBALI)
                return Balasan(kabar, tombol=None)
            # Berhasil: langsung ke menu, tanpa satu ketukan tambahan. Itu seluruh
            # gunanya tautan ini ada.
            saya = s.scalar(select(Dosen).where(Dosen.telegram_id == telegram_id))
            p = s.scalar(select(Periode).order_by(Periode.id.desc()))
            if saya and p:
                m = _menu(s, p, saya)
                return Balasan(kabar + "\n\n" + m.teks, tombol=m.tombol)
            return Balasan(kabar, tombol=TOMBOL_KEMBALI)


        # ---------------- already linked
        if saya:
            p = s.scalar(select(Periode).order_by(Periode.id.desc()))
            buka = bool(p and p.status == StatusPeriode.kumpul_ketersediaan)

            if pesan.lower() in ("/siapa", "/saya", "/status", "siapa"):
                return Balasan(
                    f"Akun ini terhubung sebagai:\n"
                    f"Kode: {saya.kode}\n"
                    f"Nama: {saya.nama}\n"
                    f"KK: {saya.kk or 'belum tercatat'}\n\n"
                    "Bila ini bukan Bapak/Ibu, kirim /lepas untuk melepaskan "
                    "tautannya.", tombol=TOMBOL_KEMBALI)

            # Releasing your own link is safe: it only clears the row that already
            # points at this account. Claiming someone else's is what needs guarding,
            # and that is refused further down. Without this a lecturer who mistyped a
            # colleague's code was stuck with it forever, and the admin had no tool to
            # undo it either.
            if pesan.lower() in LEPAS:
                return Balasan(
                    f"Akun Telegram ini terhubung sebagai {saya.kode}, "
                    f"{saya.nama}.\n\n"
                    "Bila dilepaskan, saya tidak lagi dapat mengirimi Bapak/Ibu "
                    "jadwal sidang sampai tautannya dibuat kembali.\n\n"
                    "Lepaskan tautan ini?",
                    tombol=[[("Ya, lepaskan", "lepas_ya")], [("Batal", "siapa")]])

            if pesan.lower() == "lepas_ya":
                kode = saya.kode
                saya.telegram_id = None
                s.add(AuditLog(aktor=f"telegram:{telegram_id}", aksi="lepas_dosen",
                               entitas="dosen", entitas_id=kode,
                               detail={"nama": saya.nama}))
                s.commit()
                return Balasan(
                    f"Tautan ke kode {kode} sudah dilepaskan.\n\n"
                    "Jawaban yang sudah diberikan tetap tersimpan atas kode "
                    f"{kode}. Bila kode itu memang keliru, mohon beri tahu admin "
                    "prodi agar jawabannya dibetulkan, karena saya tidak dapat "
                    "menghapus data atas nama orang lain.\n\n"
                    "Untuk menghubungkan lagi, kirimkan kode dosen 3 huruf.",
                    # Satu-satunya balasan bertombol-nol yang disengaja: akun ini baru
                    # saja dilepas, jadi tidak ada dosen yang dikenali lagi dan setiap
                    # tombol yang ada akan menjawab "saya belum mengenali akun ini".
                    tombol=None)

            # Checked here, above every other route, because everything below this
            # line either writes to the database or calls the model.
            if pesan.startswith("/") and \
                    pesan.split("@")[0].split()[0].lower() not in SEMUA_PERINTAH:
                return Balasan(
                    f"Perintah {pesan.split()[0]} tidak saya kenali.\n\n"
                    "Silakan gunakan tombol Menu di sebelah kotak pesan, atau "
                    "tekan Menu utama di bawah.",
                    tombol=[[("Menu utama", "menu")], [("Bantuan", "bantuan")]])

            # A slash command always escapes whatever the lecturer was in the middle of.
            #
            # Typing /jadwal while the bot was waiting for the reason behind an objection
            # stored the literal text "/jadwal" as the reason and forwarded it to the
            # admin. The command is a known one, so the guard above let it through, and
            # the free-text mode below caught it first.
            #
            # Cleared in one place rather than inside each waiting mode, because there
            # are four of them (objection, availability, special request, LoA) and the
            # next one added would arrive with the same hole. Abandoning a half-finished
            # answer is the right reading anyway: someone who types /jadwal wants the
            # schedule, not to name it as their reason.
            ss = s.get(SesiDosen, saya.kode)
            if ss and ss.mode and pesan.startswith("/"):
                ss.mode = None
                s.commit()

            # Schedule confirmation lives outside the availability window: by the time a
            # schedule exists, collection is closed. Routed before the `buka` guard for
            # exactly that reason, or every Accept button would fall through unanswered.
            jawaban = _respons_jadwal(s, saya, pesan)
            if jawaban:
                return jawaban

            umum = _perintah_umum(s, saya, p, pesan)
            if umum:
                return umum

            if not buka:
                if pesan.lower() in ("/start", "/mulai"):
                    return Balasan(
                        f"Selamat datang kembali, {_sapaan(saya.nama)}.\n\n"
                        f"Akun Bapak/Ibu sudah terhubung dengan kode {saya.kode}.\n\n"
                        "Saat ini pengisian ketersediaan belum dibuka. Saya akan "
                        "menghubungi Bapak/Ibu lebih dulu ketika sudah waktunya.",
                        tombol=TOMBOL_JADWAL)
                return Balasan("", ditangani=False)

            return _ketersediaan(s, saya, p, pesan)

        # ---------------- not linked yet: code, then a code emailed to that lecturer
        # A three-letter code alone was never proof. Codes sit in a spreadsheet many
        # people can open and are printed on schedules, so anyone who knew a colleague's
        # code could answer on their behalf and the real lecturer would only find out by
        # being scheduled on a day they had blocked.
        menunggu_otp = s.get(Verifikasi, telegram_id) is not None

        if pesan.lower() in ("/start", "/mulai", ""):
            if menunggu_otp:
                return Balasan(
                    "Verifikasi Bapak/Ibu masih berjalan.\n\n"
                    "Mohon kirimkan 6 angka kode verifikasi yang sudah dikirim.\n\n"
                    "Bila kodenya belum diterima atau sudah kedaluwarsa, kirimkan "
                    "ulang kode dosen 3 huruf untuk meminta yang baru.")
            return Balasan(
                "Selamat datang di layanan penjadwalan sidang Fakultas Informatika.\n\n"
                "Agar saya dapat mengenali Bapak/Ibu, mohon kirimkan kode dosen "
                "Bapak/Ibu, yaitu 3 huruf, contoh: ABK\n\n"
                "Setelah itu saya kirimkan kode verifikasi ke email Bapak/Ibu, untuk "
                "memastikan akun Telegram ini memang milik Bapak/Ibu dan bukan orang "
                "lain yang mengetahui kode tersebut.")

        # A six-digit reply is an answer to a pending verification, never a code.
        if menunggu_otp and OTP_RE.match(pesan.replace(" ", "")):
            berhasil, teks = verif_periksa(telegram_id, pesan)
            if not berhasil:
                return Balasan(teks)
            p_kini = s.scalar(select(Periode).order_by(Periode.id.desc()))
            if p_kini and p_kini.status == StatusPeriode.kumpul_ketersediaan:
                return Balasan(teks + "\nSilakan tekan Mulai di bawah.",
                               tombol=[[("Mulai", "menu")]])
            return Balasan(teks + "\nPengisian ketersediaan belum dibuka. Saya akan "
                                  "menghubungi Bapak/Ibu lebih dulu ketika sudah "
                                  "waktunya.")

        if not KODE_RE.match(pesan):
            return Balasan(
                ("Yang saya tunggu sekarang adalah 6 angka kode verifikasi.\n\n"
                 "Bila kodenya belum diterima, kirimkan ulang kode dosen 3 huruf "
                 "untuk meminta yang baru."
                 if menunggu_otp else
                 "Mohon maaf, saya belum mengenali akun ini.\n\n"
                 "Mohon kirimkan kode dosen Bapak/Ibu terlebih dahulu, "
                 "yaitu 3 huruf, contoh: ABK\n\n"
                 "Bila Bapak/Ibu tidak mengetahui kodenya, silakan menghubungi "
                 f"admin prodi.\n{KONTAK_ADMIN}"))

        _diterima, teks = verif_mulai(telegram_id, pesan)
        return Balasan(teks)


if __name__ == "__main__":
    # Self-check against a throwaway database: no Telegram, no network, and above all
    # not the file the admin bot reads. Two fixture lecturers once stayed behind here
    # and made the admin bot report 15 lecturers where the import reported 13.
    from .db import pakai_db_uji
    # A self-test must not reach a paid API: it would be slow, non-deterministic,
    # fail offline, and quietly spend money every time anyone runs the suite.
    os.environ["NLU_OFFLINE"] = "1"
    print(f"basis data uji: {pakai_db_uji('dosen_bot')}")
    init_db()
    with SessionLocal() as s:
        for kode, nama in (("ZZA", "Dr. Uji Coba, S.T., M.T."), ("ZZB", "Uji Dua")):
            if not s.get(Dosen, kode):
                s.add(Dosen(kode=kode, nama=nama, aktif=True,
                            email=f"{kode.lower()}@example.ac.id"))
        s.commit()
        for kode in ("ZZA", "ZZB"):
            d = s.get(Dosen, kode)
            d.telegram_id = None
            d.aktif = True          # re-import deactivates codes absent from the sheet
        s.commit()

    # The period is created here rather than borrowed from an earlier import, so the
    # test depends on nothing outside this file.
    from datetime import date
    from .models import Periode, StatusPeriode
    with SessionLocal() as s:
        p0 = Periode(nama="uji dosen_bot", tanggal_mulai=date(2026, 8, 3),
                     tanggal_selesai=date(2026, 8, 7), status=StatusPeriode.impor)
        s.add(p0)
        s.commit()
        STATUS_ASLI = StatusPeriode.impor

    UID, LAIN = 999000001, 999000002

    r = tangani(UID, "/start")
    assert "kode dosen" in r.teks.lower() and r.ditangani, r.teks
    r = tangani(UID, "halo pak")
    assert "belum mengenali" in r.teks, r.teks
    r = tangani(UID, "QQQ")
    assert "tidak ditemukan" in r.teks, r.teks
    # The code alone no longer links anything: it only asks for a verification code.
    # Sending a colleague's code must not be enough, because codes are not secrets.
    r = tangani(UID, "zza")                      # lowercase must work
    assert "ZZA" in r.teks and "Uji Coba" in r.teks, r.teks
    assert "verifikasi" in r.teks.lower(), r.teks
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id is None, "kode saja belum boleh menaut"
        otp = s.get(Verifikasi, UID).otp

    r = tangani(UID, "000000" if otp != "000000" else "111111")
    assert "belum cocok" in r.teks, r.teks
    r = tangani(UID, "halo pak")                 # not six digits, not a code
    assert "6 angka" in r.teks, r.teks
    r = tangani(UID, otp)
    assert "terverifikasi" in r.teks and "ZZA" in r.teks, r.teks

    r = tangani(UID, "/start")
    assert "sudah terhubung" in r.teks, r.teks
    r = tangani(UID, "/siapa")
    assert "ZZA" in r.teks, r.teks
    r = tangani(LAIN, "ZZA")
    assert "sudah terhubung dengan akun Telegram lain" in r.teks, r.teks
    # "kapan sidang saya" is answered from the database now, not forwarded: it is a
    # question the lecturer could check themselves, so a constant reply would be a lie.
    r = tangani(UID, "kapan sidang saya?")
    assert "belum disusun" in r.teks, r.teks
    r = tangani(UID, "pak, nilai mahasiswa saya bagaimana?")
    assert not r.ditangani, "pertanyaan di luar topik harus diteruskan, bukan dijawab"

    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id == UID

    # Unlink asks before it acts, then actually releases the row. The second half
    # matters most: a bot that says "dilepaskan" while the row still points here
    # would leave the lecturer certain they had switched when they had not.
    r = tangani(UID, "/lepas")
    assert "Lepaskan tautan" in r.teks and r.tombol, r.teks
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id == UID, "bertanya saja, belum melepas"
    r = tangani(UID, "lepas_ya")
    assert "sudah dilepaskan" in r.teks, r.teks
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id is None, r.teks
    r = tangani(LAIN, "ZZA")                     # now claimable, but still needs the OTP
    assert "verifikasi" in r.teks.lower(), r.teks
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZA").telegram_id is None, "masih belum tertaut"
        s.delete(s.get(Verifikasi, LAIN))        # abandon it, as a lecturer would
        s.commit()
    with SessionLocal() as s:                    # hand it back for the rest of the run
        s.get(Dosen, "ZZA").telegram_id = UID
        s.commit()

    # ---- availability, with the period opened for collection
    from .models import Ketersediaan
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        assert p, "butuh satu periode hasil impor untuk menguji bagian ini"
        pid = p.id
        p.status = StatusPeriode.kumpul_ketersediaan
        s.execute(delete(Ketersediaan).where(Ketersediaan.dosen_kode == "ZZA"))
        s.commit()

    r = tangani(UID, "/start")
    assert "Selamat datang" in r.teks and r.tombol, r.teks     # home menu
    r = tangani(UID, "bantuan")
    assert "PANDUAN" in r.teks, r.teks
    r = tangani(UID, "isi")
    assert "TIDAK dapat hadir" in r.teks, r.teks   # the question itself
    r = tangani(UID, "kalimat yang tidak jelas sama sekali")
    assert "belum menemukan tanggalnya" in r.teks, r.teks

    tgl = None
    with SessionLocal() as s:
        tgl = s.get(Periode, pid).tanggal_mulai
    r = tangani(UID, f"tanggal {tgl.day} tidak bisa, ada rapat")
    assert "Yang saya pahami" in r.teks and "TIDAK BISA dijadwalkan" in r.teks, r.teks

    with SessionLocal() as s:                      # stored but not yet counted
        blm = s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_(None))).all()
        assert blm, "uraian harus tersimpan sebagai belum dikonfirmasi"

    r = tangani(UID, "ubah")
    assert "dituliskan ulang" in r.teks, r.teks
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), "koreksi harus menghapus uraian lama"

    tangani(UID, f"tanggal {tgl.day} tidak bisa")
    r = tangani(UID, "ya")
    assert "sudah saya catat" in r.teks, r.teks
    with SessionLocal() as s:
        ok = s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_not(None))).all()
        assert ok, "setelah dikonfirmasi harus punya dikonfirmasi_at"

    # "bebas" over an existing answer asks first, because it deletes rather than adds.
    r = tangani(UID, "bebas")
    assert "Hapus dan ganti" in r.teks and r.tombol, r.teks
    with SessionLocal() as s:
        assert s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), "bertanya saja, belum menghapus"
    r = tangani(UID, "bebas_ya")                   # what the confirm button sends
    assert "kapan saja" in r.teks, r.teks
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), "bebas harus menghapus jawaban lama"

    # An unknown slash command must be refused, never interpreted. This one reached the
    # model, which answered it with "bebas" and wiped a confirmed answer to match.
    tangani(UID, f"tanggal {tgl.day} tidak bisa")
    tangani(UID, "ya")
    for perintah in ("/lepasx", "/hapus", "/bebas", "/jadwalkan saya besok"):
        r = tangani(UID, perintah)
        assert "tidak saya kenali" in r.teks, (perintah, r.teks)
    with SessionLocal() as s:
        assert s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), \
            "perintah tak dikenal tidak boleh menyentuh data"
    r = tangani(UID, "Ubah jawaban saya")          # clear it again for what follows
    assert "saya hapus" in r.teks, r.teks

    # changing an already confirmed answer must work, not dead-end
    tangani(UID, f"tanggal {tgl.day} tidak bisa")
    tangani(UID, "ya")
    r = tangani(UID, "Ubah jawaban saya")
    assert "saya hapus" in r.teks, r.teks
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), "ubah harus menghapus jawaban lama"
    r = tangani(UID, "Lihat jawaban saya")
    assert "RINGKASAN" in r.teks and "BELUM DIJAWAB" in r.teks, r.teks
    assert r.tombol, "balasan harus membawa tombol"

    # B2 dan B3. Tiga jawaban yang isinya nol dan artinya jauh dari nol. Yang diuji di
    # sini justru bunyinya, karena bug yang Iqbal temukan bukan data yang hilang
    # melainkan dua keadaan berlawanan yang berbunyi sama persis ("Belum ada"), sehingga
    # dosen tidak tahu jawabannya masuk atau tidak.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode="isi"))
        s.commit()
    tangani(UID, "bebas")
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode="khusus"))
        s.commit()
    tangani(UID, "tidak ada")
    r = tangani(UID, "Lihat jawaban saya")
    assert "SUDAH DIJAWAB: bisa dijadwalkan kapan saja" in r.teks, r.teks
    assert "SUDAH DIJAWAB: tidak ada." in r.teks, r.teks
    assert "2. DIJADWALKAN DI AKHIR PERIODE\nBELUM DIJAWAB" in r.teks, \
        "pertanyaan yang memang belum dijawab harus tetap berbunyi belum"
    with SessionLocal() as s:
        pp = s.get(Periode, pid)
        from .jawaban import sudah_kosong as _sk
        assert _sk(s, pp, "ZZA", JenisPermintaan.plot_khusus), \
            "'tidak ada' harus tersimpan, bukan dibuang"
        assert not _sk(s, pp, "ZZA", JenisPermintaan.tunggu_loa)

    # Dan menyebutkan sesuatu sesudahnya membatalkan "tidak ada" itu, sama seperti
    # tanggal membatalkan "bebas". Tercatat keduanya sekaligus adalah keadaan yang
    # pernah benar-benar terjadi.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode="khusus"))
        s.commit()
    tangani(UID, "tolong 1301229001 disidangkan pagi")
    with SessionLocal() as s:
        pp = s.get(Periode, pid)
        from .jawaban import sudah_kosong as _sk
        assert not _sk(s, pp, "ZZA", JenisPermintaan.plot_khusus), \
            "jejak 'tidak ada' harus hilang begitu dosen menyebutkan permintaan"
    print("OK, jawaban 'bebas' dan 'tidak ada' tercatat dan berbunyi sudah dijawab")

    # ---- an answer with a constraint but no date is a request, not a parse failure
    r = tangani(UID, "mohon jadwalnya disatukan di satu hari saja")
    assert "teruskan ke admin" in r.teks and "TIDAK dapat hadiri" in r.teks, r.teks
    with SessionLocal() as s:
        assert s.scalars(select(Permintaan).where(
            Permintaan.dosen_kode == "ZZA")).all(), "permintaan harus tersimpan verbatim"

    # ---- the shape a lecturer really pastes: NIM glued to the name, 10 and 12 digits
    tangani(UID, "menu")
    tangani(UID, "loa")
    r = tangani(UID, "diplot akhir -> menunggu LoA\n"
                     "103012480042MUHAMMAD FATHAN AKBAR\n"
                     "1301223368MUHAMAD AKMAL INSAN")
    assert "103012480042" in r.teks and "1301223368" in r.teks, r.teks
    with SessionLocal() as s:
        loa = s.scalars(select(Permintaan).where(
            Permintaan.dosen_kode == "ZZA",
            Permintaan.jenis == JenisPermintaan.tunggu_loa)).all()
        assert len(loa) == 2, f"dua NIM harus jadi dua baris, dapat {len(loa)}"

    # ---- "I can only attend on X" must leave blocked rows, or the solver sees nothing
    tangani(UID, "menu")
    with SessionLocal() as s:
        p = s.get(Periode, pid)
        hari1, hari2 = p.tanggal_mulai.day, p.tanggal_selesai.day
    tangani(UID, f"saya hanya bisa tanggal {hari1}")
    with SessionLocal() as s:
        tutup = s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA", Ketersediaan.bisa.is_(False))).all()
        assert any(k.tanggal.day == hari2 for k in tutup), \
            "jawaban positif harus melahirkan komplemen, kalau tidak solver membacanya kosong"

    # No cleanup: the database file itself is discarded, which is the point of
    # pakai_db_uji. Hand-written teardown is what let ZZA and ZZB survive before.
    # ---- stage 5 and 6: accept, object, and the conversation between them
    from .models import Jadwal, Peran, Respons, ResponsJadwal, StatusJadwal
    # "bebas" lalu menjawab dengan tanggal: yang kedua harus MEMBATALKAN yang pertama.
    # Ditemukan dari keadaan sungguhan, dosen tercatat bisa kapan saja DAN tidak bisa
    # 26-27 pada saat yang sama, karena jejak bebas tidak pernah dibersihkan.
    with SessionLocal() as s:
        s.execute(delete(Ketersediaan).where(Ketersediaan.dosen_kode == "ZZA"))
        s.execute(delete(AuditLog).where(AuditLog.aktor == "dosen:ZZA",
                                         AuditLog.aksi == "ketersediaan_bebas"))
        s.merge(SesiDosen(dosen_kode="ZZA", mode="isi"))
        s.commit()
    tangani(UID, "bebas")
    with SessionLocal() as s:
        assert s.scalar(select(AuditLog).where(
            AuditLog.aksi == "ketersediaan_bebas",
            AuditLog.aktor == "dosen:ZZA")), "bebas harus tercatat"
        s.merge(SesiDosen(dosen_kode="ZZA", mode="isi"))
        s.commit()
    tangani(UID, "tidak bisa 5 agustus")
    tangani(UID, "ya")
    with SessionLocal() as s:
        assert not s.scalar(select(AuditLog).where(
            AuditLog.aksi == "ketersediaan_bebas",
            AuditLog.aktor == "dosen:ZZA")), \
            "jejak bebas harus hilang begitu dosen menjawab dengan tanggal"
        assert s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_not(None))).all(), "tanggalnya harus tersimpan"
    print("OK, menjawab dengan tanggal membatalkan 'bebas' yang pernah diucapkan")

    with SessionLocal() as s:
        p = s.get(Periode, pid)
        p.status = StatusPeriode.disetujui        # collection closed, schedule sent
        from .models import Ruang
        if not s.get(Ruang, "R-UJI"):
            s.add(Ruang(nama="R-UJI", aktif=True))
        m = Mahasiswa(periode_id=pid, nim="9990001", nama="Mahasiswa Uji",
                      pemb1="ZZA", layak_dijadwalkan=True)
        s.add(m)
        s.commit()
        j = Jadwal(periode_id=pid, mahasiswa_id=m.id, tanggal=p.tanggal_mulai, sesi=1,
                   ruang="R-UJI", penguji1="ZZB", penguji2="ZZB",
                   status=StatusJadwal.diblast, versi=1)
        s.add(j)
        s.commit()
        s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode="ZZA", peran=Peran.pemb1))
        s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode="ZZB", peran=Peran.penguji1))
        s.commit()
        jid = j.id

    r = tangani(UID, f"terima:{jid + 9999}:9990001")     # not this lecturer's sitting
    assert "tidak ada dalam daftar" in r.teks, r.teks
    r = tangani(UID, f"terima:{jid}:9990001")
    assert "sudah saya catat" in r.teks and "Mahasiswa Uji" in r.teks, r.teks
    with SessionLocal() as s:
        rr = s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid, ResponsJadwal.dosen_kode == "ZZA"))
        assert rr.respons == Respons.terima and rr.responded_at, rr
        # One role accepting must not settle the sitting: ZZB has not answered.
        assert s.get(Jadwal, jid).status == StatusJadwal.diblast, \
            "satu peran menerima belum berarti sidangnya selesai"
    r = tangani(UID, f"terima:{jid}:9990001")
    assert "sudah Bapak/Ibu terima sebelumnya" in r.teks, r.teks

    # Object, answer, correct the parse, then confirm.
    r = tangani(UID, f"kendala:{jid}:9990001")
    assert "kendalanya apa" in r.teks.lower(), r.teks
    r = tangani(UID, "ada rapat prodi, saya tidak bisa hari Senin")
    assert "mohon dikoreksi" in r.teks.lower() and r.tombol, r.teks
    with SessionLocal() as s:
        rr = s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid, ResponsJadwal.dosen_kode == "ZZA"))
        assert rr.respons == Respons.dispute and "rapat prodi" in rr.alasan, rr
        assert s.get(Jadwal, jid).status == StatusJadwal.dispute
        # Not yet confirmed, so the solver must not see it.
        assert s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_(None))).all(), "harus tersimpan tanpa konfirmasi"

    r = tangani(UID, "ubah")
    assert "dituliskan ulang" in r.teks, r.teks
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_(None))).all(), "ubah harus membuang uraian"

    # A proposed replacement slot must never become availability. Parsed as one
    # sentence, "ada rapat, usul dipindah ke 4 Agustus sesi 2" records the lecturer as
    # UNAVAILABLE on 4 August session 2, which is the slot they asked to be moved to.
    with SessionLocal() as s:
        s.execute(delete(Ketersediaan).where(Ketersediaan.dosen_kode == "ZZA"))
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid}"))
        s.commit()
        hari_usul = s.get(Periode, pid).tanggal_mulai.day + 1
    r = tangani(UID, f"ada rapat prodi, usul dipindah ke {hari_usul} agustus sesi 2")
    # Balasannya harus MEMANTULKAN waktu yang dipahami, bukan sekadar menyatakan
    # kalimatnya diteruskan, lalu menanyakan lingkupnya dengan tombol (D2).
    assert "Yang saya pahami" in r.teks and "sesi 2" in r.teks, r.teks
    assert "SELURUH hari itu" in r.teks, r.teks
    assert r.tombol and any("lingkup:" in d for brs in r.tombol for _, d in brs), r.tombol
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), \
            "usulan pindah tidak boleh jadi ketersediaan"
        usul = s.scalars(select(Permintaan).where(
            Permintaan.dosen_kode == "ZZA",
            Permintaan.jenis == JenisPermintaan.plot_khusus)).all()
        assert any("usulan pindah" in x.teks_asli for x in usul), usul
        # NIM diambil dari sidangnya, bukan dari kalimat: dosen tidak menyebutnya.
        assert all(x.nim for x in usul if "usulan pindah" in x.teks_asli), usul
        # Bot sedang menunggu jawaban lingkup, jadi modenya BELUM boleh kosong.
        assert (s.get(SesiDosen, "ZZA").mode or "").startswith("lingkup:")

    # D2. "Hanya sidang ini" tidak boleh menyentuh ketersediaan maupun sidang lain.
    r = tangani(UID, f"lingkup:sidang:{jid}")
    assert "hanya sidang ini" in r.teks.lower() and r.tombol, r.teks
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), \
            "menjawab 'hanya sidang ini' tidak boleh menutup harinya"
        assert (s.get(SesiDosen, "ZZA").mode or None) is None

    # D2, cabang sebaliknya. "Seluruh hari itu" menutup harinya DAN menyeret sidang lain
    # dosen itu di hari yang sama (TANYA-18). Sapuan itu dulu jalan berdasarkan tebakan
    # dari kalimatnya; sekarang jalan karena dosennya sendiri yang menjawab.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"lingkup:{jid}"))
        s.commit()
    r = tangani(UID, f"lingkup:hari:{jid}")
    assert "tidak bisa sepanjang" in r.teks.lower() and r.tombol, r.teks
    with SessionLocal() as s:
        tutup = s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_not(None))).all()
        assert tutup, "menjawab 'seluruh hari' harus menutup hari itu"
        assert {k.tanggal for k in tutup} == {s.get(Jadwal, jid).tanggal}, \
            "yang ditutup harus HARI SIDANG ITU, bukan hari lain"
        assert (s.get(SesiDosen, "ZZA").mode or None) is None
        # Dibersihkan supaya uji berikutnya berangkat dari keadaan yang sama. Uji yang
        # meninggalkan jejak membuat uji sesudahnya gagal karena sebab yang bukan miliknya.
        s.execute(delete(Ketersediaan).where(Ketersediaan.dosen_kode == "ZZA"))
        s.commit()

    # C17. Kalimat Bu Lathifah sendiri (meet 39:30). Yang diuji: penggantinya TIDAK
    # diterapkan bot, dan namanya tetap sampai ke admin.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid}"))
        s.commit()
        j = s.get(Jadwal, jid)
        penguji_sebelum = (j.penguji1, j.penguji2)
    r = tangani(UID, "saya tidak bisa, minta tolong ke ZZC saja")
    assert "belum saya terapkan" in r.teks, r.teks
    assert "ZZC" in r.teks, "kode pengganti yang terbaca harus disebutkan"
    with SessionLocal() as s:
        assert not s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA")).all(), \
            "usulan pengganti tidak boleh jadi ketersediaan"
        usul = s.scalars(select(Permintaan).where(
            Permintaan.dosen_kode == "ZZA",
            Permintaan.jenis == JenisPermintaan.plot_khusus)).all()
        assert any("usulan pengganti" in x.teks_asli for x in usul), usul
        j = s.get(Jadwal, jid)
        assert (j.penguji1, j.penguji2) == penguji_sebelum, \
            "bot tidak boleh mengganti penguji sendiri, itu keputusan admin"

    # The plain form still does become availability.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid}"))
        s.commit()

    r = tangani(UID, "tidak bisa hari Selasa, ada sidang lain")
    assert "mohon dikoreksi" in r.teks.lower(), r.teks
    r = tangani(UID, "ya")
    assert "teruskan ke admin" in r.teks and "tidak menjanjikan" in r.teks, r.teks

    # A slash command must escape a half-finished answer, not become its content.
    # Reported from a real chat: /jadwal typed while the bot waited for the reason
    # behind an objection was stored as the reason and forwarded to the admin.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid}"))
        s.commit()
    r = tangani(UID, "/jadwal")
    assert "terjadwal pada" in r.teks, r.teks
    assert "/jadwal" not in r.teks, "perintah tertelan jadi isi jawaban"

    # Batal must work after collection closes, which is the only time the objection
    # prompt appears at all. It used to live inside the availability flow, so the button
    # was shown and did nothing, and the lecturer had no way out of writing a reason.
    with SessionLocal() as s:
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid}"))
        s.commit()
    tangani(UID, "batal")
    with SessionLocal() as s:
        assert not (s.get(SesiDosen, "ZZA") or SesiDosen()).mode, "Batal tidak membatalkan"

    # A mis-pressed objection must be reversible by the person who pressed it. It used
    # to be a dead end: the Accept button disappears once an answer exists, and the
    # admin has no tool to undo it, so the bot told the lecturer to press a button that
    # was no longer on screen.
    with SessionLocal() as s:
        jj = s.get(Jadwal, jid)
        jj.status = StatusJadwal.dispute
        rr = s.scalar(select(ResponsJadwal).where(ResponsJadwal.jadwal_id == jid,
                                                  ResponsJadwal.dosen_kode == "ZZA"))
        rr.respons, rr.alasan = Respons.dispute, "salah pencet"
        s.commit()
    r = tangani(UID, "/jadwal")
    assert any("Batalkan kendala" in c[0] for baris in r.tombol for c in baris), r.tombol
    r = tangani(UID, f"tarik:{jid}:9990001")
    assert "sudah saya tarik" in r.teks, r.teks
    with SessionLocal() as s:
        assert s.get(Jadwal, jid).status == StatusJadwal.diblast
        rr = s.scalar(select(ResponsJadwal).where(ResponsJadwal.jadwal_id == jid,
                                                  ResponsJadwal.dosen_kode == "ZZA"))
        # Waiting again, not accepted: withdrawing is not agreeing.
        assert rr.respons == Respons.menunggu and rr.alasan is None
    with SessionLocal() as s:
        assert not (s.get(SesiDosen, "ZZA") or SesiDosen()).mode, "mode tidak dibersihkan"

    # TANYA-18: a day-level objection sweeps every sitting that lecturer holds that day,
    # not only the one whose button was pressed. The ones they were not looking at are
    # exactly the ones that would otherwise survive on availability just withdrawn.
    with SessionLocal() as s:
        p_ = s.get(Periode, pid)
        m2 = Mahasiswa(periode_id=pid, nim="9990002", nama="Mahasiswa Sapu",
                       pemb1="ZZB", layak_dijadwalkan=True)
        s.add(m2)
        s.commit()
        jj = s.get(Jadwal, jid)
        j2 = Jadwal(periode_id=pid, mahasiswa_id=m2.id, tanggal=jj.tanggal,
                    sesi=4, ruang="R-UJI", penguji1="ZZB", penguji2="ZZB",
                    status=StatusJadwal.diblast, versi=1)
        s.add(j2)
        s.commit()
        s.add(ResponsJadwal(jadwal_id=j2.id, dosen_kode="ZZA", peran=Peran.penguji2))
        jj.status = StatusJadwal.diblast
        s.execute(delete(Ketersediaan).where(Ketersediaan.dosen_kode == "ZZA"))
        s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid}"))
        s.commit()
        jid2, hari = j2.id, jj.tanggal.day

    tangani(UID, f"ada rapat, saya tidak bisa tanggal {hari} sama sekali")
    r = tangani(UID, "ya")
    assert "jatuh pada waktu yang baru saja ditutup" in r.teks, r.teks
    with SessionLocal() as s:
        assert s.get(Jadwal, jid2).status == StatusJadwal.dispute,             "sidang lain di hari yang sama harus ikut ditandai"
        r2 = s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid2, ResponsJadwal.dosen_kode == "ZZA"))
        assert r2.respons == Respons.dispute and "ikut terdampak" in (r2.alasan or "")
    with SessionLocal() as s:
        assert s.scalars(select(Ketersediaan).where(
            Ketersediaan.dosen_kode == "ZZA",
            Ketersediaan.dikonfirmasi_at.is_not(None))).all(), \
            "konfirmasi harus membuat jawabannya nyata"
        assert (s.get(SesiDosen, "ZZA").mode or None) is None, "mode harus bersih"

    # Accept all, from the other lecturer, settles the sitting because nobody is left.
    with SessionLocal() as s:
        s.get(Dosen, "ZZB").telegram_id = LAIN
        s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid,
            ResponsJadwal.dosen_kode == "ZZA")).respons = Respons.terima
        s.commit()
    r = tangani(LAIN, "terima_semua")
    assert "seluruhnya" in r.teks, r.teks
    with SessionLocal() as s:
        assert s.get(Jadwal, jid).status == StatusJadwal.diterima, \
            "semua peran menerima berarti sidangnya diterima"
    r = tangani(LAIN, "terima_semua")
    assert "tidak ada sidang" in r.teks.lower(), r.teks

    # C1, temuan audit 10 Agustus. Satu penguji keberatan, penguji LAIN menekan Terima.
    # Dulu jalur Terima menulis status tanpa membaca yang sekarang, jadi keberatan yang
    # masih berdiri ikut terhapus dari status sidang — dan sidangnya terjebak: hilang
    # dari kendala.daftar, ditolak kendala.selesaikan, tanpa tombol batalkan untuk yang
    # keberatan, dan memblokir susun ulang. Sementara blast_jadwal.status tetap
    # melaporkannya, jadi dua alat admin saling bertentangan.
    with SessionLocal() as s:
        j = s.get(Jadwal, jid)
        j.status = StatusJadwal.dispute
        for r_ in s.scalars(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id == jid)):
            r_.respons = (Respons.dispute if r_.dosen_kode == "ZZA"
                          else Respons.menunggu)
            r_.alasan = "ada rapat" if r_.dosen_kode == "ZZA" else None
        s.commit()
    r = tangani(LAIN, f"terima:{jid}:9990001")
    with SessionLocal() as s:
        assert s.get(Jadwal, jid).status == StatusJadwal.dispute, \
            "C1: keberatan ZZA terhapus gara-gara ZZB menekan Terima"
        assert s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid,
            ResponsJadwal.dosen_kode == "ZZB")).respons == Respons.terima, \
            "jawaban ZZB sendiri tetap harus tercatat"

    # Dan begitu keberatannya dicabut, sidangnya baru boleh selesai.
    with SessionLocal() as s:
        s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid,
            ResponsJadwal.dosen_kode == "ZZA")).respons = Respons.terima
        j = s.get(Jadwal, jid)
        from .status_jadwal import perbarui
        perbarui(s, j)
        s.commit()
        assert s.get(Jadwal, jid).status == StatusJadwal.diterima

    # C10, temuan audit 10 Agustus. Menyusun ulang jadwal menghapus seluruh baris periode
    # lalu menyisipkan yang baru, dan SQLite memakai ulang rowid. Tombol di pesan yang
    # terlanjur terkirim masih membawa id lama, dan pemeriksaan kepemilikan saja tidak
    # menangkapnya: dosennya memang punya baris di id itu, hanya untuk mahasiswa lain.
    with SessionLocal() as s:
        j = s.scalar(select(Jadwal).where(Jadwal.id == jid))
        j.status = StatusJadwal.diblast
        for r_ in s.scalars(select(ResponsJadwal).where(ResponsJadwal.jadwal_id == jid)):
            r_.respons, r_.alasan, r_.responded_at = Respons.menunggu, None, None
        s.commit()

    # NIM yang salah pada id yang benar: inilah bentuk tombol basi sesudah susun ulang.
    r = tangani(UID, f"terima:{jid}:9999999")
    assert "tidak saya pakai" in r.teks or "tidak ada dalam daftar" in r.teks, r.teks
    with SessionLocal() as s:
        assert s.scalar(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id == jid,
            ResponsJadwal.dosen_kode == "ZZA")).respons == Respons.menunggu, \
            "C10: tombol dengan NIM salah tetap diterima"

    # Tombol format lama, tanpa NIM sama sekali, juga ditolak: justru pesan lama itu
    # yang berisiko, karena dikirim sebelum penandanya ada.
    r = tangani(UID, f"terima:{jid}")
    assert "sudah tidak berlaku" in r.teks, r.teks

    # Dan NIM yang benar tetap jalan.
    r = tangani(UID, f"terima:{jid}:9990001")
    assert "terima kasih" in r.teks.lower() or "diterima" in r.teks.lower(), r.teks

    # Routing kalimat kendala, temuan uji manual Iqbal 11 Agustus. Diuji di tingkat
    # pemilih cabangnya, bukan lewat percakapan penuh, karena yang salah memang
    # pemilihnya: sebelum ini "mohon diganti ke hari jumat 28 agustus" direbut cabang
    # C17 dan dosennya ditanya siapa "hari jumat".
    from .pengganti import cari_dosen as _cd, sebut_waktu as _sw

    def _cabang(teks: str) -> str:
        with SessionLocal() as ss_:
            kode, sebut = _cd(ss_, teks, kecuali=set())
        if sebut and not (not kode and _sw(sebut)):
            return "pengganti"
        return "usul" if any(x in teks.lower() for x in USUL) else "ketersediaan"

    for teks, harap in [
        ("mohon diganti ke hari jumat 28 agustus", "usul"),
        ("diganti ke minggu berikutnya ya", "usul"),
        ("diganti ke senin", "usul"),
        ("usul pindah ke 28 agustus sesi 2", "usul"),
        ("tidak bisa hari itu, ada rapat fakultas", "ketersediaan"),
    ]:
        assert _cabang(teks) == harap, f"{teks!r} -> {_cabang(teks)}, harusnya {harap}"

    # Dan yang harus TETAP dibaca sebagai nama, supaya perbaikannya tidak kebablasan.
    with SessionLocal() as ss_:
        ss_.add(Dosen(kode="ZZH", nama="HARI GUNAWAN", jfa="Lektor", aktif=True))
        ss_.commit()
    assert _cabang("tolong digantikan Pak Hari saja") == "pengganti", \
        "nama dosen sungguhan harus menang atas kata waktu"

    # Balasan usul memantulkan tanggal DAN sesi yang dipahami. Sumbernya _cari_tanggal,
    # sama dengan yang memasang patokannya: `urai` membaca kalimat panjang di bawah
    # sebagai ketersediaan sesi 2 sepanjang periode dan mengembalikan 1-4 Agustus.
    from .permintaan import _cari_tanggal as _ct

    class _P:                        # periode sendiri, supaya uji tidak ikut data uji
        tanggal_mulai, tanggal_selesai = date(2026, 8, 1), date(2026, 8, 31)

    panjang = ("tidak bisa di tanggal 27 dan sesi 2, karena ada acara "
               "mohon diganti ke hari jumat 28 agustus")
    assert _ct(panjang, _P()) == date(2026, 8, 28), f"salah: {_ct(panjang, _P())}"
    assert _ct("usul pindah ke 28 agustus sesi 2", _P()) == date(2026, 8, 28)
    assert _ct("tidak bisa hari itu, ada rapat", _P()) is None, \
        "kalimat tanpa tanggal tidak boleh mengarang patokan"

    # ---------------------------------------------------------------- D5
    # Menerima satu sidang tidak boleh menutup daftarnya (temuan demo butir 10). Tombol
    # menyunting pesan yang sedang dibaca, jadi konfirmasi menimpa daftarnya, dan dulu
    # balasannya tidak membawa satu tombol pun: dosen dengan 36 sidang harus tahu
    # sendiri untuk mengetik /jadwal, 35 kali.
    from . import blast as _blast
    dikirim, berkas = [], []
    _kirim_asli, _berkas_asli = _blast._kirim, _blast.kirim_berkas
    _blast._kirim = lambda cid, teks, tombol=None: (
        dikirim.append((cid, teks, tombol)) or True)
    # Isinya ikut dicatat, bukan cuma namanya. Sebelum 16 Agustus stub ini membuang
    # `isi`, jadi tidak ada uji yang bisa memeriksa apa yang benar-benar dikirim, dan
    # perubahan menjadi satu berkas gabungan tidak akan tertangkap sama sekali.
    _blast.kirim_berkas = lambda cid, nama, isi, keterangan="": (
        berkas.append((cid, nama, isi, keterangan)) or True)
    try:
        with SessionLocal() as s:
            s.get(Dosen, "ZZA").telegram_id = UID
            # Satu sidang yang belum dijawab, tertinggal di periode SEKARANG, lalu
            # periode baru dibuka di atasnya. Inilah yang dulu ikut tersapu "Terima
            # semua": cabang itu memungut setiap baris menunggu milik dosen ini tanpa
            # peduli periodenya, jadi satu tekan menerima sidang semester lalu yang
            # tidak pernah dia lihat di layarnya.
            m_lama = Mahasiswa(periode_id=pid, nim="9990009", nama="Mhs Lama",
                               pemb1="ZZA", layak_dijadwalkan=True)
            s.add(m_lama)
            s.commit()
            j_lama = Jadwal(periode_id=pid, mahasiswa_id=m_lama.id,
                            tanggal=date(2026, 8, 6), sesi=4, ruang="R-UJI",
                            penguji1="ZZB", penguji2="ZZB",
                            status=StatusJadwal.diblast, versi=1)
            s.add(j_lama)
            s.commit()
            s.add(ResponsJadwal(jadwal_id=j_lama.id, dosen_kode="ZZA",
                                peran=Peran.pemb1))
            s.commit()
            jid_lama = j_lama.id

            p_baru = Periode(nama="periode berikutnya", tanggal_mulai=date(2027, 1, 4),
                             tanggal_selesai=date(2027, 1, 8),
                             status=StatusPeriode.disetujui)
            s.add(p_baru)
            s.commit()
            baru = []
            for n in range(3):
                mm = Mahasiswa(periode_id=p_baru.id, nim=f"999100{n}",
                               nama=f"Mhs D5 {n}", pemb1="ZZA", layak_dijadwalkan=True)
                s.add(mm)
                s.commit()
                jj = Jadwal(periode_id=p_baru.id, mahasiswa_id=mm.id,
                            tanggal=date(2027, 1, 5), sesi=n + 1, ruang="R-UJI",
                            penguji1="ZZB", penguji2="ZZB",
                            status=StatusJadwal.diblast, versi=1)
                s.add(jj)
                s.commit()
                s.add(ResponsJadwal(jadwal_id=jj.id, dosen_kode="ZZA",
                                    peran=Peran.pemb1))
                baru.append((jj.id, mm.nim))
            s.commit()

        # Daftarnya menawarkan Terima semua, dan hanya menghitung periode berjalan.
        r = tangani(UID, "/jadwal")
        semua = [a for baris in (r.tombol or []) for _, a in baris]
        assert "terima_semua" in semua, f"tombol Terima semua tidak ada: {r.tombol}"
        assert "Mhs Lama" not in r.teks, "daftar tidak boleh memuat periode lalu"

        # Menerima satu: daftarnya dikirim ULANG di bawah, dan balasannya bertombol.
        dikirim.clear()
        r = tangani(UID, f"terima:{baru[0][0]}:{baru[0][1]}")
        assert r.tombol, "balasan Terima tidak boleh tanpa tombol"
        assert "menunggu konfirmasi" in r.teks, r.teks
        assert dikirim, "daftar sidang harus dikirim ulang sesudah Terima"
        assert "terjadwal pada" in dikirim[-1][1], dikirim[-1][1]
        assert dikirim[-1][2], "daftar yang dikirim ulang harus membawa tombolnya"

        # Terima semua: hanya periode berjalan, dan TIDAK mengirim berkas apa pun.
        berkas.clear()
        r = tangani(UID, "terima_semua")
        assert "2 sidang" in r.teks, r.teks
        assert not berkas, "Terima semua tidak boleh langsung mengirim berkas kalender"
        assert any("kirim_ics_semua" == a for baris in (r.tombol or [])
                   for _, a in baris), r.tombol
        with SessionLocal() as s:
            assert s.scalar(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id == jid_lama)).respons == Respons.menunggu, \
                "Terima semua ikut menerima sidang periode lalu"

        # Dan berkasnya menyusul begitu diminta. SATU berkas berisi seluruh sidangnya,
        # bukan satu berkas per sidang: temuan demo 16 Agustus, dosen dengan lima sidang
        # menerima lima lampiran dan harus mengetuk tiap satunya.
        r = tangani(UID, "kirim_ics_semua")
        assert len(berkas) == 1, f"harus SATU berkas gabungan, dapat {len(berkas)}"
        # Tiga acara, bukan empat: sidang yang diterima di periode sebelumnya tidak ikut,
        # karena berkas kalender periode lalu bukan yang dosen minta.
        isi_ics = berkas[0][2]
        assert isi_ics.count("BEGIN:VEVENT") == 3, isi_ics.count("BEGIN:VEVENT")
        assert isi_ics.count("BEGIN:VCALENDAR") == 1, "harus satu VCALENDAR"
        assert "berkas kalender" in r.teks.lower() and r.tombol, r.teks
    finally:
        _blast._kirim, _blast.kirim_berkas = _kirim_asli, _berkas_asli
    print("OK, Terima tidak menutup daftar, Terima semua berhenti di periode berjalan")

    # Aturan Iqbal, temuan demo butir 6: balasan bot dosen SELALU punya tombol, karena
    # dosen memperlakukan ini sebagai bot dan tombol itu penuntunnya. Aturan yang paling
    # mudah dilanggar tanpa sadar, jadi disisir dari sumbernya, bukan dihafal.
    #
    # Yang dikecualikan hanya balasan sebelum akun tertaut: di situ bot belum tahu
    # siapa yang bicara, dan setiap tombol yang ada butuh dosen yang sudah dikenali.
    # Batasnya baris `# ---------------- not linked yet`.
    import re as _re
    _src = open(__file__, encoding="utf-8").read()
    _batas = _src.index("# ---------------- not linked yet")
    _buntu = []
    for _m in _re.finditer(r"return Balasan\(", _src[:_batas]):
        _i, _dalam = _m.end(), 1
        while _dalam and _i < len(_src):
            _dalam += {"(": 1, ")": -1}.get(_src[_i], 0)
            _i += 1
        _blok = _src[_m.end():_i]
        if "tombol" not in _blok and "ditangani=False" not in _blok:
            _buntu.append((_src[:_m.start()].count("\n") + 1,
                           " ".join(_blok.split())[:60]))
    assert not _buntu, ("balasan tanpa tombol, dosen jadi buntu:\n"
                        + "\n".join(f"  baris {b}: {t}" for b, t in _buntu))
    print("OK, tidak ada balasan bot dosen yang buntu tanpa tombol")

    # Butir 14 dan 5. Menu mengikuti tahap, dan tombol Menu utama hidup di setiap tahap.
    # Yang kedua ditemukan waktu mengerjakan yang pertama, dan lebih parah: penanganan
    # "menu" duduk di dalam alur ketersediaan, jadi sesudah jadwal terbit setiap tombol
    # Menu utama menjawab "saya hanya menangani pengisian ketersediaan". Fase itu justru
    # yang paling banyak tombolnya.
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        p.status = StatusPeriode.disetujui
        p.batas_ketersediaan = None
        s.commit()
    r = tangani(UID, "menu")
    assert "Jadwalnya sudah disusun" in r.teks, r.teks
    assert "sudah ditutup" in r.teks, "pengisian yang sudah lewat harus disebut ditutup"
    assert r.tombol and r.tombol[0][0][1] == "/jadwal", \
        f"Jadwal saya harus paling depan sesudah jadwal terbit: {r.tombol}"
    assert "hanya menangani pengisian" not in r.teks, \
        "tombol Menu utama mati di tahap ini"

    # Batas pengisian ditampilkan, tapi TIDAK PERNAH dikarang. Periode tanpa batas harus
    # diam soal batas, bukan diperhalus jadi 'secepatnya'.
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        p.status = StatusPeriode.kumpul_ketersediaan
        s.commit()
    r = tangani(UID, "menu")
    assert "paling lambat" not in r.teks, "batas yang tidak pernah disetel ikut muncul"
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        p.batas_ketersediaan = date(2027, 1, 6)
        s.commit()
    r = tangani(UID, "menu")
    assert "paling lambat 06 January 2027" in r.teks, r.teks
    assert "tiga hal yang kami tanyakan" in r.teks, "fase pengisian harus tetap bertanya"
    print("OK, menu mengikuti tahap periode dan menyebut batas hanya bila ada")

    # Butir 1. Deep link, dari sisi bot: satu ketukan menautkan akun DAN langsung
    # membuka menunya. Kalau tautannya cuma menautkan lalu diam, dosen berakhir di
    # layar kosong, dan tiga langkah yang dihapus digantikan satu kebingungan.
    from .tautan import buat as _buat_tautan
    BARU = 999000009
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        p.status = StatusPeriode.kumpul_ketersediaan
        d = s.get(Dosen, "ZZB")
        d.telegram_id = None
        s.commit()
        tok = _buat_tautan(s, "ZZB", p)
        s.commit()
    r = tangani(BARU, f"/start {tok}")
    assert "sudah terhubung sebagai" in r.teks and "ZZB" in r.teks, r.teks
    assert "tiga hal yang kami tanyakan" in r.teks, \
        "tautan harus langsung membuka menunya, bukan berhenti di ucapan terima kasih"
    assert r.tombol, r.teks
    with SessionLocal() as s:
        assert s.get(Dosen, "ZZB").telegram_id == BARU

    # Ketukan kedua dari akun yang sama: ditolak, tapi diberi tahu bahwa memang tidak
    # ada yang perlu dia lakukan.
    r = tangani(BARU, f"/start {tok}")
    assert "sudah pernah dipakai" in r.teks and "sudah terhubung" in r.teks, r.teks

    # Token ngawur tidak boleh membuat bot diam, dan harus menyebut jalan lain.
    r = tangani(999000010, "/start bukan-token")
    assert "3 huruf" in r.teks, r.teks
    print("OK, deep link menautkan sekali ketuk lalu membuka menu")

    print("OK, 18 kasus penghubungan + 10 kasus ketersediaan + 34 kasus jadwal "
          "+ 7 kasus rute kendala lulus")

    # ---------------------------------------------------------------- L5
    # Kendala benar-benar sampai ke admin prodi yang benar.
    #
    # Yang diuji BUKAN "fungsinya dipanggil" melainkan "pesannya keluar dan alamatnya
    # benar", karena sebelum ini kalimat "sudah saya teruskan ke admin prodi" sudah ada
    # di sepuluh tempat dan tidak satu pun benar-benar meneruskan apa pun.
    from . import blast as _blast
    from .models import Admin as _Admin

    keluar: list[tuple[int, str]] = []
    asli_kirim_admin = _blast._kirim_admin
    _blast._kirim_admin = lambda cid, teks: (keluar.append((cid, teks)), True)[1]
    try:
        with SessionLocal() as s:
            # Mahasiswa uji berprodi S1 RPL, ejaan yang dipakai MAHASISWA. Adminnya
            # terdaftar dengan ejaan "RPL", yang dipakai orang waktu mendaftarkan admin.
            # Dua ejaan berbeda untuk prodi yang sama, dan itu kasus sungguhan.
            m_uji = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "9990001"))
            m_uji.prodi = "S1 RPL"
            s.add_all([
                _Admin(telegram_id=770001, nama="Admin RPL", prodi="RPL", aktif=True),
                _Admin(telegram_id=770002, nama="Admin IF", prodi="S1 Informatika",
                       aktif=True),
                _Admin(telegram_id=770003, nama="Super", prodi=None, aktif=True),
            ])
            jj = s.scalar(select(Jadwal).where(Jadwal.mahasiswa_id == m_uji.id))
            jj.status = StatusJadwal.diblast
            rr = s.scalar(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id == jj.id, ResponsJadwal.dosen_kode == "ZZA"))
            rr.respons, rr.alasan = Respons.menunggu, None
            s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jj.id}"))
            s.commit()
            jid_l5 = jj.id

        keluar.clear()
        r = tangani(UID, "saya ada sidang lain, mohon dipindah")
        assert keluar, "kendala tidak diteruskan ke admin mana pun"
        tujuan = {cid for cid, _ in keluar}
        assert tujuan == {770001}, f"salah alamat: {tujuan}"
        isi = keluar[0][1]
        assert "ZZA" in isi and "9990001" in isi, isi
        assert "S1 RPL" in isi, "prodinya harus disebut supaya salah alamat terlihat"
        assert "saya ada sidang lain" in isi, "alasan dosen harus diteruskan apa adanya"
        print("OK, L5: kendala sampai ke admin RPL meski ejaan prodinya berbeda")
        print("OK, L5: admin prodi lain dan admin tak-terbatas tidak ikut menerima")

        # Prodi yang tidak dikenali tidak boleh membuat kendalanya hilang.
        with SessionLocal() as s:
            s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "9990001")).prodi = "AJG"
            jj = s.get(Jadwal, jid_l5)
            jj.status = StatusJadwal.diblast
            rr = s.scalar(select(ResponsJadwal).where(
                ResponsJadwal.jadwal_id == jid_l5, ResponsJadwal.dosen_kode == "ZZA"))
            rr.respons, rr.alasan = Respons.menunggu, None
            s.merge(SesiDosen(dosen_kode="ZZA", mode=f"kendala:{jid_l5}"))
            s.commit()
        keluar.clear()
        tangani(UID, "tidak bisa, ada agenda fakultas")
        assert {cid for cid, _ in keluar} == {770003}, \
            "prodi tak dikenal harus jatuh ke admin tak-terbatas, bukan hilang"
        print("OK, L5: prodi tak dikenal jatuh ke admin tak-terbatas, tidak hilang")
    finally:
        _blast._kirim_admin = asli_kirim_admin
        with SessionLocal() as s:
            for a in s.scalars(select(_Admin).where(_Admin.telegram_id >= 770001)):
                s.delete(a)
            s.commit()
