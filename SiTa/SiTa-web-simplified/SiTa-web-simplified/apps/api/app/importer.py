"""
Stage 1: import and validate (alur-jadwal.md section 4, SPEC D-01 to D-08).

Three rules shape everything here.

A bad row is never silently dropped. It is stored with `layak_dijadwalkan = False` and a
reason, because the admin can only fix what she can see.

Validation runs before the solver, not after. In the real test one row with the same
person as both supervisors made the entire instance INFEASIBLE in 0.6 seconds with no
indication of which row caused it. Everything catchable is caught here instead.

Student rows are read BY POSITION, not by header name. The two cross-KK candidate
columns share one header text, so any dict keyed by header silently drops one of them.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

# Paket solver ada di apps/solver, di luar paket ini. Sama seperti `penjadwalan.py`.
# Jalurnya dipasang di sini, sekali; yang mengimpor OR-Tools tetap `_p1_boleh`, di dalam
# fungsi, supaya mengimpor importir tidak ikut menarik solver.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solver"))

from sqlalchemy import delete, select  # noqa: E402

from . import riwayat as R
from . import sheet_format as F
from . import teks as T
from .db import SessionLocal
from .models import (AuditLog, CalonPenguji, Dosen, Jadwal, Mahasiswa, Periode, Riwayat,
                     ResponsJadwal, Ruang, StatusJadwal, Undangan)

KODE_RE = re.compile(r"^[A-Z]{3}$")

# Text seen in candidate-examiner cells that is a student status, not a lecturer.
STATUS_TEKS = ("pengganti sidang", "sks kurang", "sudah sidang", "belum sidang",
               "// tidak daftar", "tidak daftar")

# Of those, the ones that mean this student will not sit at all this period. Kept
# separate from STATUS_TEKS because that tuple answers "is this a status rather than a
# lecturer code", which is a different question from "should this row be scheduled".
# "sks kurang" is deliberately absent: nobody has said whether those students sit.
TIDAK_SIDANG = ("pengganti sidang", "sudah sidang", "// tidak daftar", "tidak daftar")

# Excel error values. In the real sheet #N/A fills both candidate columns for 194
# students: one broken lookup formula, not 194 separate mistakes. Counting them as a
# group is the difference between a report the admin can act on and 194 noise lines.
EXCEL_ERROR = ("#N/A", "#REF!", "#VALUE!", "#NAME?", "#DIV/0!", "#NULL!", "#NUM!")


def _p1_boleh(jfa: str | None) -> bool:
    """Boleh jadi Penguji 1 menurut C3, yaitu minimal Asisten Ahli.

    Peringkatnya diambil dari solver, TIDAK disalin ke sini. Kalau suatu saat fakultas
    mengubah batasnya, satu tabel yang berubah dan importir ikut sendiri; dua salinan
    akan berbeda diam-diam, dan gejalanya berupa baris yang lolos impor lalu ditolak
    solver, yaitu persis kebingungan yang pemeriksaan ini ada untuk mencegahnya.

    JFA yang tidak dikenal atau belum tercatat dianggap TIDAK boleh, mengikuti solver:
    tidak tahu bukan berarti memenuhi syarat.
    """
    # Impornya di dalam fungsi, mengikuti `pengganti.py` dan `blast.py`, supaya
    # mengimpor importir tidak ikut menarik OR-Tools. Pemanggilan kedua dan seterusnya
    # cuma pencarian di `sys.modules`, jadi murah walau dipanggil ribuan kali.
    from penjadwal.solver import JFA_URUT
    return JFA_URUT.get((jfa or "").strip().lower(), -1) >= JFA_URUT["asisten ahli"]


@dataclass
class Ringkasan:
    dosen_masuk: int = 0
    dosen_tanpa_jfa: list[str] = field(default_factory=list)
    dosen_tanpa_kontak: list[str] = field(default_factory=list)
    ruang_masuk: int = 0
    ruang_duplikat: list[str] = field(default_factory=list)
    ruang_dinonaktifkan: list[str] = field(default_factory=list)
    baris_ganda: list[str] = field(default_factory=list)
    dosen_dinonaktifkan: list[str] = field(default_factory=list)
    mahasiswa_masuk: int = 0
    mahasiswa_ditolak: list[tuple[str, str]] = field(default_factory=list)
    peringatan: list[str] = field(default_factory=list)
    # NIMs whose candidate cells hold an Excel error. Grouped because they share one
    # cause, a broken formula in the source sheet.
    rumus_error: list[str] = field(default_factory=list)
    # True when the import refused outright. Nothing was written, so no count in this
    # object means anything and the report must not print any.
    ditolak: bool = False

    def pesan(self) -> str:
        """The message the bot sends back to the admin (MESSAGE_CORPUS 5.1)."""
        if self.ditolak:
            # No counts, no "data received". The report used to open with "Data
            # diterima" and its tallies, then say "Impor dibatalkan" underneath, which
            # reads as a contradiction and leaves the admin unsure what actually landed.
            return "\n".join(self.peringatan)
        b = ["Data diterima.",
             f"- {self.dosen_masuk} dosen",
             f"- {self.ruang_masuk} ruang",
             f"- {self.mahasiswa_masuk} mahasiswa siap dijadwalkan"]
        # Since C2 fills empty candidate columns from history, a broken formula no longer
        # rejects anybody, and the report must stop saying it does. It used to open with
        # "PENYEBAB TERBESAR: 193 mahasiswa" and then announce 26 rejected rows "of which
        # 193 from the formula error", which is arithmetic nobody can follow. The formula
        # is still worth fixing, and that is what it now says.
        ditolak_nim = {n for n, _ in self.mahasiswa_ditolak}
        if self.rumus_error:
            tertolong = [n for n in self.rumus_error if n not in ditolak_nim]
            b.append(f"\n{len(self.rumus_error)} mahasiswa punya sel calon penguji "
                     "berisi error rumus (#N/A) di sheet sumber. Ini satu rumus lookup "
                     "yang rusak, bukan kesalahan isian satu per satu.")
            if tertolong:
                b.append(f"{len(tertolong)} di antaranya tetap bisa dijadwalkan karena "
                         "calon pengujinya diambil dari riwayat plotting (aturan C2). "
                         "Rumusnya tetap perlu diperbaiki: calon yang dipilih KK sendiri "
                         "lebih tepat daripada cadangan yang sistem tebak dari riwayat.")
        if self.mahasiswa_ditolak:
            dari_rumus = len([n for n in ditolak_nim if n in self.rumus_error])
            b.append(f"\n{len(self.mahasiswa_ditolak)} baris ditolak"
                     + (f" ({dari_rumus} di antaranya juga kena error rumus di atas)"
                        if dari_rumus else "") + ":")
            b += T.baris([f"{nim}: {alasan}"
                          for nim, alasan in self.mahasiswa_ditolak], batas=15)
        if self.baris_ganda:
            b.append(f"\n{len(self.baris_ganda)} baris NIM ganda dilewati "
                     f"(tidak masuk hitungan ditolak di atas):")
            b += T.baris(self.baris_ganda, batas=5)
        if self.dosen_tanpa_jfa:
            b.append(f"\n{len(self.dosen_tanpa_jfa)} dosen tanpa JFA. "
                     "Aturan Penguji 1 minimal Asisten Ahli tidak bisa dicek untuk mereka.")
        if self.dosen_tanpa_kontak:
            b.append(f"\n{len(self.dosen_tanpa_kontak)} dosen tanpa email: "
                     f"{T.daftar(self.dosen_tanpa_kontak, batas=8)}. "
                     "Mereka tidak bisa diverifikasi lewat OTP dan tidak bisa "
                     "dihubungi sama sekali, jadi ketersediaannya harus diisi admin.")
        if self.ruang_dinonaktifkan:
            b.append(f"\n{len(self.ruang_dinonaktifkan)} ruang tidak ada lagi di sheet, "
                     f"dinonaktifkan: {T.daftar(self.ruang_dinonaktifkan, batas=8)}")
        if self.dosen_dinonaktifkan:
            b.append(f"{len(self.dosen_dinonaktifkan)} dosen tidak ada lagi di sheet, "
                     f"dinonaktifkan: {T.daftar(self.dosen_dinonaktifkan, batas=8)}")
        if self.ruang_duplikat:
            b.append(f"\nRuang duplikat diabaikan: {', '.join(self.ruang_duplikat)}")
        if self.peringatan:
            b.append(f"\nPerlu diperiksa ({len(self.peringatan)}):")
            b += T.baris(self.peringatan)
        return "\n".join(b)


def impor(dosen_jfa: list[dict], dosen_kontak: list[dict], ruang_rows: list[list],
          mhs_header: list, mhs_rows: list[list], periode: Periode,
          aktor: str = "admin", sidik_sumber: str | None = None) -> Ringkasan:
    """Validate and store one period's input. Returns what to tell the admin."""
    r = Ringkasan()

    # Checked before a single row is written, and that position is the whole point.
    # This guard used to sit further down, after lecturers and rooms had already been
    # committed, so a refused import still deactivated lecturers missing from the sheet
    # and rewrote the room list. The admin was told "Impor dibatalkan" while half of it
    # had happened. A refusal has to refuse everything.
    #
    # A schedule past draft must never be wiped by an import: the admin may have
    # approved it and lecturers may already hold those slots.
    with SessionLocal() as s0:
        terkunci = [j for j in s0.scalars(select(Jadwal).where(
            Jadwal.periode_id == periode.id)) if j.status != StatusJadwal.draft]
        if terkunci:
            r.peringatan.append(
                f"Impor dibatalkan, tidak ada satu pun data yang diubah. Sudah ada "
                f"{len(terkunci)} sidang berstatus '{terkunci[0].status.value}', bukan "
                "draft lagi, dan impor ulang akan menghapusnya.\n\n"
                "Ada dua kemungkinan maksudnya, dan jalannya berbeda.\n\n"
                "Bila yang berubah adalah data sumber (mahasiswa, pembimbing, calon "
                "penguji, ruang), jadwalnya harus disusun ulang: batalkan jadwalnya "
                "lebih dulu, lalu impor lagi. Ketersediaan dosen tidak ikut terhapus.\n\n"
                "Bila yang diubah justru jadwalnya sendiri, misalnya memindahkan sidang "
                "atau menukar penguji di tab jadwal, impor sama sekali bukan alatnya. "
                "Impor tidak membaca tab jadwal. Pakai pembacaan jadwal dari sheet, "
                "yang akan memeriksa editan itu terhadap aturan sidang lebih dulu.")
            s0.add(AuditLog(aktor=aktor, aksi="impor_ditolak", entitas="periode",
                            entitas_id=str(periode.id),
                            detail={"sidang_terkunci": len(terkunci)}))
            s0.commit()
            r.ditolak = True
            return r

    # ---------------- lecturers: one tab now carries rank and email together
    # The master used to be split across two workbooks and the merge existed to make
    # both gaps visible. The admin merged them on 30 July, so the merge is gone and
    # `dosen_kontak` survives only as an optional second source for a sheet that still
    # keeps contacts apart, which is also where the phone numbers live.
    gabung: dict[str, dict] = {}
    for urut, row in enumerate(dosen_jfa, start=1):
        d = F.extract(row, F.DOSEN_JFA)
        kode = (d["kode"] or "").strip().upper()
        if KODE_RE.match(kode):
            gabung[kode] = {"nama": d["nama"], "kk": d["kk"], "prodi": d["prodi"],
                            "jfa": d["jfa"], "email": d.get("email"), "hp": None,
                            "status": d.get("status"),
                            # The sheet's own row order, carried through so the workload
                            # tab can be written back the way the admin reads it.
                            "urutan": urut}
    for row in dosen_kontak or []:
        d = F.extract(row, F.DOSEN_KONTAK)
        kode = (d["kode"] or "").strip().upper()
        if not KODE_RE.match(kode):
            continue
        e = gabung.setdefault(kode, {"nama": d["nama"], "kk": None, "prodi": None,
                                     "jfa": None, "email": None, "hp": None,
                                     "status": None, "urutan": None})
        e["email"] = e["email"] or d.get("email")
        e["hp"] = e["hp"] or d.get("hp") or d.get("hp2")
        e["nama"] = e["nama"] or d["nama"]

    with SessionLocal() as s:
        for kode, e in gabung.items():
            s.merge(Dosen(kode=kode, nama=e["nama"] or kode, email=e["email"],
                          hp=e["hp"], kk=e["kk"], prodi=e["prodi"],
                          jfa=e["jfa"] or None, aktif=True,
                          status_kepegawaian=e.get("status") or None,
                          urutan=e.get("urutan")))
            r.dosen_masuk += 1
            if not e["jfa"]:
                r.dosen_tanpa_jfa.append(kode)
            if not e["email"]:
                r.dosen_tanpa_kontak.append(kode)
        # Same reconciliation for lecturers. Someone removed from both source files
        # has left or is on leave, and must stop being schedulable.
        for x in s.scalars(select(Dosen).where(Dosen.kode.not_in(gabung.keys() or {""}))):
            if x.aktif:
                x.aktif = False
                r.dosen_dinonaktifkan.append(x.kode)
        s.commit()
        dikenal = {k for (k,) in s.execute(select(Dosen.kode).where(Dosen.aktif.is_(True)))}
        kk_dosen = {k: v for k, v in s.execute(select(Dosen.kode, Dosen.kk))}
        jfa_dosen = {k: v for k, v in s.execute(select(Dosen.kode, Dosen.jfa))}

        # ---------------- rooms: no header row, names in the first column.
        # 26 source rows but 25 distinct. Without dedupe the solver believes it has
        # capacity that does not exist.
        terlihat: set[str] = set()
        for row in ruang_rows:
            nama = str(row[0]).strip() if row and row[0] else ""
            if not nama:
                continue
            if nama in terlihat:
                r.ruang_duplikat.append(nama)
                continue
            terlihat.add(nama)
            s.merge(Ruang(nama=nama, aktif=True))
            r.ruang_masuk += 1
        s.commit()

        # Reconcile, do not just accumulate. A room deleted from the sheet must stop
        # being schedulable, otherwise the solver keeps filling a room that no longer
        # exists. Deactivated rather than deleted, because past schedules point at it.
        for x in s.scalars(select(Ruang).where(Ruang.nama.not_in(terlihat or {""}))):
            if x.aktif:
                x.aktif = False
                r.ruang_dinonaktifkan.append(x.nama)
        s.commit()

        # ---------------- students, read positionally
        idx = {f: next((i for i, h in enumerate(mhs_header)
                        if F.norm(h) in [F.norm(a) for a in al]), None)
               for f, al in F.MAHASISWA.items()}
        calon_cols = F.calon_columns(mhs_header)
        kol_capstone = F.kolom_capstone(mhs_header)
        kol_skema = F.kolom_skema(mhs_header)

        def get(row: list, fieldname: str) -> str | None:
            i = idx.get(fieldname)
            if i is None or i >= len(row) or row[i] in (None, ""):
                return None
            return str(row[i]).strip()

        # Re-importing replaces the period's students, and anything built on top of
        # them has to go first or the foreign keys refuse. Order matters here.
        ids = [i for (i,) in s.execute(
            select(Mahasiswa.id).where(Mahasiswa.periode_id == periode.id))]
        if ids:
            jadwal_ids = [i for (i,) in s.execute(
                select(Jadwal.id).where(Jadwal.periode_id == periode.id))]
            if jadwal_ids:
                s.execute(delete(Undangan).where(Undangan.jadwal_id.in_(jadwal_ids)))
                s.execute(delete(ResponsJadwal).where(ResponsJadwal.jadwal_id.in_(jadwal_ids)))
            s.execute(delete(Jadwal).where(Jadwal.periode_id == periode.id))
            s.execute(delete(CalonPenguji).where(CalonPenguji.mahasiswa_id.in_(ids)))
            s.execute(delete(Mahasiswa).where(Mahasiswa.periode_id == periode.id))
            # Everything still here is draft: anything past draft was refused at the top
            # of this function before a single row was touched.
            if jadwal_ids:
                r.peringatan.append(
                    f"{len(jadwal_ids)} sidang draft dari impor sebelumnya dihapus. "
                    "Susun ulang jadwalnya setelah data ini masuk.")
        s.commit()

        nim_terlihat: dict[str, int] = {}
        for n, row in enumerate(mhs_rows, start=2):  # row 1 is the header
            nim = get(row, "nim")
            if not nim:
                continue
            # The real sheet repeats some NIMs. Keep the first, report the rest.
            # Storing both would give one student two defences.
            if nim in nim_terlihat:
                # Counted as a warning, not a rejection. A duplicate row is never
                # stored (the unique key forbids it), so counting it as "rejected"
                # would make the import summary disagree with every later question
                # about how many students were rejected. Two numbers that should
                # match but do not is how an admin stops trusting the tool.
                r.baris_ganda.append(
                    f"baris {n}: NIM {nim} sudah ada di baris {nim_terlihat[nim]}")
                continue
            nim_terlihat[nim] = n

            alasan: list[str] = []
            kk = get(row, "kk")
            # A shifted row puts the prodi in the KK column and the boolean True in
            # Pemb 2. Reading it would schedule from garbage, so reject it outright.
            if kk and kk not in F.VALID_KK:
                alasan.append(f"kolom bergeser, KK terbaca '{kk}'")

            p1 = (get(row, "pemb1") or "").upper() or None
            p2 = (get(row, "pemb2") or "").upper() or None
            if p1 and not KODE_RE.match(p1):
                alasan.append(f"pembimbing 1 '{p1}' bukan kode dosen")
                p1 = None
            if p2 and not KODE_RE.match(p2):
                alasan.append(f"pembimbing 2 '{p2}' bukan kode dosen")
                p2 = None
            if not p1:
                alasan.append("pembimbing 1 kosong")
            elif p1 not in dikenal:
                alasan.append(f"kode pembimbing 1 '{p1}' tidak ada di master dosen")
                p1 = None
            if p2 and p2 not in dikenal:
                alasan.append(f"kode pembimbing 2 '{p2}' tidak ada di master dosen")
                p2 = None
            if p1 and p2 and p1 == p2:
                alasan.append(f"pembimbing 1 dan 2 orang yang sama ({p1})")

            pembimbing = {x for x in (p1, p2) if x}
            status_khusus = None
            calon: list[tuple[str, bool]] = []
            for i, kk_lain in calon_cols:
                if i >= len(row) or row[i] in (None, ""):
                    continue
                nilai = str(row[i]).strip()
                kode = nilai.upper()
                if kode in EXCEL_ERROR:
                    if nim not in r.rumus_error:
                        r.rumus_error.append(nim)
                    continue
                if nilai.lower() in STATUS_TEKS:
                    status_khusus = status_khusus or nilai
                    continue
                if not KODE_RE.match(kode):
                    r.peringatan.append(f"{nim}: '{nilai[:25]}' bukan kode dosen, diabaikan")
                    continue
                if kode not in dikenal:
                    r.peringatan.append(f"{nim}: calon penguji '{kode}' tidak ada di master")
                    continue
                if kode in pembimbing:
                    # C11: a supervisor never examines their own student.
                    r.peringatan.append(f"{nim}: {kode} pembimbing sendiri, dicoret dari calon")
                    continue
                if kode not in [c for c, _ in calon]:
                    calon.append((kode, kk_lain))

            if len(calon) < 2:
                # C2, the half that used to be missing. The sheet leaves these columns
                # empty for hundreds of students, and until TANYA-23 was answered every
                # one of them was rejected outright. Now the stand-ins come from who has
                # actually examined in this KK before.
                #
                # Reported as a warning even when it succeeds. A candidate the system
                # chose is not the same as a candidate the KK named, and the admin is
                # entitled to know which of the two she is looking at.
                sudah = pembimbing | {c for c, _ in calon}
                tambahan = R.cadangan(s, kk, kecuali=sudah, dikenal=dikenal,
                                      kecuali_periode=periode.id)
                for kode in tambahan[:4 - len(calon)]:
                    calon.append((kode, bool(kk) and kk_dosen.get(kode) != kk))
                if len(calon) >= 2:
                    r.peringatan.append(
                        f"{nim}: kolom calon penguji kosong, {len(tambahan)} cadangan "
                        f"diambil dari riwayat plotting ({', '.join(tambahan)}). "
                        "Aturan C2. Mohon dicek bila ada yang tidak sesuai")

            if len(calon) < 2:
                # Still short after the fallback, which means the history has nothing to
                # offer either. Say that, rather than "needs 2", so the admin is not sent
                # hunting for names the sheet was never going to have.
                alasan.append(
                    f"calon penguji sah cuma {len(calon)}, minimal butuh 2. "
                    "Riwayat plotting juga tidak punya cadangan untuk KK ini "
                    f"({kk or 'KK tidak terbaca'}), jadi barisnya ditolak")

            # C3, dan ini yang menghentikan seluruh impor 2526-1 sebelum ada pemeriksaan
            # ini. Penguji 1 wajib minimal Asisten Ahli. Selama sheet mengisi tiga sampai
            # enam calon, aturan itu hampir selalu terpenuhi kebetulan dan tidak pernah
            # perlu diperiksa di sini. Dengan DUA calon tidak ada kebetulan lagi: satu
            # kursi diisi NJAD dan satunya lagi harus menutupi, dan kalau dua-duanya NJAD
            # mahasiswanya mustahil.
            #
            # Terukur 15 Agustus lewat `scripts/ukur_struktur.py`: 17 dari 240 mahasiswa
            # 2526-1 kena, dan karena solver menolak SELURUH periode begitu satu mahasiswa
            # tidak layak, 223 lainnya ikut tidak terjadwal. Yang admin lihat cuma
            # TIDAK_LAYAK di tahap 4, jauh dari tempat kesalahannya.
            #
            # Diperiksa di sini supaya ketahuan di tahap 1, dengan alasan yang menyebut
            # apa yang harus dilakukan. Bukan aturan baru: solver sudah menolaknya sejak
            # dulu, cuma terlambat dan tanpa jalan keluar.
            layak_p1 = [c for c, _ in calon if _p1_boleh(jfa_dosen.get(c))]
            if len(calon) >= 2 and not layak_p1:
                # Cadangan riwayat dicoba dulu, persis seperti yang dilakukan waktu
                # calonnya kurang dari dua. Menolak baris yang sebenarnya bisa
                # diselamatkan riwayat itu menyuruh admin mencari nama yang sistem
                # sudah tahu.
                sudah = pembimbing | {c for c, _ in calon}
                for kode in R.cadangan(s, kk, kecuali=sudah, dikenal=dikenal,
                                       kecuali_periode=periode.id):
                    if _p1_boleh(jfa_dosen.get(kode)):
                        calon.append((kode, bool(kk) and kk_dosen.get(kode) != kk))
                        layak_p1 = [kode]
                        r.peringatan.append(
                            f"{nim}: tidak ada calon yang boleh jadi Penguji 1, "
                            f"{kode} ditambahkan dari riwayat plotting (aturan C3). "
                            "Mohon dicek bila tidak sesuai")
                        break

            if len(calon) >= 2 and not layak_p1:
                # Dipisah dua sebab karena jalan keluarnya berbeda. JFA yang belum
                # tercatat diperbaiki dengan melengkapi data dosen, dan itu permintaan ke
                # SDM yang sudah berjalan (TANYA-40). Semua calon NJAD diperbaiki dengan
                # menambah calon, dan itu pekerjaan KK.
                belum = sorted(c for c, _ in calon if not (jfa_dosen.get(c) or "").strip())
                sebab = (f"JFA {', '.join(belum)} belum tercatat" if belum
                         else "semuanya NJAD")
                alasan.append(
                    f"tidak ada calon penguji yang boleh jadi Penguji 1, {sebab}. "
                    "Aturan C3 menuntut minimal Asisten Ahli. Tambahkan satu calon "
                    "yang memenuhi syarat, atau lengkapi JFA-nya, lalu impor lagi")

            # TANYA-16, dijawab Bu Lathifah 4 Agustus (meet 27:49, 41:06): "kalau
            # ditandain pengganti sidang itu artinya dia gak sidang", memakai paper, HKI,
            # atau produk lain. Yang dijadwalkan hanya yang BUKAN pengganti sidang.
            #
            # Nilainya sudah lama disimpan di status_khusus tapi tidak pernah dipakai
            # untuk apa pun, jadi mereka tetap masuk jadwal: dosennya dikirimi undangan
            # dan ruangannya terpakai untuk sidang yang tidak akan terjadi. Di berkas
            # sungguhan ada 36 baris seperti ini di satu KK saja.
            #
            # Ditolak dengan alasan, bukan dilewati diam-diam, karena baris yang hilang
            # tanpa keterangan membuat admin mengira impornya rusak.
            if status_khusus and status_khusus.lower() in TIDAK_SIDANG:
                alasan.append(f"berstatus '{status_khusus}', tidak mengikuti sidang")

            mhs = Mahasiswa(
                periode_id=periode.id, nim=nim, nama=get(row, "nama") or nim,
                judul=get(row, "judul"), kk=kk, prodi=get(row, "prodi"),
                pemb1=p1, pemb2=p2, status_khusus=status_khusus, sheet_row=n,
                # Skema hanya diteruskan apa adanya ke ekspor SIPETA. Tidak dipakai
                # menjadwalkan apa pun, dan kolomnya boleh belum ada di sheet admin.
                skema=(str(row[kol_skema]).strip() or None
                       if kol_skema is not None and kol_skema < len(row)
                       and row[kol_skema] not in (None, "") else None),
                # C13. Any content in the Capstone column means two sessions; empty means a
                # normal defence. Found by substring because the real header is "Topik TA
                # Capstone/Wrap Entre", and read by presence because the real values are
                # free text like "WRAP Entrepreneurship (Topik: LivinHome)" that no list
                # of expected words would ever have matched. No column at all means
                # nobody is Capstone, which is the safe default: the other way round
                # gives every defence two sessions and halves the week's capacity.
                dua_sesi=bool(kol_capstone is not None
                              and kol_capstone < len(row)
                              and str(row[kol_capstone] or "").strip()),
                layak_dijadwalkan=not alasan,
                alasan_tidak_layak="; ".join(alasan) or None,
            )
            s.add(mhs)
            s.flush()
            for urut, (kode, kk_lain) in enumerate(calon, start=1):
                s.add(CalonPenguji(mahasiswa_id=mhs.id, dosen_kode=kode,
                                   urutan=urut, dari_kk_lain=kk_lain))
            if alasan:
                r.mahasiswa_ditolak.append((nim, "; ".join(alasan)))
            else:
                r.mahasiswa_masuk += 1

        s.add(AuditLog(aktor=aktor, aksi="impor", entitas="periode",
                       entitas_id=str(periode.id),
                       detail={"dosen": r.dosen_masuk, "ruang": r.ruang_masuk,
                               "mahasiswa": r.mahasiswa_masuk,
                               "ditolak": len(r.mahasiswa_ditolak),
                               "tanpa_jfa": len(r.dosen_tanpa_jfa),
                               # Recorded so a later check can tell the admin whether
                               # the sheet moved on since this import. Without it the
                               # two sides drift with nothing saying so.
                               "sidik": sidik_sumber}))
        s.commit()
    return r


def impor_dari_sheet(sheet_id: str, periode: Periode, aktor: str = "admin") -> Ringkasan:
    """Read the source tabs from a Google Sheet, then run the same validation.

    Tabs are located by prefix (see sheet_format.cari_tab), because their names carry
    the academic term and one spreadsheet holds one term.

    Student rows are fetched as raw values, not as records, because candidate columns
    are read by position.
    """
    from .sheets import open_sheet
    sh = open_sheet(sheet_id)

    ws = F.cari_tab(sh, F.AWALAN_MAHASISWA)
    nilai = ws.get_all_values()
    mhs_header = nilai[0] if nilai else []
    mhs_rows = nilai[1:] if len(nilai) > 1 else []

    ruang_rows = F.cari_tab(sh, F.AWALAN_RUANG).get_all_values()   # no header row
    jfa = F.cari_tab(sh, F.AWALAN_DOSEN).get_all_records()
    # Optional: only present in sheets that still keep contacts on their own tab.
    ws_kontak = F.cari_tab(sh, "dosen kontak", wajib=False)
    kontak = ws_kontak.get_all_records() if ws_kontak else []

    from .sinkron import sidik
    return impor(jfa, kontak, ruang_rows, mhs_header, mhs_rows, periode, aktor,
                 sidik_sumber=sidik(mhs_header, mhs_rows, ruang_rows, jfa, kontak))


if __name__ == "__main__":
    # Self-check with no network and no file: feed the known defects straight in.
    from .db import init_db, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('importer')}")
    init_db()

    djfa = [{"KODE": "AAA", "NAMA PEGAWAI FULL GELAR": "A", "Kelompok Keahlian Baru": "CITI", "JFA": "Lektor"},
            {"KODE": "BBB", "NAMA PEGAWAI FULL GELAR": "B", "Kelompok Keahlian Baru": "CITI", "JFA": "Asisten Ahli"},
            {"KODE": "DDD", "NAMA PEGAWAI FULL GELAR": "D", "Kelompok Keahlian Baru": "SEAL", "JFA": "Lektor"},
            # C3. Dua dosen NJAD, yaitu yang tidak boleh jadi Penguji 1. Ada karena di
            # data sungguhan 119 dari 480 kursi calon diisi NJAD, dan begitu sheet cuma
            # mengisi dua calon, dua-duanya NJAD berhenti jadi kebetulan langka.
            {"KODE": "EEE", "NAMA PEGAWAI FULL GELAR": "E", "Kelompok Keahlian Baru": "CITI", "JFA": "NJAD"},
            {"KODE": "FFF", "NAMA PEGAWAI FULL GELAR": "F", "Kelompok Keahlian Baru": "DSIS", "JFA": "NJAD"}]
    # CCC exists only in the contacts file, so it has no rank. This is the real
    # 183-versus-161 gap in miniature.
    dkon = [{"KODE": "AAA", "e-mail Tel-U": "a@x.id", "HP UTAMA (+62)": "081"},
            {"KODE": "BBB", "e-mail Tel-U": "b@x.id", "HP UTAMA (+62)": "082"},
            {"KODE": "CCC", "NAMA PEGAWAI FULL GELAR": "C", "e-mail Tel-U": "c@x.id"}]
    ruang = [["R1"], ["R2"], ["R1"]]

    hdr = ["No", "NIM", "Nama", "Dosen Wali", "Judul Tugas Akhir", "KK", "Prodi",
           "Pemb 1", "Pemb 2", "Calon Penguji 1", "Calon Penguji 2", "Calon Penguji 3",
           "Calon Dosen Penguji 2 dari KK lain", "Calon Dosen Penguji 2 dari KK lain",
           "Topik TA Capstone/Wrap Entre"]
    rows = [
        [1, "1", "Baik", None, "Judul", "CITI", "S1 IF", "AAA", "BBB", "CCC", "DDD", None, None, None],
        [2, "2", "Kembar", None, "Judul", "CITI", "S1 IF", "DDD", "DDD", "AAA", "BBB", None, None, None],
        [3, "3", "Hantu", None, "Judul", "CITI", "S1 IF", "ZZZ", "AAA", "BBB", "CCC", None, None, None],
        [4, "4", "Teks", None, "Judul", "SEAL", "S1 IF", "AAA", "BBB", "pengganti sidang", "CCC", "DDD", None, None],
        [5, "5", "Sendiri", None, "Judul", "DSIS", "S1 IF", "AAA", "BBB", "AAA", "CCC", None, None, None],
        # the real shifted row: judul in Dosen Wali, prodi in KK, True in Pemb 2
        [6, "6", "Geser", "Judul di kolom salah", "CITI", "S1 Teknologi Informasi", "AAA", "BBB", True, "CCC", "DDD", None, None, None],
        # both cross-KK columns filled; a name-keyed dict would lose one of them
        [7, "7", "DuaKKLain", None, "Judul", "CITI", "S1 IF", "AAA", None, None, None, None, "BBB", "DDD"],
        # C13. Free text, not the word "Capstone" — this is what the column really holds.
        [8, "8", "Capstone", None, "Judul", "CITI", "S1 IF", "AAA", "BBB", "CCC", "DDD", None, None, None,
         "WRAP Entrepreneurship (Topik: LivinHome)"],
        # C2. Kolom calon penguji kosong sama sekali, bentuk yang paling sering di sheet
        # asli. Dulu ditolak; sekarang cadangannya diambil dari riwayat plotting.
        [9, "9", "TanpaCalon", None, "Judul", "CITI", "S1 IF", "AAA", "BBB", None, None, None, None, None],
        # KK yang tidak punya riwayat sama sekali tetap ditolak, bukan diisi tebakan.
        [10, "10", "TanpaRiwayat", None, "Judul", "DSIS", "S1 IF", "AAA", "BBB", None, None, None, None, None],
        # C3, tiga bentuk yang jalan keluarnya berbeda dan karena itu pesannya berbeda.
        # DSIS sengaja dipakai untuk dua yang pertama: KK itu tidak punya riwayat, jadi
        # tidak ada cadangan yang bisa menyelamatkan dan penolakannya murni soal C3.
        [11, "11", "CalonTanpaJFA", None, "Judul", "DSIS", "S1 IF", "AAA", "BBB", "FFF", "CCC", None, None, None],
        [12, "12", "CalonNJAD", None, "Judul", "DSIS", "S1 IF", "AAA", "BBB", "FFF", "EEE", None, None, None],
        # CITI punya riwayat, jadi yang ini harus TERTOLONG, bukan ditolak.
        [13, "13", "NJADTertolong", None, "Judul", "CITI", "S1 IF", "AAA", "BBB", "EEE", "FFF", None, None, None],
    ]

    with SessionLocal() as s:
        # Wipe in dependency order, same reason the importer does.
        for t in (Undangan, ResponsJadwal, Jadwal, CalonPenguji, Mahasiswa, Periode):
            s.execute(delete(t))
        s.commit()
        p = Periode(nama="uji", tanggal_mulai=date(2026, 8, 3), tanggal_selesai=date(2026, 8, 7))
        s.add(p)
        s.commit()
        p = s.get(Periode, p.id)
        # Riwayat plotting semester lalu, sumber cadangan C2. Hanya CITI yang punya,
        # supaya terlihat bedanya antara KK yang tertolong dan yang tidak.
        s.execute(delete(Riwayat))
        R.impor(s, "uji-lalu",
                [{"nim": "9001", "kk": "CITI", "penguji1": "CCC", "penguji2": "DDD"},
                 {"nim": "9002", "kk": "CITI", "penguji1": "CCC", "penguji2": "BBB"}])
        s.commit()
        r = impor(djfa, dkon, ruang, hdr, rows, p, aktor="selftest")

    ditolak = dict(r.mahasiswa_ditolak)
    assert r.dosen_masuk == 6, r.dosen_masuk
    assert r.dosen_tanpa_jfa == ["CCC"], r.dosen_tanpa_jfa
    assert r.ruang_masuk == 2 and r.ruang_duplikat == ["R1"], (r.ruang_masuk, r.ruang_duplikat)
    assert "1" not in ditolak, "baris bersih harus lolos"
    assert "orang yang sama" in ditolak["2"], ditolak["2"]
    assert "tidak ada di master" in ditolak["3"], ditolak["3"]
    # Was "must NOT be rejected", which encoded the behaviour before TANYA-16 was
    # answered on 4 August. The original point still holds and is checked below: the text
    # must be read as a STATUS rather than mistaken for a lecturer code. What changed is
    # what follows from that status — Bu Lathifah: those students do not sit at all.
    assert "tidak mengikuti sidang" in ditolak.get("4", ""), ditolak.get("4")
    assert "cuma 1" in ditolak["5"], ditolak["5"]
    assert "bergeser" in ditolak["6"], ditolak["6"]
    assert "7" not in ditolak, "dua kolom KK lain harus terbaca dua duanya"

    # C3. Sebabnya dipisah karena yang memperbaikinya orang yang berbeda: JFA kosong
    # dibereskan SDM, semua calon NJAD dibereskan KK yang menambah calon.
    assert "belum tercatat" in ditolak["11"], ditolak["11"]
    assert "CCC" in ditolak["11"], ditolak["11"]
    assert "semuanya NJAD" in ditolak["12"], ditolak["12"]
    assert "Penguji 1" in ditolak["12"], ditolak["12"]
    # Yang paling penting dari ketiganya. Baris yang bisa diselamatkan riwayat TIDAK
    # boleh ditolak, atau pemeriksaan ini cuma memindahkan kegagalan dari tahap 4 ke
    # tahap 1 tanpa menolong siapa pun.
    assert "13" not in ditolak, ditolak.get("13")
    assert any("13:" in x and "aturan c3" in x.lower() for x in r.peringatan), r.peringatan

    with SessionLocal() as s:
        m4 = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "4"))
        assert m4.status_khusus == "pengganti sidang", m4.status_khusus
        # TANYA-16: mereka tidak sidang, jadi tidak boleh ikut dijadwalkan. Nilainya sudah
        # lama tersimpan tapi tidak pernah dipakai, sehingga 36 baris seperti ini di berkas
        # sungguhan tetap masuk jadwal dan dosennya dikirimi undangan untuk sidang yang tidak
        # akan terjadi.
        assert not m4.layak_dijadwalkan, "pengganti sidang tidak boleh dijadwalkan"
        assert "tidak mengikuti sidang" in (m4.alasan_tidak_layak or ""), m4.alasan_tidak_layak
        assert not s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "1")).dua_sesi
        assert s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "8")).dua_sesi,             "kolom Capstone terisi harus jadi sidang dua sesi"
        # C2. Baris tanpa satu pun calon penguji sekarang tertolong riwayat, dan yang
        # KK-nya tidak punya riwayat tetap ditolak, bukan diisi penguji dari KK lain.
        m9 = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "9"))
        c9 = s.scalars(select(CalonPenguji).where(CalonPenguji.mahasiswa_id == m9.id)).all()
        assert m9.layak_dijadwalkan and len(c9) == 2, (m9.layak_dijadwalkan, c9)
        assert {c.dosen_kode for c in c9} == {"CCC", "DDD"}, c9
        assert any("riwayat plotting" in x for x in r.peringatan), r.peringatan
        assert "cadangan" in ditolak["10"] or "Riwayat" in ditolak["10"], ditolak["10"]

        m7 = s.scalar(select(Mahasiswa).where(Mahasiswa.nim == "7"))
        c7 = s.scalars(select(CalonPenguji).where(CalonPenguji.mahasiswa_id == m7.id)).all()
        assert len(c7) == 2 and all(c.dari_kk_lain for c in c7), c7

    print("OK, 8 cacat tertangkap semua\n")
    print(r.pesan())
