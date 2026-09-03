"""
Stage 4: write the schedule back into the admin's Google Sheet (alur-jadwal.md section 7).

The sheet is her surface, not ours. She has worked in it for years, her clash-detection
formulas live there, and the whole point of this system is that she keeps working the
way she already does. So three rules govern this file.

Only data cells are written (W-03). Never a formula, never formatting. Values go in as
RAW so a room name or a code starting with "+" or "=" is not reinterpreted as a formula.

The layout follows publish-s1if exactly, including its two unnamed columns that hold
day-of-month and session number, and including the "Tanggal Sidang" column which is a
formula in her file and is therefore left empty for her formula to fill.

Writing is not approving. Everything lands as draft. Nothing reaches a lecturer until
the admin approves (W-07, P-04), and approval is a separate, deliberate act.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from sqlalchemy import delete, select

from . import sheet_format as F
from .periode import sheet_aktif
from .db import SessionLocal
from .models import (AuditLog, Dosen, Jadwal, Ketersediaan, Mahasiswa, Periode,
                     ResponsJadwal, Peran, Sesi, StatusJadwal, StatusPeriode)

# Status is carried across from DATA DOSEN so a zero row can be read without opening
# another tab: "Total 0" alone does not say whether that is a problem or expected.
TAB_DISTRIBUSI_HEADER = ["Kode Dosen", "Nama", "KK", "Pemb", "Penguji", "Total",
                         "Status"]


def _jam(sesi_map: dict[int, tuple], nomor: int) -> str:
    a, b = sesi_map.get(nomor, (None, None))
    return f"{a:%H.%M} - {b:%H.%M}" if a else ""


def tulis(sheet_id: str | None = None, aktor: str = "admin") -> str:
    """Write the current schedule plus the workload sheet. Returns the admin message."""
    sid = sheet_aktif(sheet_id)
    if not sid:
        return "Belum ada Google Sheet yang ditentukan."

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode. Impor datanya dulu."
        rows = s.execute(
            select(Jadwal, Mahasiswa)
            .join(Mahasiswa, Jadwal.mahasiswa_id == Mahasiswa.id)
            .where(Jadwal.periode_id == p.id)
            .order_by(Jadwal.tanggal, Jadwal.sesi, Jadwal.ruang)).all()
        if not rows:
            return "Jadwal belum disusun. Jalankan penyusunan jadwal dulu."

        sesi_map = {n: (a, b) for n, a, b in s.execute(
            select(Sesi.nomor, Sesi.mulai, Sesi.selesai))}
        nama_dosen = {k: n for k, n in s.execute(select(Dosen.kode, Dosen.nama))}
        kk_dosen = {k: (v or "") for k, v in s.execute(select(Dosen.kode, Dosen.kk))}

        isi, beban_pemb, beban_uji = [], defaultdict(int), defaultdict(int)
        for j, m in rows:
            isi.append([
                m.nim, m.nama, m.judul or "",
                m.pemb1 or "", m.pemb2 or "", j.penguji1, j.penguji2,
                j.tanggal.day, j.sesi,
                # Left blank until now because the source sheet computed this with a
                # formula from the two columns to the left. The restructured sheet has no
                # formula, so the column simply stayed empty and the one thing an admin
                # actually looks for was the one thing missing. Writing the date we
                # already know is both simpler and harder to break than depending on a
                # formula surviving the next restructure.
                j.tanggal.isoformat(),
                _jam(sesi_map, j.sesi), j.ruang, m.skema or "REGULER",
            ])
            for d in (m.pemb1, m.pemb2):
                if d:
                    beban_pemb[d] += 1
            beban_uji[j.penguji1] += 1
            beban_uji[j.penguji2] += 1

        # Every active lecturer, in the sheet's own row order, including the ones with
        # no load at all. Listing only those with load hid exactly the people rule C8
        # exists to surface, and the admin reads this tab line by line against DATA
        # DOSEN, so any other order makes her hunt for the row she wants.
        distribusi = []
        for d in s.scalars(select(Dosen).where(Dosen.aktif.is_(True))
                           .order_by(Dosen.urutan.is_(None), Dosen.urutan, Dosen.kode)):
            pb, pu = beban_pemb.get(d.kode, 0), beban_uji.get(d.kode, 0)
            distribusi.append([d.kode, d.nama, d.kk or "", pb, pu, pb + pu,
                               d.status_kepegawaian or ""])

        from .sheets import open_sheet, write_tab
        try:
            sh = open_sheet(sid)
            tab_jadwal = F.judul_tab_tulis(sh, F.AWALAN_PENJADWALAN, F.NAMA_PENJADWALAN)
            tab_dist = F.judul_tab_tulis(sh, F.AWALAN_DISTRIBUSI, F.NAMA_DISTRIBUSI)
            n1 = write_tab(sh, tab_jadwal, F.PUBLISH_HEADER, isi)
            n2 = write_tab(sh, tab_dist, TAB_DISTRIBUSI_HEADER, distribusi)
        except Exception as e:
            return f"Gagal menulis ke sheet: {e}"

        # Remember which sheet row each entry landed on, so a later edit by the admin
        # can be matched back to the entry instead of guessed at.
        naik = 0
        for i, (j, _m) in enumerate(rows, start=2):
            j.sheet_row = i
            # DISUSUN -> MENUNGGU_APPROVAL (alur-jadwal.md section 11). Writing to the
            # sheet is what puts a sitting in front of the admin, so this is where the
            # transition belongs. Anything already past this point keeps its state: a
            # rewrite must not drag an approved sitting backwards.
            if j.status == StatusJadwal.draft:
                j.status = StatusJadwal.menunggu_approval
                naik += 1
        s.add(AuditLog(aktor=aktor, aksi="tulis_sheet", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"baris_jadwal": n1, "baris_distribusi": n2,
                               "jadi_menunggu_approval": naik}))
        s.commit()

    return (f"Jadwal ditulis ke Google Sheet.\n"
            f"- tab {tab_jadwal}: {n1} baris\n"
            f"- tab {tab_dist}: {n2} dosen\n"
            f"Kolom rumus tidak disentuh. Belum ada dosen yang dihubungi.\n\n"
            f"{naik} sidang sekarang menunggu persetujuan Bapak/Ibu. Silakan ditinjau "
            f"di sheet, boleh juga diubah langsung di sana, lalu setujui kalau sudah "
            f"benar.")


# Empat kolom terakhir dipasang atas permintaan Iqbal, 6 Agustus: admin perlu melihat
# BERDAMPINGAN apa yang dosen tulis dan apa yang bot simpulkan darinya. Selama ini
# simpulan bot hanya terlihat di chat, jadi ketika ia salah membaca, tidak ada tempat
# untuk membandingkannya dengan kalimat aslinya.
#
# Teks permintaan ditulis apa adanya, dan itu keputusan yang berbeda dari kolom "Tidak
# dapat hadir" di sebelahnya, yang alasannya sengaja TIDAK pernah ditulis. Bedanya nyata:
# alasan berhalangan memuat kehamilan, rawat inap, dan kematian keluarga, sementara
# permintaan penjadwalan memang kalimat yang dosennya tulis UNTUK dibaca admin.
# Sel KOSONG di kolom "Tidak dapat hadir" tidak bisa dibedakan artinya: bisa berarti
# "tidak ada halangan", bisa berarti "belum menjawab". Karena itu pembacanya melewati sel
# kosong, dan admin yang mengetik kosong untuk menyatakan bebas tidak menghasilkan apa
# pun. Jalan keluarnya bukan menebak arti sel kosong, melainkan memastikan sel itu tidak
# pernah kosong: baris yang belum terisi diberi ajakan, dan admin tinggal menimpanya.
#
# Kolom Status DIHITUNG bot dari isi kolom lain. Mengubahnya di sheet tidak berpengaruh
# apa-apa, dan itu ditulis di judulnya supaya tidak ada yang menyangka sudah mengubah
# sesuatu.
AJAKAN_ISI = 'belum menjawab — tulis "bebas" bila tidak ada halangan'

KETERSEDIAAN_HEADER = ["Kode Dosen", "Nama", "KK", "Status (dihitung bot)",
                       "Tidak dapat hadir", "Diisi",
                       "Minta di akhir periode", "Terbaca bot (akhir periode)",
                       "Permintaan khusus", "Terbaca bot (permintaan khusus)"]


def _ringkas_permintaan(prs: list, dijawab_kosong: bool = False) -> tuple[str, str]:
    """(kalimat asli, hasil bacaan bot) untuk satu jenis permintaan seorang dosen."""
    if not prs:
        # B3. Kolom kosong dulu berarti dua hal sekaligus: belum ditanya, dan menjawab
        # "tidak ada". Admin yang mengejar orang harus bisa membedakannya dari sheet
        # saja, karena sheet itu yang dia buka, bukan bot.
        return ("tidak ada", "dosen menjawab tidak ada") if dijawab_kosong else ("", "")
    # Satu kalimat bisa melahirkan banyak baris, satu per mahasiswa. Yang ditampilkan
    # kalimat aslinya sekali, lalu seluruh mahasiswa yang bot pahami dari situ.
    asli = " | ".join(dict.fromkeys(x.teks_asli for x in prs if x.teks_asli))
    nim = [x.nim for x in prs if x.nim]
    bagian = []
    if nim:
        bagian.append(f"{len(nim)} mahasiswa: " + ", ".join(nim[:8])
                      + (f", +{len(nim) - 8} lagi" if len(nim) > 8 else ""))
    tgl = sorted({x.tanggal for x in prs if x.tanggal})
    if tgl:
        bagian.append("tanggal " + ", ".join(f"{t:%d/%m}" for t in tgl))
    catatan = [x.catatan for x in prs if x.catatan]
    if catatan:
        bagian.append(catatan[0])
    if not bagian:
        bagian.append("BELUM TERBACA, mohon diperiksa admin")
    return asli[:400], "; ".join(bagian)[:300]


def tulis_ketersediaan(sheet_id: str | None = None, aktor: str = "admin") -> str:
    """Write what the lecturers answered, one row per active lecturer.

    Separate from `tulis` on purpose: that one refuses to run before a schedule
    exists, and this is needed precisely then. Chasing the lecturers who have not
    replied is the admin's real work, and it cannot be done through a chat summary at
    a time when there are 183 of them.

    The parsed dates are written; the original sentence is not. Those sentences carry
    pregnancies, hospital appointments and family funerals, which the corpus made very
    clear. A spreadsheet is permanent and shared with colleagues, so publishing the
    reason to it would be a worse disclosure than any model call. The reason stays in
    the database, reachable only when someone deliberately looks one answer up.
    """
    sid = sheet_aktif(sheet_id)
    if not sid:
        return "Belum ada Google Sheet yang ditentukan."

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode. Impor datanya dulu."

        per_dosen: dict[str, list] = defaultdict(list)
        diisi: dict[str, object] = {}
        for k in s.scalars(select(Ketersediaan).where(
                Ketersediaan.periode_id == p.id,
                Ketersediaan.dikonfirmasi_at.is_not(None))):
            if not k.bisa:
                per_dosen[k.dosen_kode].append((k.tanggal, k.sesi))
            diisi[k.dosen_kode] = k.dikonfirmasi_at

        # "bebas" leaves no rows at all, so without this the lecturer who answered
        # "available any time" and the one who never replied look identical.
        #
        # Disaring per periode sejak B1, lewat `jawaban`. Sebelumnya tidak, jadi sheet
        # periode baru akan menulis "bisa kapan saja" untuk orang yang mengatakannya
        # semester lalu dan belum menjawab apa pun sekarang.
        from .jawaban import kosong as _kosong
        from .models import JenisPermintaan
        bebas = _kosong(s, p)
        tanpa_loa = _kosong(s, p, JenisPermintaan.tunggu_loa)
        tanpa_khusus = _kosong(s, p, JenisPermintaan.plot_khusus)

        from .models import JenisPermintaan, Permintaan, StatusPermintaan
        minta: dict[str, dict[JenisPermintaan, list]] = defaultdict(
            lambda: defaultdict(list))
        for pr in s.scalars(select(Permintaan).where(
                Permintaan.periode_id == p.id,
                Permintaan.status != StatusPermintaan.ditolak).order_by(Permintaan.id)):
            minta[pr.dosen_kode][pr.jenis].append(pr)

        isi = []
        for d in s.scalars(select(Dosen).where(Dosen.aktif.is_(True))
                           .order_by(Dosen.kode)):
            if d.kode in per_dosen:
                status, waktu = "sudah menjawab", diisi.get(d.kode)
            elif d.kode in bebas:
                status, waktu = "bisa kapan saja", bebas[d.kode]
            elif d.telegram_id is None:
                status, waktu = "belum terhubung ke bot", None
            else:
                status, waktu = "belum menjawab", None
            loa_asli, loa_baca = _ringkas_permintaan(
                minta[d.kode].get(JenisPermintaan.tunggu_loa, []),
                d.kode in tanpa_loa)
            khs_asli, khs_baca = _ringkas_permintaan(
                minta[d.kode].get(JenisPermintaan.plot_khusus, []),
                d.kode in tanpa_khusus)
            blokir = _ringkas_blokir(per_dosen.get(d.kode, []))
            if not blokir and d.kode not in bebas:
                blokir = AJAKAN_ISI
            isi.append([d.kode, d.nama, d.kk or "", status,
                        blokir,
                        waktu.strftime("%d/%m/%Y %H:%M") if waktu else "",
                        loa_asli, loa_baca, khs_asli, khs_baca])

        # A footer stamp, so the sheet itself says how fresh it is. The admin will not
        # think to ask a bot whether what she is reading is current, and a stale tab
        # that looks current is worse than no tab. Only on tabs we own: publish-s1if
        # holds her formulas and gets nothing appended to it.
        catatan = [[], [f"Ditulis bot SiTa {datetime.now():%d/%m/%Y %H:%M}. "
                        "Jawaban yang masuk setelah waktu ini belum terlihat di sini."]]

        from .sheets import open_sheet, write_tab
        try:
            sh = open_sheet(sid)
            tab = F.judul_tab_tulis(sh, F.AWALAN_KETERSEDIAAN, F.NAMA_KETERSEDIAAN)
            write_tab(sh, tab, KETERSEDIAAN_HEADER, isi + catatan)
            n = len(isi)
        except Exception as e:
            return f"Gagal menulis ke sheet: {e}"

        s.add(AuditLog(aktor=aktor, aksi="tulis_ketersediaan", entitas="periode",
                       entitas_id=str(p.id), detail={"baris": n}))
        s.commit()

    n_jawab = sum(1 for r in isi if r[3] in ("sudah menjawab", "bisa kapan saja"))
    n_belum = sum(1 for r in isi if r[3] == "belum menjawab")
    n_lepas = sum(1 for r in isi if r[3] == "belum terhubung ke bot")
    return (f"Ketersediaan ditulis ke tab {tab}: {n} dosen.\n"
            f"- {n_jawab} sudah menjawab\n"
            f"- {n_belum} belum menjawab, tapi sudah terhubung jadi bisa diingatkan\n"
            f"- {n_lepas} belum menghubungkan akun, hanya admin yang dapat menjangkau\n\n"
            "Yang ditulis adalah tanggalnya saja. Alasan yang disampaikan dosen tidak "
            "ikut ditulis ke sheet, karena isinya sering hal pribadi.")


def _ringkas_blokir(entri: list) -> str:
    """One cell per lecturer: "3/8 penuh; 4/8 sesi 1,2". Numeric dates read better in
    a spreadsheet column than "Senin, 4 Agustus 2026", and sort naturally."""
    per_tgl: dict = defaultdict(list)
    for tgl, sesi in entri:
        per_tgl[tgl].append(sesi)
    b = []
    for tgl in sorted(per_tgl):
        sesi = per_tgl[tgl]
        tanda = "penuh" if None in sesi else \
            "sesi " + ",".join(str(x) for x in sorted(s for s in sesi if s))
        b.append(f"{tgl.day}/{tgl.month} {tanda}")
    return "; ".join(b)


def setujui(aktor: str = "admin") -> str:
    """MENUNGGU_APPROVAL -> DISETUJUI. Still sends nothing: blasting is stage 5."""
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        rows = s.scalars(select(Jadwal).where(Jadwal.periode_id == p.id)).all()
        if not rows:
            return "Belum ada jadwal untuk disetujui."

        # Only what is actually awaiting approval. Naming the two other cases apart
        # matters: a draft has not been written to the sheet yet, so approving it would
        # approve something the admin has never seen.
        siap = [j for j in rows if j.status == StatusJadwal.menunggu_approval]
        masih_draft = [j for j in rows if j.status == StatusJadwal.draft]
        sudah = [j for j in rows if j.status not in
                 (StatusJadwal.draft, StatusJadwal.menunggu_approval)]
        if not siap and masih_draft:
            return (f"{len(masih_draft)} sidang masih draft dan belum pernah ditulis ke "
                    "sheet, jadi belum ada yang bisa Bapak/Ibu tinjau. Tulis jadwalnya "
                    "ke sheet lebih dulu.")
        if not siap:
            return (f"Tidak ada sidang yang menunggu persetujuan. "
                    f"{len(sudah)} sidang sudah berstatus '{sudah[0].status.value}'.")

        mhs = {m.id: m for m in s.scalars(
            select(Mahasiswa).where(Mahasiswa.periode_id == p.id))}
        # Rebuild the matrix from scratch: an edit between write and approval can have
        # changed who the examiners are, and a stale row would ask the wrong lecturer.
        s.execute(delete(ResponsJadwal).where(
            ResponsJadwal.jadwal_id.in_([j.id for j in siap])))
        rows = siap
        for j in rows:
            j.status = StatusJadwal.disetujui
            m = mhs.get(j.mahasiswa_id)
            # Build the Accept/Dispute matrix now, one row per lecturer per role, so
            # "who has not replied" is answerable the moment the blast goes out.
            peran = [(m.pemb1, Peran.pemb1), (m.pemb2, Peran.pemb2),
                     (j.penguji1, Peran.penguji1), (j.penguji2, Peran.penguji2)]
            for kode, r in peran:
                if kode:
                    s.add(ResponsJadwal(jadwal_id=j.id, dosen_kode=kode, peran=r))
        p.status = StatusPeriode.disetujui
        s.add(AuditLog(aktor=aktor, aksi="setujui", entitas="periode",
                       entitas_id=str(p.id), detail={"sidang": len(rows)}))
        s.commit()
        n_dosen = len({x for j in rows for x in (j.penguji1, j.penguji2)})

    return (f"{len(rows)} sidang disetujui.\n"
            f"Matriks konfirmasi disiapkan untuk {n_dosen} dosen penguji ditambah "
            f"para pembimbing.\n\n"
            f"Belum ada pesan yang dikirim. Persetujuan hanya membuka gerbangnya; "
            f"pengiriman ke dosen adalah tindakan terpisah, supaya menyetujui dan "
            f"menghubungi ratusan orang tidak pernah terjadi dalam satu ketukan.\n"
            f"Ketik \"blast jadwal ke dosen\" bila sudah siap.")


def batalkan(konfirmasi: bool = False, aktor: str = "admin",
             lepas_final: bool = False) -> str:
    """Throw away the schedule so the period can be imported or solved again.

    This exists because two refusals already told the admin to do it. The importer
    will not overwrite a schedule that is past draft, and opening collection again is
    refused for the same reason. Both were correct, and both named an action that did
    not exist, which left the admin with a schedule they could neither replace nor
    remove.

    Nothing happens without `konfirmasi=True`. The first call reports what would be
    lost, because the caller here is a model reading an instruction in Indonesian, and
    "impor ulang" must not be able to delete thirteen sittings on its own.
    """
    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode."
        rows = s.scalars(select(Jadwal).where(Jadwal.periode_id == p.id)).all()
        if not rows:
            return "Belum ada jadwal untuk dibatalkan."

        per_status: dict[str, int] = {}
        for j in rows:
            per_status[j.status.value] = per_status.get(j.status.value, 0) + 1
        rincian = ", ".join(f"{n} {st}" for st, n in sorted(per_status.items()))
        sudah_dikirim = sum(n for st, n in per_status.items()
                            if st in ("diblast", "diterima", "dispute", "final"))

        # Sidang berstatus `final` sudah masuk berkas SIPETA, dan berkas itu diunggah
        # manusia ke tempat yang tidak bisa kami lihat maupun tarik kembali. Menghapusnya
        # di sini membuat basis data dan SIPETA menyimpan dua kebenaran berbeda, dan
        # tidak ada satu pun tanda bahwa itu terjadi.
        #
        # Ini penolakan, bukan pertanyaan. 6 Agustus, atas kalimat "susun ulang jadwal",
        # bot memanggil alat ini dan menghapus 13 sidang, 12 di antaranya sudah final dan
        # sudah diekspor dua kali. Konfirmasi biasa tidak cukup: modelnya memang sedang
        # yakin, dan yakin itu yang berbahaya.
        n_final = per_status.get("final", 0)
        if n_final and not lepas_final:
            return (f"Dibatalkan, tidak ada yang dihapus. {n_final} dari {len(rows)} "
                    "sidang berstatus FINAL, artinya sudah masuk berkas SIPETA.\n\n"
                    "Berkas itu sudah keluar dari sistem ini dan mungkin sudah diunggah. "
                    "Menghapus jadwalnya di sini membuat isi SIPETA dan isi sistem "
                    "berbeda, tanpa ada yang tahu yang mana yang benar.\n\n"
                    "Bila memang satu sidang perlu berubah, ubah sidang itu saja: "
                    "ganti pengujinya, atau tandai mahasiswanya mundur. Membatalkan "
                    "seluruh jadwal untuk satu kendala membuang persetujuan semua orang "
                    "yang tidak bermasalah.\n\n"
                    "Bila seluruh periode memang harus disusun dari nol, itu keputusan "
                    "yang perlu Ibu sampaikan tegas, dan saya akan meminta konfirmasi "
                    "sekali lagi.")

        if not konfirmasi:
            b = [f"Akan dibatalkan: {len(rows)} sidang periode {p.nama} ({rincian}).",
                 "", "Ketersediaan dosen dan data mahasiswa TIDAK dihapus, hanya "
                 "hasil penjadwalannya.", ""]
            if sudah_dikirim:
                b += [f"PERHATIAN: {sudah_dikirim} sidang sudah dikirim ke dosen. "
                      "Dosen yang sudah menerima jadwalnya tidak akan tahu jadwal itu "
                      "dibatalkan kecuali dikabari lagi.", ""]
            b.append("Jalankan lagi dengan konfirmasi bila memang hendak dibatalkan.")
            return "\n".join(b)

        n = len(rows)
        s.execute(delete(ResponsJadwal).where(ResponsJadwal.jadwal_id.in_(
            [j.id for j in rows])))
        s.execute(delete(Jadwal).where(Jadwal.periode_id == p.id))
        p.status = StatusPeriode.kumpul_ketersediaan
        s.add(AuditLog(aktor=aktor, aksi="batalkan_jadwal", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"sidang": n, "rincian": rincian}))
        s.commit()

    return (f"{n} sidang dibatalkan dan dihapus.\n"
            f"Periode {p.nama} kembali ke tahap pengumpulan ketersediaan.\n\n"
            "Ketersediaan dosen tetap tersimpan, jadi jadwal dapat langsung disusun "
            "ulang. Impor ulang sheet juga sudah tidak terhalang."
            + (f"\n\nIngat: {sudah_dikirim} sidang sudah pernah dikirim ke dosen."
               if sudah_dikirim else ""))


if __name__ == "__main__":
    print(tulis(aktor="cli"))
    print()
    print(setujui(aktor="cli"))
    print()
    print(batalkan(aktor="cli"))          # dry run: must not delete anything
