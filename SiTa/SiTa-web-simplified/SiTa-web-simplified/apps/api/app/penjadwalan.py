"""
Stage 3 wiring: database to solver to database (alur-jadwal.md section 6).

The solver stays pure, so this file does the impure half: read the period's data, shape
it into the documented JSON contract, call the solver, run the independent checker, and
only then store anything.

The order matters. Nothing is written until the checker passes. A schedule that
violates a hard rule must never reach the database, because once it is stored the admin
may act on it before anyone notices.
"""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select

from . import riwayat as R
from . import teks as T
from .db import SessionLocal
from .models import (AuditLog, CalonPenguji, Dosen, Jadwal, JenisPermintaan,
                     Ketersediaan, Mahasiswa, Periode, Permintaan, ResponsJadwal, Ruang,
                     Sesi, StatusJadwal, StatusPeriode, StatusPermintaan)

# apps/solver is a sibling app, not a package dependency, so it is added by path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solver"))
from penjadwal.pemeriksa import periksa  # noqa: E402
from penjadwal.solver import selesaikan  # noqa: E402

# Jumlah worker CP-SAT. Dua, bukan delapan yang jadi bawaan solver, dan alasannya
# memori bukan kecepatan.
#
# Diukur 12 Agustus pada 437 mahasiswa, dengan mencuplik RSS SELAMA solver bekerja:
#
#     worker 2  ->  puncak 1.520 MB, selesai 22,0 detik
#     worker 8  ->  puncak 3.510 MB, selesai 20,5 detik
#
# Jadi delapan worker membeli 1,5 detik dengan 2 GB. Di mesin bot admin, `e2-medium`
# dengan 4 GiB yang sudah dipakai Hermes sekitar 0,8 GB, delapan worker DIBUNUH di
# tengah penyusunan. Gejalanya bukan pesan kesalahan: prosesnya hilang, dan admin cuma
# melihat bot diam.
#
# JANGAN turunkan ke satu. Satu worker butuh 96 sampai 144 detik dan menghabiskan
# seluruh anggaran waktu 120 detik tanpa margin.
#
# Bisa dinaikkan lewat lingkungan kalau mesinnya memang lebih besar, tanpa mengubah
# kode. Yang menentukan MEMORI mesinnya, bukan jumlah intinya.
WORKER = int(os.environ.get("SOLVER_WORKER") or 2)


# C20, 19 Agustus 2026, dari Pak Rifki: "Izin belajar masih ngajar, masih dikenai
# kewajiban [meng]uji. Kalau tugas belajar enggak ngajar" (18:11).
#
# Ditulis sebagai satu predikat, bukan sebagai penyaring SQL di tempat pemakaian, karena
# aturannya dipakai di dua tempat yang harus selalu sepakat: kolam penguji dan laporan
# beban nol C8. Dua salinan `where` yang harus dijaga tetap sama adalah cara paling mudah
# membuat keduanya diam-diam berbeda.
#
# Tiga hal yang menentukan, dan ketiganya gagal senyap kalau salah:
#
#   .strip().lower()   berkas SDM memuat "Aktif" dan "Aktif ", "Tugas Belajar" dan
#                      "Tugas Belajar ". Tanpa ini penyaringnya meleset tanpa galat
#   startswith         "Aktif (ijin belajar)" TIDAK boleh ikut tersaring. Ia tetap
#                      mengajar dan tetap kena kewajiban menguji, jadi tetap di kolam
#   kosong = boleh     8 dari 191 baris SDM statusnya kosong. Mengeluarkan dosen atas
#                      dasar data yang tidak ada lebih berbahaya daripada memasukkannya:
#                      yang pertama menghilangkan penguji tanpa jejak, yang kedua paling
#                      buruk menjadwalkan orang yang lalu bilang tidak bisa
TUGAS_BELAJAR = "tugas belajar"


def boleh_menguji(d: Dosen) -> bool:
    """C20. Tugas belajar keluar dari kolam penguji; izin belajar tetap masuk."""
    return not (d.status_kepegawaian or "").strip().lower().startswith(TUGAS_BELAJAR)


def tanggal_wajib(periode: Periode, s, tanggal: list[str]) -> dict[str, list[str]]:
    """C16. Which dates each student is pinned to by a lecturer's request (TANYA-33).

    Two shapes reduce to the same thing, a set of dates the sitting must fall on:
    "tolong Budi tanggal 5" is that date, and "diplot akhir, masih menunggu LoA" is the
    last two working days of the period, which is what Bu Lathifah means by "di akhir".

    A rejected request is not enforced, and when one student collects several requests
    the newest wins. Both are the admin's call to make and hers to reverse; the ordering
    by id is what makes the reversal work, since a fresh request outranks an old one
    without anything having to be deleted.
    """
    kerja = [t for t in tanggal if date.fromisoformat(t).weekday() < 5] or tanggal
    akhir = kerja[-2:]
    out: dict[str, list[str]] = {}
    for pr in s.scalars(select(Permintaan)
                        .where(Permintaan.periode_id == periode.id,
                               Permintaan.status != StatusPermintaan.ditolak,
                               Permintaan.nim.is_not(None))
                        .order_by(Permintaan.id)):
        if pr.jenis is JenisPermintaan.tunggu_loa:
            out[pr.nim] = akhir
        elif pr.tanggal:
            out[pr.nim] = [pr.tanggal.isoformat()]
    return out


def sesi_wajib(periode: Periode, s) -> dict[str, int]:
    """C16, the session half. Which students are pinned to one session, and to which.

    A separate function and a separate key in the solver contract rather than a richer
    `tanggal_wajib`, because that dict is read in five places and changing its shape means
    touching all of them at once for a field most requests do not carry.

    Only sessions a lecturer INSISTED on appear here (`Permintaan.sesi_wajib`, set by
    `permintaan.sesi_diwajibkan`). A suggested session stays out, so the solver keeps its
    freedom and the suggestion reaches the admin as text.

    Same reversal rules as the dates: a rejected request does not bind, and the newest
    request for a student wins.
    """
    out: dict[str, int] = {}
    for pr in s.scalars(select(Permintaan)
                        .where(Permintaan.periode_id == periode.id,
                               Permintaan.status != StatusPermintaan.ditolak,
                               Permintaan.nim.is_not(None),
                               Permintaan.sesi_wajib.is_not(None))
                        .order_by(Permintaan.id)):
        out[pr.nim] = pr.sesi_wajib
    return out


def bangun_input(periode: Periode, s) -> dict:
    """Turn the stored period into the solver's JSON contract."""
    # HARI KERJA SAJA. Sebelum 16 Agustus baris ini mengembalikan setiap hari kalender,
    # dan solver memakainya: diuji pada periode 2526-1 yang sungguhan, 22 Desember sampai
    # 9 Januari, ia menempatkan 16 sidang pada 25 Desember, 19 pada Sabtu 3 Januari, dan
    # 17 pada Minggu 4 Januari. Empat hari tersibuk dalam jadwalnya adalah dua akhir pekan
    # dan Natal.
    #
    # Tidak ada satu pun uji yang menangkapnya, dan sebabnya layak dicatat: `bench` memulai
    # periodenya 1 September dan tidak pernah ada yang memeriksa hari apa yang terpakai,
    # sementara pemeriksa mandiri memeriksa C1 sampai C16 dan "jangan sidang hari Minggu"
    # bukan salah satu di antaranya. Aturannya tidak tertulis karena tidak ada manusia yang
    # perlu diberi tahu.
    #
    # Penyaring yang sama sudah ada di `tanggal_wajib` di bawah, dipakai menghitung "dua
    # hari kerja terakhir" untuk C16, jadi sistem ini memang sudah menganggap sidang cuma
    # di hari kerja. Yang hilang cuma penerapannya di tempat yang menentukan.
    #
    # `or semua` menjaga hal yang sama dengan `tanggal_wajib`: rentang yang seluruhnya
    # akhir pekan sudah ditolak `periode.periksa_rentang`, tapi kalau suatu saat lolos,
    # lebih baik solver menjadwalkan sesuatu daripada mengembalikan periode kosong yang
    # gejalanya tidak menunjuk sebabnya.
    #
    # Tanggal merah TIDAK bisa dihitung dari kalender, jadi datang dari admin lewat
    # `libur.tutup`. FIF melewati 26 Desember dan 1 Januari pada periode 2526-1, dan tidak
    # ada aturan yang menghasilkan keduanya.
    from .libur import daftar as _tutup
    semua = [(periode.tanggal_mulai + timedelta(days=i)).isoformat()
             for i in range((periode.tanggal_selesai - periode.tanggal_mulai).days + 1)]
    ditutup = _tutup(periode)
    tanggal = [t for t in semua
               if date.fromisoformat(t).weekday() < 5 and t not in ditutup] or semua
    sesi = [n for (n,) in s.execute(select(Sesi.nomor).order_by(Sesi.nomor))]
    ruang = [n for (n,) in s.execute(select(Ruang.nama).where(Ruang.aktif.is_(True)))]

    # C20 disaring dari DAFTAR CALON PENGUJI, bukan dari kolam dosen, dan bedanya
    # menentukan benar atau tidaknya jadwal.
    #
    # Percobaan pertama mengeluarkan mereka dari `dosen` sama sekali. Ujinya langsung
    # menangkap dua hal. Satu, mereka TETAP terjadwal, karena solver membaca
    # `calon_penguji` apa adanya dan tidak pernah memeriksa apakah calonnya ada di
    # kolam. Dua, dan ini lebih berbahaya: dosen tugas belajar yang kebetulan jadi
    # PEMBIMBING hilang dari kolam, sehingga bentrok jam dan beban C7-nya berhenti
    # dihitung, dan solver bebas menaruh dua sidang berbeda di jam yang sama untuk orang
    # yang sama. Aturan yang dimaksudkan menjaga malah melanggar prinsip 4.
    #
    # Jadi semuanya tetap di kolam, supaya bentrok dan beban tetap terhitung, dan yang
    # dipotong cuma kelayakan MENGUJI. Pembimbing tugas belajar tetap wajib hadir di
    # sidang bimbingannya sendiri; C20 tidak menghapus kewajiban itu, ia cuma melarang
    # menambahkan tugas menguji orang lain.
    dosen: dict[str, dict] = {}
    boleh_uji: set[str] = set()
    dikecualikan: list[str] = []
    for d in s.scalars(select(Dosen).where(Dosen.aktif.is_(True))):
        dosen[d.kode] = {"jfa": d.jfa, "tidak_bisa": []}
        if boleh_menguji(d):
            boleh_uji.add(d.kode)
        else:
            dikecualikan.append(d.kode)
    # Only confirmed availability counts (P-04). An unconfirmed parse is not a fact.
    for k in s.scalars(select(Ketersediaan).where(
            Ketersediaan.periode_id == periode.id,
            Ketersediaan.bisa.is_(False),
            Ketersediaan.dikonfirmasi_at.is_not(None))):
        if k.dosen_kode in dosen:
            dosen[k.dosen_kode]["tidak_bisa"].append([k.tanggal.isoformat(), k.sesi])

    wajib = tanggal_wajib(periode, s, tanggal)
    wajib_sesi = sesi_wajib(periode, s)
    mahasiswa = []
    for m in s.scalars(select(Mahasiswa).where(
            Mahasiswa.periode_id == periode.id,
            Mahasiswa.layak_dijadwalkan.is_(True))):
        # C20 dipotong di sini. Mahasiswa yang seluruh calonnya tugas belajar akan
        # ditolak solver dengan "calon penguji sah cuma 0, butuh 2", dan itu jawaban
        # yang benar: admin perlu menambahkan calon, bukan dibiarkan mengira sidangnya
        # aman padahal pengujinya sedang sekolah.
        calon = [c for (c,) in s.execute(
            select(CalonPenguji.dosen_kode)
            .where(CalonPenguji.mahasiswa_id == m.id)
            .order_by(CalonPenguji.urutan)) if c in boleh_uji]
        mahasiswa.append({
            "nim": m.nim,
            "pemb": [x for x in (m.pemb1, m.pemb2) if x],
            "calon_penguji": calon,
            "prodi": m.prodi,
            "dua_sesi": bool(m.dua_sesi),
            "tanggal_wajib": wajib.get(m.nim),
            "sesi_wajib": wajib_sesi.get(m.nim),
        })

    # C6. Keys are joined with "|" because the contract travels as JSON and JSON has no
    # tuple. The recency weighting lives here rather than in the solver: which semester
    # counts for more is a policy this faculty can change, and the solver should not have
    # to be re-read when it does.
    pasangan = {f"{a}|{b}": w for (a, b), w in
                R.pasangan_berbobot(s, kecuali_periode=periode.id).items()}

    return {"periode": {"tanggal": tanggal, "sesi": sesi}, "ruang": ruang,
            "dosen": dosen, "mahasiswa": mahasiswa, "pasangan": pasangan,
            # Dibawa keluar supaya kolam yang menyusut tidak pernah senyap. Solver
            # mengabaikan kunci yang tidak dikenalnya, dan admin berhak tahu bahwa 27
            # dosen tidak ikut dipertimbangkan beserta sebabnya.
            "dikecualikan_c20": sorted(dikecualikan),
            "konfigurasi": {"min_jfa_penguji1": "Asisten Ahli",
                            # Bu Lathifah, 4 Agustus (meet 29:19): "pembimbing 2 itu
                            # tidak wajib hadir". Kami memaksanya True sejak awal, yang
                            # mengikat DUA dosen di tiap sidang alih-alih satu dan
                            # membuat solver menyerah pada kasus yang sebenarnya bisa
                            # dijadwalkan. Diukur pada data uji: 10 mahasiswa sudah
                            # gagal, sementara tanpa paksaan itu berhasil sampai 16.
                            "pemb2_wajib_hadir": False}}


def jadwalkan(periode_id: int | None = None, aktor: str = "admin",
              detik_maks: int = 120, abaikan_permintaan: bool = False,
              lepas_final: bool = False) -> str:
    """Solve the period and store the result. Returns the message for the admin.

    `abaikan_permintaan` drops every C16 date pin. It exists because the alternative,
    when the pins are what make the week impossible, used to be no schedule at all. It
    is never the default: those pins are promises made to lecturers, and breaking them
    is the admin's call to make out loud.
    """
    with SessionLocal() as s:
        p = (s.get(Periode, periode_id) if periode_id
             else s.scalar(select(Periode).order_by(Periode.id.desc())))
        if not p:
            return "Belum ada periode. Impor datanya dulu."

        data = bangun_input(p, s)
        if not data["mahasiswa"]:
            return "Tidak ada mahasiswa yang siap dijadwalkan. Perbaiki dulu data yang ditolak."
        if not data["ruang"]:
            return "Tidak ada ruang terdaftar. Impor daftar ruang dulu."

        # Hand the solver last time's answer. The model has many equally optimal
        # schedules and eight parallel workers pick whichever turns up first, so without
        # this a re-solve after one objection reshuffled sittings nobody complained
        # about. Measured on 60 sittings with one lecturer closing one day: 2 unchanged
        # without the hint, 58 with it.
        nim_of = {m.id: m.nim for m in s.scalars(
            select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}
        sebelumnya = [{"nim": nim_of[j.mahasiswa_id], "tanggal": j.tanggal.isoformat(),
                       "sesi": j.sesi, "penguji1": j.penguji1, "penguji2": j.penguji2,
                       # Ruangnya ikut, supaya solver bisa mempertahankannya. Tanpa ini
                       # ruang dibagi ulang dari nol tiap kali dan sidang yang jamnya
                       # tidak berubah tetap terhitung berubah.
                       "ruang": j.ruang}
                      for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == p.id))
                      if j.mahasiswa_id in nim_of] or None
        if abaikan_permintaan:
            # Both halves of C16, not only the dates. Dropping the date pin while keeping
            # the session pin would leave the schedule constrained by the half nobody
            # asked to keep, and an admin who said "ignore the requests" would still get
            # a refusal caused by one.
            for m in data["mahasiswa"]:
                m["tanggal_wajib"] = None
                m["sesi_wajib"] = None

        h = selesaikan(data, detik_maks=detik_maks, sebelumnya=sebelumnya, worker=WORKER)

        # JADWAL SEBAGIAN, hanya sesudah yang ketat gagal.
        #
        # Sebelum ini, satu mahasiswa yang mustahil membuat SELURUH periode tidak
        # menghasilkan apa-apa. Diukur pada instans 454 mahasiswa: UNKNOWN tanpa satu pun
        # sidang bahkan sesudah 1.805 detik, padahal 440-an di antaranya bisa dijadwalkan,
        # dan pesannya tidak menunjuk siapa pun. Admin memegang kegagalan tanpa alamat.
        #
        # Urutannya yang penting, dan sengaja bukan "langsung longgar saja". Jalur ketat
        # menjamin semua orang kebagian; kalau ia berhasil, tidak ada alasan menawarkan
        # yang kurang. Yang longgar baru masuk ketika pilihan sebenarnya bukan lagi
        # "lengkap atau sebagian", melainkan "sebagian atau tidak sama sekali".
        if not h.ok:
            sisa = selesaikan(data, detik_maks=detik_maks, sebelumnya=sebelumnya,
                              worker=WORKER, sebagian=True)
            if sisa.ok and sisa.jadwal:
                h = sisa

        if not h.ok:
            b = ["Jadwal tidak bisa disusun.", ""]
            b += T.baris(h.sebab, batas=12)
            # TANYA-25 opsi 1: coba hari atau sesi lain sebelum menyerah. Yang mengunci
            # hari dan sesi seorang mahasiswa cuma C16, jadi "coba yang lain" berarti
            # melepas patokan itu. Dijawab dengan MENGUKUR, bukan menebak: satu
            # penyusunan lagi tanpa patokan, hanya untuk tahu apakah patokannya yang
            # jadi sebab. Hasilnya tidak disimpan, karena permintaan dosen mengikat atas
            # perintah admin dan hanya admin yang boleh mengesampingkannya (C16).
            dipatok = [m["nim"] for m in data["mahasiswa"] if m.get("tanggal_wajib")]
            if dipatok:
                uji = {**data, "mahasiswa": [{**m, "tanggal_wajib": None}
                                             for m in data["mahasiswa"]]}
                coba = selesaikan(uji, detik_maks=max(20, detik_maks // 4))
                if coba.ok:
                    b += ["", f"Tanpa {len(dipatok)} permintaan khusus, jadwalnya "
                              "BISA disusun. Jadi yang mengunci permintaannya, bukan "
                              "ketersediaan dosen maupun jumlah ruangnya.",
                          "NIM yang dipatok: " + T.daftar(dipatok, batas=10),
                          "",
                          "Dua jalan: tolak permintaan yang memang tidak bisa dipenuhi "
                          "lewat permintaan_dosen, atau minta saya menyusun ulang "
                          "dengan seluruh permintaan khusus dikesampingkan. "
                          "Yang kedua mengabaikan janji ke dosen, jadi saya tidak "
                          "melakukannya tanpa diminta."]
                else:
                    b += ["", "Sudah saya coba juga tanpa seluruh permintaan khusus, "
                              "dan tetap tidak ketemu. Jadi sebabnya bukan permintaan "
                              "itu, melainkan yang disebut di atas."]
            return "\n".join(b)

        # The checker runs before any write. The solver saying OK is not evidence.
        #
        # Daftar yang tidak terjadwal DISERAHKAN ke pemeriksa, bukan disimpulkannya
        # sendiri dari jadwal. Pemeriksa yang menyimpulkan akan menyetujui setiap
        # mahasiswa yang hilang, dan justru itu yang paling perlu diperiksa.
        salah = periksa(data, h.jadwal, tak_terjadwal=set(h.tak_terjadwal))
        if salah:
            return ("Jadwal ditolak pemeriksa internal, tidak disimpan. "
                    f"{len(salah)} pelanggaran:\n" +
                    "\n".join(T.baris(salah, batas=5)))

        # Refuse to discard work the admin has already blessed. Re-solving replaces
        # every sitting, so doing it over an approved schedule would silently throw the
        # approval away, and the importer already refuses the same thing for the same
        # reason. Draft and menunggu_approval are fair game: nobody has committed to them.
        lama = s.scalars(select(Jadwal).where(Jadwal.periode_id == p.id)).all()
        terkunci = [j for j in lama if j.status not in
                    (StatusJadwal.draft, StatusJadwal.menunggu_approval)]
        # One exception, and it is the whole reason a schedule ever gets re-solved after
        # being sent: a lecturer objected. Refusing here forced the admin to cancel the
        # entire schedule first, which threw away every acceptance and made all 183
        # lecturers confirm again because one of them could not make Wednesday.
        #
        # Allowed only when something is actually in dispute. Sittings that come out
        # identical keep their status and their answers (below), so nothing anyone
        # already agreed to is discarded — which is what the old refusal was protecting.
        ada_dispute = any(j.status == StatusJadwal.dispute for j in lama)
        if terkunci and not ada_dispute:
            return (f"Penyusunan dibatalkan. {len(terkunci)} sidang sudah berstatus "
                    f"'{terkunci[0].status.value}', dan menyusun ulang akan "
                    "menggantikan semuanya.\n\n"
                    "Bila jadwalnya memang hendak disusun ulang dari awal, batalkan "
                    "jadwalnya lebih dulu.")

        # Sidang yang sudah final berkasnya sudah masuk ekspor SIPETA. Sebelum
        # pemeriksaan ini, satu keberatan saja membuka gerbang di atas dan menyeret
        # SEMUA sidang final ikut disusun ulang: mereka tidak ikut disimpan di bawah,
        # jadi mereka kembali sebagai draft, jawaban dosennya terhapus, tanpa penanda
        # perubahan dan tanpa satu pun orang diberi tahu. Berkas yang sudah diunggah
        # ke SIPETA jadi fiksi, dan tidak ada yang tahu sampai ada yang membandingkan.
        #
        # Jalan sadarnya lepas_final, mengikuti pola tulis_sheet.batalkan.
        final = [j for j in lama if j.status is StatusJadwal.final]
        if final and not lepas_final:
            nim_awal = {m.id: m.nim for m in s.scalars(
                select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}
            nim_final = [nim_awal.get(j.mahasiswa_id, "?") for j in final[:5]]
            return (f"Penyusunan dibatalkan. {len(final)} sidang sudah berstatus final, "
                    "artinya berkasnya sudah diekspor untuk SIPETA.\n\n"
                    f"Contoh: {', '.join(nim_final)}"
                    f"{' dan lainnya' if len(final) > 5 else ''}.\n\n"
                    "Menyusun ulang akan memindahkan mereka dan membuat berkas yang "
                    "sudah diunggah tidak lagi cocok. Bila memang dikehendaki, "
                    "sebutkan bahwa sidang final boleh ikut disusun ulang, dan "
                    "ekspornya harus diulang sesudahnya.")

        versi = (s.scalar(select(Jadwal.versi).where(Jadwal.periode_id == p.id)
                          .order_by(Jadwal.versi.desc())) or 0) + 1
        per_nim = {m.nim: m.id for m in s.scalars(
            select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}
        nim_dari = {v: k for k, v in per_nim.items()}

        # Remember what was already settled before throwing the old rows away.
        #
        # Re-solving replaces every sitting, so without this ONE lecturer objecting
        # resets all 483 sittings to draft, and approving again messages all 183
        # lecturers about schedules they had already accepted. The admin asked for a
        # blast to "the lecturers with a problem only", and this is what makes that the
        # default rather than a special mode: a sitting that came out identical keeps its
        # status, so it never re-enters the approve-and-send path at all.
        #
        # Rule TANYA-18 is what makes this urgent. One "Rabu saya tidak bisa" now
        # re-schedules every sitting that lecturer holds that day, so re-solving went
        # from rare to routine.
        sebelum: dict[str, tuple] = {}
        jawaban: dict[str, list] = {}
        for j in lama:
            nim = nim_dari.get(j.mahasiswa_id)
            # Disputed sittings belong here too, and leaving them out cost both halves
            # of what this dict is for. They are the single most common thing to move,
            # so the change mark (TANYA-21) never appeared on the one case that always
            # changes. And when the solver could NOT move one, dropping it here quietly
            # reset it to draft, throwing away the objection: the sitting went back to
            # looking untouched while the lecturer's complaint was still unanswered.
            # Kept as dispute now, which is what `kendala.selesaikan` exists to clear.
            # Setiap status yang sudah pernah dilihat manusia disimpan, bukan cuma tiga.
            # Sebelumnya final, disetujui, dan menunggu_approval tidak masuk sini,
            # sehingga mereka kembali sebagai draft dengan jawaban dosen terhapus. Satu
            # keberatan bisa menghapus persetujuan ratusan sidang lain, diam-diam.
            #
            # draft ikut kalau ia MEMBAWA penanda pindah: sidang yang sudah bergeser
            # tapi belum dikirim ulang berstatus draft, dan tanpa ini penandanya hilang
            # di susun ulang berikutnya, sehingga dosen kehilangan jejak asal slotnya.
            if nim and (j.status in (StatusJadwal.diblast, StatusJadwal.diterima,
                                     StatusJadwal.dispute, StatusJadwal.final,
                                     StatusJadwal.disetujui,
                                     StatusJadwal.menunggu_approval)
                        or j.sebelumnya):
                sebelum[nim] = (j.tanggal, j.sesi, j.ruang, j.penguji1, j.penguji2,
                                j.status, j.sebelumnya)
                jawaban[nim] = [
                    (r.dosen_kode, r.peran, r.respons, r.alasan, r.responded_at)
                    for r in s.scalars(select(ResponsJadwal).where(
                        ResponsJadwal.jadwal_id == j.id))]

        # Children first. ResponsJadwal points at these rows, and SQLite enforces the
        # foreign key, so deleting the parent alone fails outright.
        s.execute(delete(ResponsJadwal).where(
            ResponsJadwal.jadwal_id.in_([j.id for j in lama])))
        s.execute(delete(Jadwal).where(Jadwal.periode_id == p.id))

        tetap, berubah = 0, []
        for j in h.jadwal:
            tgl = date.fromisoformat(j.tanggal)
            kunci = (tgl, j.sesi, j.ruang, j.penguji1, j.penguji2)
            sama = sebelum.get(j.nim)
            # Room and panel are part of the comparison, not just the time: a lecturer
            # who accepted 10.00 in TULT 0501 with a particular co-examiner has not
            # accepted 10.00 somewhere else with someone else.
            utuh = sama is not None and sama[:5] == kunci
            # Marked only when a sitting that had ALREADY been sent out comes back
            # different (TANYA-21). `sebelum` holds exactly those, so a draft reshuffled
            # before anyone saw it is not a change and is not marked.
            #
            # Yang utuh MEMPERTAHANKAN penanda lamanya (sama[6]) alih-alih kehilangannya:
            # sidang yang bergeser di v2 lalu tidak tersentuh di v3 masih perlu memberi
            # tahu dosennya bahwa ia pernah pindah, karena yang dosen lihat terakhir kali
            # adalah slot sebelum v2.
            pindah = (sama[6] if utuh else None) if sama is not None else None
            if sama is not None and not utuh:
                pindah = {
                    "tanggal": sama[0].isoformat(), "sesi": sama[1], "ruang": sama[2],
                    "penguji1": sama[3], "penguji2": sama[4], "versi": versi - 1}
            baru = Jadwal(periode_id=p.id, mahasiswa_id=per_nim[j.nim],
                          tanggal=tgl, sesi=j.sesi, ruang=j.ruang,
                          penguji1=j.penguji1, penguji2=j.penguji2,
                          status=sama[5] if utuh else StatusJadwal.draft,
                          versi=versi, sebelumnya=pindah)
            s.add(baru)
            if pindah:
                berubah.append((j.nim, pindah, kunci))
            if utuh:
                tetap += 1
                s.flush()                      # need the id before the children exist
                for kode, peran, respons, alasan, pada in jawaban.get(j.nim, ()):
                    s.add(ResponsJadwal(jadwal_id=baru.id, dosen_kode=kode, peran=peran,
                                        respons=respons, alasan=alasan,
                                        responded_at=pada))
        p.status = StatusPeriode.dijadwalkan
        s.add(AuditLog(aktor=aktor, aksi="jadwalkan", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"sidang": len(h.jadwal), "versi": versi,
                               "detik": round(h.detik, 2), "status": h.status}))
        s.commit()

        beban = h.beban or {}
        b = [f"Jadwal tersusun: {len(h.jadwal)} sidang dalam {h.detik:.1f} detik.",
             f"Pemeriksa independen: 0 pelanggaran aturan keras.",
             f"Versi {versi}, statusnya masih draft dan belum dikirim ke siapa pun."]
        if h.tak_terjadwal:
            # DI PALING ATAS, sebelum kabar baiknya. Jadwal sebagian yang diumumkan
            # sebagai "tersusun" lalu menyebutkan pengecualiannya di baris kesepuluh
            # akan dibaca sebagai jadwal lengkap, dan mahasiswa yang tertinggal baru
            # ketahuan saat hari sidangnya tiba.
            b.insert(0, f"SEBAGIAN. {len(h.tak_terjadwal)} mahasiswa TIDAK masuk jadwal, "
                        "dan sidangnya tidak akan terjadi sampai sebabnya dibereskan.\n")
            b.append(f"\n{len(h.tak_terjadwal)} mahasiswa yang belum terjadwal:")
            # Alasan dari pra-periksa sudah diawali NIM-nya sendiri; alasan dari solver
            # tidak. Dipangkas di sini supaya keduanya tercetak satu bentuk.
            b += T.baris([f"{nim}: {alasan[0].removeprefix(nim + ': ')}"
                          for nim, alasan in sorted(h.tak_terjadwal.items())], batas=10)
            b.append("Sisanya di atas sudah sah dan boleh diteruskan. Yang ini perlu "
                     "diperbaiki datanya lalu disusun ulang.")
        if tetap:
            # Said plainly, because the next screen will show far fewer sittings waiting
            # for approval than the admin just saw scheduled, and silence there reads as
            # data going missing.
            b.insert(2, f"{tetap} sidang keluar sama persis seperti sebelumnya, jadi "
                        "statusnya dipertahankan dan dosennya tidak dikirimi ulang. "
                        f"Yang perlu disetujui dan diblast tinggal "
                        f"{len(h.jadwal) - tetap} sidang.")
        if berubah:
            # Spelled out, one line each, from and to. This is the list that gets acted
            # on outside the system: the room booking, the snack order, and four
            # lecturers' honoraria all follow from it (Bu Lathifah, 13:43 and 45:06).
            b.append(f"\n{len(berubah)} sidang BERUBAH dari yang sudah terkirim. "
                     "Ini yang berdampak ke ruangan, konsumsi, dan honorarium:")
            b += T.baris([f"{nim}: {lama_j['tanggal']} sesi {lama_j['sesi']} "
                          f"{lama_j['ruang']} -> {kini[0].isoformat()} sesi {kini[1]} "
                          f"{kini[2]}"
                          + ("" if (lama_j['penguji1'], lama_j['penguji2'])
                             == (kini[3], kini[4])
                             else f", penguji {lama_j['penguji1']}+{lama_j['penguji2']}"
                                  f" -> {kini[3]}+{kini[4]}")
                          for nim, lama_j, kini in berubah], batas=15)
        if beban:
            berat = max(beban, key=beban.get)
            ringan = min(beban, key=beban.get)
            b.append(f"Beban dosen: paling ringan {beban[ringan]} ({ringan}), "
                     f"paling berat {beban[berat]} ({berat}), "
                     f"rata rata {sum(beban.values())/len(beban):.1f}.")

        # C8: a lecturer who neither supervises nor examines has to have their status
        # checked. The bot reports, the admin decides. Naming the reason matters as much
        # as naming the person: zero load because nobody listed them as a candidate is a
        # data problem, while zero load on someone marked non-active is expected.
        b += _laporan_beban_nol(s, p, beban)
        # C20 disebut EKSPLISIT. Kolam penguji yang menyusut 27 orang mengubah hasil
        # penjadwalan, dan admin yang bertanya "kenapa Pak X tidak pernah kebagian"
        # berhak dijawab di sini, bukan disuruh menebak.
        if data.get("dikecualikan_c20"):
            k = data["dikecualikan_c20"]
            b.append(f"\nC20: {len(k)} dosen berstatus tugas belajar tidak ikut "
                     "dipertimbangkan sebagai penguji.")
            b += T.baris(k, batas=15)
        b.append("\nTinjau dulu, lalu setujui sebelum diblast ke dosen.")
        return "\n".join(b)


def _laporan_beban_nol(s, p: Periode, beban: dict) -> list[str]:
    """Rule C8. Returns the lines to append, or nothing when everyone has work."""
    from sqlalchemy import func as F_
    kosong = []
    for d in s.scalars(select(Dosen).where(Dosen.aktif.is_(True))
                       .order_by(Dosen.urutan.is_(None), Dosen.urutan, Dosen.kode)):
        if beban.get(d.kode):
            continue
        # C20. Dosen tugas belajar memang berbeban nol, dan itu yang diharapkan, bukan
        # keganjilan yang perlu dicek. Melaporkan 27 nama yang jawabannya sudah kita
        # tahu membuat admin membaca daftar palsu lalu berhenti membaca sisanya, dan
        # sisanya justru yang berisi masalah data sungguhan.
        if not boleh_menguji(d):
            continue
        n_pemb = s.scalar(select(F_.count()).select_from(Mahasiswa).where(
            Mahasiswa.periode_id == p.id,
            (Mahasiswa.pemb1 == d.kode) | (Mahasiswa.pemb2 == d.kode))) or 0
        n_calon = s.scalar(select(F_.count()).select_from(CalonPenguji)
                           .join(Mahasiswa, CalonPenguji.mahasiswa_id == Mahasiswa.id)
                           .where(Mahasiswa.periode_id == p.id,
                                  CalonPenguji.dosen_kode == d.kode)) or 0
        if not n_pemb and not n_calon:
            sebab = "tidak tercatat sebagai pembimbing maupun calon penguji siapa pun"
        else:
            sebab = (f"tercatat sebagai pembimbing {n_pemb} mahasiswa dan calon "
                     f"penguji {n_calon} mahasiswa, tapi solver tidak memilihnya")
        st = d.status_kepegawaian or "status belum tercatat"
        kosong.append(f"{d.kode} {d.nama} [{st}]: {sebab}")

    if not kosong:
        return []
    return ["", f"C8: {len(kosong)} dosen tidak membimbing dan tidak menguji sama "
                "sekali. Mohon dicek statusnya."] + T.baris(kosong, batas=15)


if __name__ == "__main__":
    # Runs against a throwaway database. It used to call jadwalkan() on the real one,
    # which is how the self-tests destroyed live data twice before.
    from .db import init_db, pakai_db_uji
    from .models import (CalonPenguji, Ketersediaan, Peran, Respons, Ruang,
                         SumberKetersediaan)

    print(f"basis data uji: {pakai_db_uji('penjadwalan')}")
    init_db()

    KODE = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
    with SessionLocal() as s:
        for k in KODE:
            s.add(Dosen(kode=k, nama=f"Dosen {k}", aktif=True, jfa="Lektor"))
        s.add_all([Ruang(nama="R1", aktif=True), Ruang(nama="R2", aktif=True)])
        p = Periode(nama="Uji", tanggal_mulai=date(2026, 8, 3),
                    tanggal_selesai=date(2026, 8, 7))
        s.add(p)
        s.commit()
        pid = p.id
        for i in range(1, 7):
            m = Mahasiswa(periode_id=pid, nim=f"130122000{i}", nama=f"Mahasiswa {i}",
                          pemb1=KODE[i % 6], pemb2=KODE[(i + 1) % 6],
                          layak_dijadwalkan=True)
            s.add(m)
            s.commit()
            for u, k in enumerate([KODE[(i + 2) % 6], KODE[(i + 3) % 6],
                                   KODE[(i + 4) % 6]]):
                s.add(CalonPenguji(mahasiswa_id=m.id, dosen_kode=k, urutan=u))
        s.commit()

    assert "6 sidang" in jadwalkan(aktor="uji")

    # Everything accepted, then one lecturer objects. This is the shape the admin hit:
    # asking to send only to the lecturers with a problem, and being told it cannot.
    with SessionLocal() as s:
        js = s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)).all()
        for j in js:
            j.status = StatusJadwal.diterima
            s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode=j.penguji1,
                                peran=Peran.penguji1, respons=Respons.terima))
        js[0].status = StatusJadwal.dispute
        s.commit()

    # First re-solve: nothing about the world changed, so nothing should move.
    pesan = jadwalkan(aktor="uji")
    assert "tidak dikirimi ulang" in pesan, pesan
    with SessionLocal() as s:
        baru = s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)).all()
        assert len(baru) == 6, len(baru)
        # Five accepted keep their acceptance, and the disputed one stays disputed
        # rather than quietly dropping back to draft with the objection lost.
        assert len([j for j in baru if j.status == StatusJadwal.diterima]) == 5, \
            [j.status for j in baru]
        assert len([j for j in baru if j.status == StatusJadwal.dispute]) == 1, \
            [j.status for j in baru]
        jawab = s.scalars(select(ResponsJadwal)).all()
        assert len(jawab) == 6, len(jawab)
        # And nothing is marked as changed, because nothing changed. A mark that fires
        # on an unchanged sitting is worse than no mark: with hundreds of sittings it
        # buries the handful that really moved.
        assert all(j.sebelumnya is None for j in baru), \
            [j.sebelumnya for j in baru if j.sebelumnya]
    print("OK, susun ulang tanpa perubahan mempertahankan 6 sidang dan tidak menandai apa pun")

    # Second re-solve, now the objection actually closes a slot. This is what the
    # lecturer bot records when a lecturer explains their kendala.
    with SessionLocal() as s:
        j0 = s.scalar(select(Jadwal).where(Jadwal.periode_id == pid,
                                           Jadwal.status == StatusJadwal.dispute))
        for kode in (j0.penguji1, j0.penguji2):
            s.add(Ketersediaan(periode_id=pid, dosen_kode=kode, tanggal=j0.tanggal,
                               sesi=j0.sesi, bisa=False,
                               sumber=SumberKetersediaan.telegram,
                               dikonfirmasi_at=datetime.now()))
        s.commit()
        asal = (j0.tanggal, j0.sesi)

    pesan = jadwalkan(aktor="uji")
    # TANYA-21: yang berpindah harus DISEBUT, bukan cuma dihitung. Baris inilah yang
    # dipakai admin untuk mengurus ruangan, konsumsi, dan honorarium.
    assert "BERUBAH dari yang sudah terkirim" in pesan, pesan
    with SessionLocal() as s:
        pindah = [j for j in s.scalars(select(Jadwal).where(
            Jadwal.periode_id == pid)) if j.sebelumnya]
        assert pindah, "sidang yang bergeser harus menyimpan asalnya"
        assert set(pindah[0].sebelumnya) >= {"tanggal", "sesi", "ruang", "versi"}, \
            pindah[0].sebelumnya
        # Yang tadinya disanggah memang harus ikut pindah dari slot yang ditutup.
        assert not any((j.tanggal, j.sesi) == asal for j in pindah
                       if j.sebelumnya["tanggal"] == asal[0].isoformat()
                       and j.sebelumnya["sesi"] == asal[1]), "slot tertutup masih dipakai"
    print("OK, sidang yang berpindah ditandai beserta asalnya")

    # Without a dispute the old refusal must still hold, or an approved schedule could
    # be replaced by accident.
    with SessionLocal() as s:
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)):
            j.status = StatusJadwal.disetujui
        s.commit()
    assert "Penyusunan dibatalkan" in jadwalkan(aktor="uji")
    print("OK, tanpa dispute penyusunan ulang tetap ditolak")

    # C3, temuan audit 10 Agustus, dan kehilangan data terbesar yang ditemukan.
    # Satu keberatan membuka gerbang susun ulang, dan sidang FINAL ikut terseret:
    # mereka dulu tidak tersimpan, jadi kembali sebagai draft dengan jawaban dosennya
    # terhapus, tanpa penanda dan tanpa siapa pun diberi tahu. Berkas yang sudah
    # diunggah ke SIPETA jadi fiksi.
    with SessionLocal() as s:
        js = list(s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)))
        js[0].status = StatusJadwal.dispute            # pemicu gerbangnya
        for j in js[1:]:
            j.status = StatusJadwal.final              # sudah diekspor
            s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode=j.penguji1,
                                peran=Peran.penguji1, respons=Respons.terima))
        s.commit()
        n_final, nim_final = len(js) - 1, None

    pesan = jadwalkan(aktor="uji")
    assert "sudah berstatus final" in pesan, pesan
    with SessionLocal() as s:
        tetap = [j for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid))
                 if j.status is StatusJadwal.final]
        assert len(tetap) == n_final, \
            f"C3: sidang final turun jadi draft, sisa {len(tetap)} dari {n_final}"
        assert s.scalars(select(ResponsJadwal).where(
            ResponsJadwal.jadwal_id.in_([j.id for j in tetap]))).all(), \
            "C3: jawaban dosen pada sidang final terhapus"
    print("OK, susun ulang menolak menyeret sidang final yang sudah diekspor")

    # Dan dengan izin sadar, ia boleh jalan.
    pesan = jadwalkan(aktor="uji", lepas_final=True)
    assert "Penyusunan dibatalkan" not in pesan and "sudah berstatus final" not in pesan, \
        pesan
    print("OK, dan tetap bisa dijalankan bila admin memang menghendakinya")

    # C16. Dua bentuk permintaan sekaligus, plus tabrakan: mahasiswa 1 diminta 6 Agustus
    # lalu diralat ke 5 Agustus, dan mahasiswa 2 menunggu LoA sehingga jatuh di dua hari
    # kerja terakhir. Yang diuji bukan cuma "terpasang", tapi bahwa ralat yang lebih baru
    # mengalahkan permintaan lama tanpa ada yang perlu dihapus.
    with SessionLocal() as s:
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)):
            j.status = StatusJadwal.draft
        s.add_all([
            Permintaan(periode_id=pid, dosen_kode="AAA", nim="1301220001",
                       jenis=JenisPermintaan.plot_khusus,
                       teks_asli="tolong diplot 6 Agustus", tanggal=date(2026, 8, 6)),
            Permintaan(periode_id=pid, dosen_kode="AAA", nim="1301220001",
                       jenis=JenisPermintaan.plot_khusus,
                       teks_asli="ralat, 5 Agustus saja", tanggal=date(2026, 8, 5)),
            Permintaan(periode_id=pid, dosen_kode="BBB", nim="1301220002",
                       jenis=JenisPermintaan.tunggu_loa,
                       teks_asli="diplot akhir, masih menunggu LoA"),
        ])
        s.commit()

    assert "6 sidang" in jadwalkan(aktor="uji")
    with SessionLocal() as s:
        kapan = {m.nim: j.tanggal for m, j in s.execute(
            select(Mahasiswa, Jadwal).where(Mahasiswa.id == Jadwal.mahasiswa_id,
                                            Jadwal.periode_id == pid))}
        assert kapan["1301220001"] == date(2026, 8, 5), kapan["1301220001"]
        assert kapan["1301220002"] in (date(2026, 8, 6), date(2026, 8, 7)), \
            kapan["1301220002"]
    print("OK, permintaan khusus dipatuhi dan ralat terbaru yang menang")

    # C6 sampai ke kontrak solver. Yang diuji cuma sambungannya; pilihan pasangannya
    # sendiri diuji di solver, tempat aturannya berada.
    with SessionLocal() as s:
        from .models import Riwayat
        s.add(Riwayat(sumber="uji-lalu", nim="9001", kk="CITI",
                      penguji1="CCC", penguji2="DDD"))
        s.commit()
        d = bangun_input(s.get(Periode, pid), s)
        assert d["pasangan"].get("CCC|DDD") == 1, d["pasangan"]
    print("OK, riwayat pasangan C6 sampai ke kontrak solver")

    # TANYA-25 opsi 1. Satu permintaan khusus yang mustahil dipenuhi: seluruh jadwal
    # gagal, dan yang diuji adalah bot MENGUKUR sebabnya, bukan menebaknya.
    with SessionLocal() as s:
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)):
            j.status = StatusJadwal.draft
        s.execute(delete(Permintaan).where(Permintaan.periode_id == pid))
        # Satu ruang saja, jadi satu hari cuma memuat 4 sidang.
        s.get(Ruang, "R2").aktif = False
        # Enam mahasiswa dipatok ke tanggal yang sama: enam tidak muat di empat sesi,
        # tapi tanpa patokan itu seluruh periode masih lapang.
        for i in range(1, 7):
            s.add(Permintaan(periode_id=pid, dosen_kode="AAA", nim=f"130122000{i}",
                             jenis=JenisPermintaan.plot_khusus,
                             teks_asli="tolong tanggal 3", tanggal=date(2026, 8, 3)))
        s.commit()

    pesan = jadwalkan(aktor="uji", detik_maks=20)
    assert "tidak bisa disusun" in pesan, pesan
    assert "Tanpa 6 permintaan khusus" in pesan, pesan
    assert "saya tidak melakukannya tanpa diminta" in pesan, pesan
    with SessionLocal() as s:
        assert s.scalars(select(Jadwal).where(Jadwal.periode_id == pid)).all(), \
            "penyusunan yang gagal tidak boleh menghapus jadwal lama"
    print("OK, saat buntu bot mengukur apakah permintaan khusus penyebabnya")

    pesan = jadwalkan(aktor="uji", detik_maks=20, abaikan_permintaan=True)
    assert "6 sidang" in pesan, pesan
    print("OK, dan bisa menyusun tanpa permintaan khusus bila admin memintanya")

    # ---------------------------------------------------------------- C20
    # Dibuktikan pada basis data terpisah supaya jalan uji di atas tidak berubah
    # bentuknya. Yang diuji bukan "ada kolom status", melainkan empat hal yang
    # masing-masing gagal senyap kalau salah.
    print(f"\nbasis data uji C20: {pakai_db_uji('penjadwalan-c20')}")
    init_db()
    with SessionLocal() as s:
        # Ejaannya sengaja tidak rapi, persis seperti di berkas SDM: ada spasi di ujung,
        # ada yang huruf besar semua. Uji yang memakai ejaan rapi akan lulus terhadap
        # data yang tidak pernah ada.
        s.add_all([
            Dosen(kode="AKT", nama="Aktif", aktif=True, jfa="Lektor",
                  status_kepegawaian="Aktif"),
            Dosen(kode="IZN", nama="Izin belajar", aktif=True, jfa="Lektor",
                  status_kepegawaian="Aktif (ijin belajar)"),
            Dosen(kode="KSG", nama="Status kosong", aktif=True, jfa="Lektor",
                  status_kepegawaian=None),
            # Calon kedua yang sah. Tanpa dia, sesudah C20 memotong yang tugas belajar
            # tiap mahasiswa cuma punya SATU calon dan solver menolak dengan "butuh 2".
            # Ujinya lalu lulus karena alasan yang salah: tidak ada dosen tugas belajar
            # terjadwal semata-mata karena tidak ada jadwal sama sekali.
            Dosen(kode="AK2", nama="Aktif kedua", aktif=True, jfa="Lektor",
                  status_kepegawaian="Aktif "),
            Dosen(kode="TB1", nama="Tugas belajar 1", aktif=True, jfa="Lektor",
                  status_kepegawaian="Tugas Belajar "),
            Dosen(kode="TB2", nama="Tugas belajar 2", aktif=True, jfa="Lektor",
                  status_kepegawaian="tugas belajar"),
            Dosen(kode="TB3", nama="Tugas belajar 3", aktif=True, jfa="Lektor",
                  status_kepegawaian="TUGAS BELAJAR"),
        ])
        s.add_all([Ruang(nama="R1", aktif=True), Ruang(nama="R2", aktif=True)])
        p2 = Periode(nama="Uji C20", tanggal_mulai=date(2026, 8, 3),
                     tanggal_selesai=date(2026, 8, 7))
        s.add(p2)
        s.commit()
        pid2 = p2.id
        # Dua mahasiswa, dan calon pengujinya SENGAJA dosen tugas belajar. Kalau C20
        # cuma menyaring kolam tanpa memutus jalur calon, di sinilah ia akan bocor.
        for i in (1, 2):
            m = Mahasiswa(periode_id=pid2, nim=f"130123000{i}", nama=f"Mhs {i}",
                          pemb1="AKT", pemb2="IZN", layak_dijadwalkan=True)
            s.add(m)
            s.commit()
            for u, k in enumerate(["TB1", "TB2", "KSG", "AK2"]):
                s.add(CalonPenguji(mahasiswa_id=m.id, dosen_kode=k, urutan=u))
        s.commit()

        data = bangun_input(s.get(Periode, pid2), s)

    # Kolam TETAP berisi semuanya, supaya bentrok jam dan beban C7 tetap terhitung
    # untuk dosen tugas belajar yang menjadi pembimbing.
    assert set(data["dosen"]) == {"AKT", "IZN", "KSG", "AK2",
                                  "TB1", "TB2", "TB3"}, data["dosen"]
    assert set(data["dikecualikan_c20"]) == {"TB1", "TB2", "TB3"}, data["dikecualikan_c20"]
    # Yang dipotong kelayakan MENGUJI: ketiga ejaan tugas belajar hilang dari calon.
    for m in data["mahasiswa"]:
        assert m["calon_penguji"] == ["KSG", "AK2"], m
    print("OK, C20: tiga ejaan tugas belajar ketiganya keluar dari daftar calon penguji")
    print("OK, C20: izin belajar TETAP boleh menguji, status kosong diperlakukan aktif")
    print("OK, C20: kolam tetap utuh, jadi bentrok dan beban pembimbing tetap terhitung")

    pesan = jadwalkan(periode_id=pid2, aktor="uji", detik_maks=20)
    assert "C20: 3 dosen" in pesan, pesan
    with SessionLocal() as s:
        terpakai = set()
        for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == pid2)):
            terpakai |= {j.penguji1, j.penguji2}
    assert terpakai, "tidak ada jadwal sama sekali, uji ini jadi tidak membuktikan apa pun"
    bocor = terpakai & {"TB1", "TB2", "TB3"}
    assert not bocor, f"dosen tugas belajar terjadwal menguji: {sorted(bocor)}"
    print(f"OK, C20: {len(terpakai)} penguji dipakai, nol di antaranya tugas belajar")
    print("OK, C20 disebut di ringkasan penjadwalan, bukan menyusut diam-diam")
