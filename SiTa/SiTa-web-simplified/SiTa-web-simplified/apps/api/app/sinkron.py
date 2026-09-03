"""
Answer one question the admin keeps asking: is what I see the same as what the bot knows?

The sheet and the database drift, and that is by design rather than a defect.

Sheet to database happens only on an explicit import, because importing validates and
can reject rows. An automatic import would silently accept a half-finished edit, and
the admin edits her sheet all day long.

Database to sheet happens only on an explicit write. Availability answers, Telegram
links and requests are born in the bot and have no cell in her sheet to live in.

What was missing is not synchronisation, it is knowing how stale each side is. Between
two syncs the admin could not tell whether the fifteen rows on her screen were the same
fifteen the solver would read. This module makes the drift visible in both directions
with one sheet read and no new Google scope, by fingerprinting the source tabs at
import time and comparing that fingerprint later.

Run:  python -m app.sinkron
"""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import func, select

from . import sheet_format as F
from .periode import sheet_aktif
from .db import SessionLocal, init_db
from .models import AuditLog, Dosen, Jadwal, Ketersediaan, Periode, Permintaan

# Action in audit_log -> the tab it wrote. Read from audit_log so the answer survives a
# restart and cannot disagree with what actually happened. Canonical names, since the
# real title carries a term suffix that adds nothing to this report.
AKSI_TULIS = {"tulis_sheet": F.NAMA_PENJADWALAN,
              "tulis_ketersediaan": F.NAMA_KETERSEDIAAN}


def sidik(mhs_header: list, mhs_rows: list[list], ruang_rows: list[list],
          dosen_jfa: list[dict], dosen_kontak: list[dict]) -> str:
    """A short fingerprint of everything the import actually reads.

    Deliberately over the parsed input rather than the whole file: a colour change or a
    note in an unused column must not be reported as a data change, or the warning
    becomes noise and stops being read. Sorted, because row order in the sheet carries
    no meaning for us and reordering is not an edit worth flagging.
    """
    bahan = json.dumps({
        "mhs_header": [str(x) for x in mhs_header],
        "mhs": sorted(["|".join(str(c) for c in r) for r in mhs_rows]),
        "ruang": sorted(["|".join(str(c) for c in r) for r in ruang_rows]),
        "jfa": sorted([json.dumps(d, sort_keys=True, default=str) for d in dosen_jfa]),
        "kontak": sorted([json.dumps(d, sort_keys=True, default=str)
                          for d in dosen_kontak]),
    }, sort_keys=True)
    return hashlib.sha256(bahan.encode()).hexdigest()[:16]


def _terakhir(s, aksi: str) -> AuditLog | None:
    return s.scalar(select(AuditLog).where(AuditLog.aksi == aksi)
                    .order_by(AuditLog.at.desc()).limit(1))


def _waktu(a: AuditLog | None) -> str:
    return f"{a.at:%d/%m/%Y %H:%M}" if a else "belum pernah"


def status(sheet_id: str | None = None) -> str:
    """Report the drift in both directions. One sheet read."""
    init_db()
    sid = sheet_aktif(sheet_id)

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode. Jalankan impor dulu."
        impor = _terakhir(s, "impor")
        sidik_lama = (impor.detail or {}).get("sidik") if impor else None

        b = [f"Periode {p.nama} (status {p.status.value})", ""]

        # ---- direction 1: sheet to database
        b.append("SHEET KE DATABASE")
        b.append(f"Impor terakhir: {_waktu(impor)}")
        if not sid:
            b.append("Sheet belum ditentukan, tidak bisa dibandingkan.")
        elif not sidik_lama:
            b.append("Impor terakhir dilakukan sebelum pembandingan ini ada, jadi "
                     "perubahan sheet belum bisa dideteksi. Impor sekali lagi untuk "
                     "mulai mencatatnya.")
        else:
            try:
                sidik_kini = sidik_sekarang(sid)
            except Exception as e:
                sidik_kini = None
                b.append(f"Gagal membaca sheet: {e}")
            if sidik_kini and sidik_kini != sidik_lama:
                b.append("BERUBAH. Data di sheet sudah tidak sama dengan yang terakhir "
                         "diimpor. Yang dipakai bot dan solver masih data lama.")
                b.append("Jalankan impor ulang bila perubahan itu memang final.")
            elif sidik_kini:
                b.append("Sama. Data di sheet persis yang dipakai bot sekarang.")

        # ---- direction 2: database to sheet
        b += ["", "DATABASE KE SHEET"]
        for aksi, tab in AKSI_TULIS.items():
            a = _terakhir(s, aksi)
            b.append(f"Tab {tab}: ditulis {_waktu(a)}")

        tulis_kts = _terakhir(s, "tulis_ketersediaan")
        batas = tulis_kts.at if tulis_kts else None
        baru_kts = s.scalar(select(func.count()).select_from(Ketersediaan).where(
            Ketersediaan.periode_id == p.id,
            Ketersediaan.dikonfirmasi_at.is_not(None),
            *([Ketersediaan.dikonfirmasi_at > batas] if batas else []))) or 0
        baru_minta = s.scalar(select(func.count()).select_from(Permintaan).where(
            Permintaan.periode_id == p.id,
            *([Permintaan.created_at > batas] if batas else []))) or 0
        if baru_kts or baru_minta:
            b.append(f"Ada {baru_kts} jawaban ketersediaan dan {baru_minta} permintaan "
                     "yang masuk setelah penulisan terakhir, jadi belum terlihat di "
                     "sheet.")
            b.append("Jalankan penulisan ketersediaan ke sheet untuk menyegarkannya.")
        else:
            b.append("Tidak ada jawaban baru sejak penulisan terakhir.")

        # ---- what only the database holds, so the admin stops looking for it in the sheet
        n_jadwal = s.scalar(select(func.count()).select_from(Jadwal).where(
            Jadwal.periode_id == p.id)) or 0
        n_tertaut = s.scalar(select(func.count()).select_from(Dosen).where(
            Dosen.aktif.is_(True), Dosen.telegram_id.is_not(None))) or 0
        b += ["", "HANYA ADA DI DATABASE, TIDAK PUNYA TEMPAT DI SHEET",
              f"- {n_tertaut} tautan akun Telegram dosen",
              f"- {n_jadwal} sidang beserta status persetujuannya",
              "- alasan yang disampaikan dosen, sengaja tidak ditulis ke sheet",
              "- jejak audit siapa mengubah apa dan kapan"]

    return "\n".join(b)


def sidik_sekarang(sheet_id: str) -> str:
    """Re-read the source tabs and fingerprint them the same way the import does."""
    from .sheets import open_sheet
    sh = open_sheet(sheet_id)
    nilai = F.cari_tab(sh, F.AWALAN_MAHASISWA).get_all_values()
    return sidik(nilai[0] if nilai else [], nilai[1:] if len(nilai) > 1 else [],
                 F.cari_tab(sh, F.AWALAN_RUANG).get_all_values(),
                 F.cari_tab(sh, F.AWALAN_DOSEN).get_all_records(),
                 (lambda w: w.get_all_records() if w else [])(
                     F.cari_tab(sh, "dosen kontak", wajib=False)))


if __name__ == "__main__":
    # The fingerprint must ignore row order and catch a real edit. Checked without a
    # network, because the property being tested is in the hashing, not in Google.
    h = ["NIM", "Nama"]
    a = sidik(h, [["1", "Budi"], ["2", "Ani"]], [["R1"]], [{"kode": "AAA"}], [])
    b = sidik(h, [["2", "Ani"], ["1", "Budi"]], [["R1"]], [{"kode": "AAA"}], [])
    c = sidik(h, [["1", "Budi"], ["2", "Anj"]], [["R1"]], [{"kode": "AAA"}], [])
    assert a == b, "urutan baris bukan perubahan data"
    assert a != c, "satu huruf berubah harus terdeteksi"
    assert len(a) == 16
    print("OK, uji sidik jari lulus")
    print()
    print(status())
