"""
Answer "why", so the model never has to guess at one.

Asked why a lecturer's load was 8, the admin bot replied "the tool does not explain the
reason". Asked why a blast covered 11 lecturers out of 13, it invented an explanation.
Both are the same failure, and the persona is not the cause of it: forbidding the model
to compute was right, because on day one it invented ten students, a spreadsheet tab,
and a set of confident stale numbers.

The cause is that every tool here answers "what" and none answers "why". And in this
system "why" is not reasoning at all. Why is AAA's load 8? Because AAA supervises four
students and examines four, and here they are. That is a query. It has one correct
answer, the database holds it, and no inference is involved.

So the fix is not a freer model. It is a tool that does the looking up, and returns a
finished explanation the model only has to repeat.

Run:  python -m app.jelaskan
"""
from __future__ import annotations

import re
from collections import Counter

from sqlalchemy import func, select

from . import teks as T
from .db import SessionLocal, init_db
from .models import (AuditLog, CalonPenguji, Dosen, Jadwal, Ketersediaan, Mahasiswa,
                     Periode, Peran, Respons, ResponsJadwal, StatusPeriode)

TOPIK = ("beban", "dosen", "mahasiswa", "slot")


def _periode(s) -> Periode | None:
    return s.scalar(select(Periode).order_by(Periode.id.desc()))


def _beban(s, p: Periode) -> tuple[Counter, dict[str, list]]:
    """Load per lecturer, and the sittings behind each number.

    Counted from the stored schedule rather than from the solver's own tally, so the
    explanation cannot drift from what is actually in the database after a hand edit.
    """
    hitung: Counter = Counter()
    rinci: dict[str, list] = {}
    for j in s.scalars(select(Jadwal).where(Jadwal.periode_id == p.id)):
        m = s.get(Mahasiswa, j.mahasiswa_id)
        for kode, peran in ((m.pemb1, "Pembimbing 1"), (m.pemb2, "Pembimbing 2"),
                            (j.penguji1, "Penguji 1"), (j.penguji2, "Penguji 2")):
            if not kode:
                continue
            hitung[kode] += 1
            rinci.setdefault(kode, []).append((j, m, peran))
    for v in rinci.values():
        v.sort(key=lambda x: (x[0].tanggal, x[0].sesi))
    return hitung, rinci


def _tgl(d) -> str:
    from .dosen_bot import tgl_id
    return tgl_id(d, False)


def beban_dosen(s, p: Periode, kode: str | None) -> str:
    hitung, rinci = _beban(s, p)
    if not hitung:
        return "Jadwal belum disusun, jadi belum ada beban yang bisa dijelaskan."

    if not kode:
        # No lecturer named: explain the spread, and above all why the extremes are
        # where they are. "Heaviest is 8" is the number the admin already saw.
        berat, ringan = hitung.most_common()[0], hitung.most_common()[-1]
        b = [f"Beban {len(hitung)} dosen yang terpakai di jadwal ini:",
             f"- rata rata {sum(hitung.values()) / len(hitung):.1f} sidang",
             f"- paling berat {berat[1]} ({berat[0]})",
             f"- paling ringan {ringan[1]} ({ringan[0]})", ""]
        b.append("Urutan dari terberat:")
        b += T.baris([f"{k}: {n}" for k, n in hitung.most_common()], batas=15)
        b.append("\nBeban berasal dari dua hal yang tidak bisa ditawar solver: jumlah "
                 "mahasiswa yang dibimbing, dan berapa kali dosen itu dicantumkan "
                 "sebagai calon penguji di tab PENGUJI.")
        b.append("Sebut kodenya untuk melihat rincian satu dosen.")
        return "\n".join(b)

    kode = kode.strip().upper()
    d = s.get(Dosen, kode)
    if not d:
        return f"Kode dosen {kode} tidak ada dalam data."
    n_pemb = s.scalar(select(func.count()).select_from(Mahasiswa).where(
        Mahasiswa.periode_id == p.id,
        (Mahasiswa.pemb1 == kode) | (Mahasiswa.pemb2 == kode))) or 0
    n_calon = s.scalar(select(func.count()).select_from(CalonPenguji)
                       .join(Mahasiswa, CalonPenguji.mahasiswa_id == Mahasiswa.id)
                       .where(Mahasiswa.periode_id == p.id,
                              CalonPenguji.dosen_kode == kode)) or 0
    daftar = rinci.get(kode, [])
    sebagai = Counter(peran for _j, _m, peran in daftar)

    b = [f"{kode} {d.nama}, beban {hitung.get(kode, 0)} sidang.", ""]
    b.append("Kenapa segitu:")
    b.append(f"- membimbing {n_pemb} mahasiswa di periode ini, dan pembimbing WAJIB "
             "hadir di sidang bimbingannya (aturan C4), jadi bagian ini tidak bisa "
             "dikurangi solver")
    b.append(f"- dicantumkan sebagai calon penguji untuk {n_calon} mahasiswa di tab "
             f"PENGUJI, dan solver memilihnya "
             f"{sebagai.get('Penguji 1', 0) + sebagai.get('Penguji 2', 0)} kali")
    if n_calon and hitung.get(kode, 0):
        b.append("Semakin sering sebuah kode muncul di kolom calon penguji, semakin "
                 "besar peluangnya terpilih. Beban yang timpang biasanya berasal dari "
                 "sheet, bukan dari solver.")
    if daftar:
        b += ["", "Rinciannya:"]
        b += T.baris([f"{_tgl(j.tanggal)} sesi {j.sesi} {j.ruang}: "
                      f"{m.nama} ({m.nim}) sebagai {peran}"
                      for j, m, peran in daftar], batas=20)
    return "\n".join(b)


def satu_dosen(s, p: Periode, kode: str | None) -> str:
    if not kode:
        return "Sebutkan kode dosennya, contoh: jelaskan dosen AAA"
    kode = kode.strip().upper()
    d = s.get(Dosen, kode)
    if not d:
        return f"Kode dosen {kode} tidak ada dalam data."
    hitung, _r = _beban(s, p)
    tutup = s.scalars(select(Ketersediaan).where(
        Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == kode,
        Ketersediaan.bisa.is_(False),
        Ketersediaan.dikonfirmasi_at.is_not(None))).all()

    b = [f"{kode} {d.nama}",
         f"- KK {d.kk or 'belum tercatat'}, prodi {d.prodi or 'belum tercatat'}",
         f"- JFA {d.jfa or 'BELUM TERCATAT, aturan Penguji 1 tidak bisa dicek'}",
         f"- Status {d.status_kepegawaian or 'belum tercatat'}",
         f"- {'aktif' if d.aktif else 'DINONAKTIFKAN, tidak ada lagi di sheet'}",
         f"- email {d.email or 'TIDAK ADA, tidak bisa diverifikasi lewat OTP'}",
         f"- akun Telegram {'sudah terhubung' if d.telegram_id else 'belum terhubung'}",
         f"- beban {hitung.get(kode, 0)} sidang"]
    if tutup:
        from .tulis_sheet import _ringkas_blokir
        b.append(f"- tidak dapat hadir: {_ringkas_blokir([(k.tanggal, k.sesi) for k in tutup])}")
    else:
        b.append("- tidak ada waktu yang ditutup")
    return "\n".join(b)


def semua_mahasiswa(s, p: Periode) -> str:
    """The roll, with the sheet row each one came from.

    Written after the admin said "check again, there are only 15" and the bot repeated
    its own number and then guessed at causes: duplicate entries, a second tab, perhaps.
    All wrong. The sheet's own No column skipped 13 and repeated 14 four times, so
    seventeen rows ended at the number 15, and the admin was reading that column.

    A tool that can show the rows ends that argument in one message. Guessing at reasons
    while holding the data is the failure this whole file exists to prevent.
    """
    ms = s.scalars(select(Mahasiswa).where(Mahasiswa.periode_id == p.id)
                   .order_by(Mahasiswa.sheet_row)).all()
    if not ms:
        return "Belum ada mahasiswa di periode ini. Impor sheetnya dulu."
    siap = [m for m in ms if m.layak_dijadwalkan]
    tolak = [m for m in ms if not m.layak_dijadwalkan]
    b = [f"{len(ms)} baris mahasiswa terbaca dari sheet: "
         f"{len(siap)} siap dijadwalkan, {len(tolak)} ditolak.", ""]
    # The sheet row is the point. It is what lets the admin put our list beside hers and
    # see which side is miscounting, without either of us having to be believed.
    b.append("Nomor di depan adalah BARIS di sheet, bukan kolom No:")
    b += T.baris([f"baris {m.sheet_row}: {m.nim} {m.nama}" for m in siap], batas=25)
    if tolak:
        b += ["", f"{len(tolak)} ditolak:"]
        b += T.baris([f"baris {m.sheet_row}: {m.nim} {m.nama} — {m.alasan_tidak_layak}"
                      for m in tolak], batas=15)
    return "\n".join(b)


def satu_mahasiswa(s, p: Periode, nim: str | None) -> str:
    if not nim:
        return semua_mahasiswa(s, p)
    nim = "".join(c for c in nim if c.isdigit())
    m = s.scalar(select(Mahasiswa).where(Mahasiswa.periode_id == p.id,
                                         Mahasiswa.nim == nim))
    if not m:
        return f"NIM {nim} tidak ada di periode ini."
    calon = [c for (c,) in s.execute(
        select(CalonPenguji.dosen_kode).where(CalonPenguji.mahasiswa_id == m.id)
        .order_by(CalonPenguji.urutan))]
    j = s.scalar(select(Jadwal).where(Jadwal.mahasiswa_id == m.id))

    b = [f"{m.nim} {m.nama}",
         f"- pembimbing {m.pemb1 or '-'} dan {m.pemb2 or '-'}",
         f"- calon penguji ({len(calon)}): {T.daftar(calon) or 'KOSONG'}"]
    if not m.layak_dijadwalkan:
        b.append(f"- TIDAK BISA DIJADWALKAN: {m.alasan_tidak_layak}")
        if len(calon) < 2:
            b.append("  Aturan C2 menyebut kalau kolom calon penguji kosong, ambil "
                     "dari riwayat plotting semester sebelumnya. Riwayat itu belum "
                     "ada di sistem, jadi untuk sekarang barisnya ditolak.")
    elif j:
        b.append(f"- dijadwalkan {_tgl(j.tanggal)} sesi {j.sesi}, ruang {j.ruang}")
        b.append(f"- penguji {j.penguji1} dan {j.penguji2}, status {j.status.value}")
    else:
        b.append("- siap dijadwalkan, tapi jadwalnya belum disusun")
    return "\n".join(b)


SLOT_RE = re.compile(r"(\d{1,2})\D+(\d{1,2})")


def satu_slot(s, p: Periode, kunci: str | None) -> str:
    """What is in one slot. Written as "5/8 sesi 1" or "5 agustus sesi 1"."""
    from .nlu.ketersediaan import urai
    h = urai(kunci or "", p.tanggal_mulai, p.tanggal_selesai, polaritas_bawaan=False)
    if not h.entri:
        return ("Sebutkan tanggal dan sesinya, contoh: jelaskan slot 5 Agustus sesi 1")
    tgl, sesi = h.entri[0][0], h.entri[0][1]
    q = select(Jadwal).where(Jadwal.periode_id == p.id, Jadwal.tanggal == tgl)
    if sesi:
        q = q.where(Jadwal.sesi == sesi)
    rows = sorted(s.scalars(q).all(), key=lambda j: (j.sesi, j.ruang))
    judul = f"{_tgl(tgl)}" + (f" sesi {sesi}" if sesi else " (sehari penuh)")
    if not rows:
        return f"{judul}: tidak ada sidang."
    b = [f"{judul}: {len(rows)} sidang."]
    for j in rows:
        m = s.get(Mahasiswa, j.mahasiswa_id)
        b.append(f"- sesi {j.sesi} {j.ruang}: {m.nama} ({m.nim}), "
                 f"pemb {m.pemb1 or '-'}/{m.pemb2 or '-'}, "
                 f"uji {j.penguji1}/{j.penguji2}")
    sibuk = Counter()
    for j in rows:
        m = s.get(Mahasiswa, j.mahasiswa_id)
        for k in (m.pemb1, m.pemb2, j.penguji1, j.penguji2):
            if k:
                sibuk[k] += 1
    b.append(f"\n{len(sibuk)} dosen terpakai di slot ini.")
    return "\n".join(b)


def _cap_impor(s, p) -> str:
    """Kapan data ini terakhir diimpor. Dibaca dari jejak yang importer memang tulis.

    Ada karena B4, temuan demo butir 4: Iqbal mengganti email, impor ulang, bertanya,
    dan dijawab email yang lama. Alat ini benar dan membaca dari basis data; modelnya
    yang menjawab dari ingatan percakapan tanpa memanggil alatnya.

    Larangan di persona sudah ditambahkan, tapi aturan di prompt jaminan yang lebih
    lemah daripada kode. Cap waktu ini yang membuat jawaban basi TERLIHAT basi:
    jawaban yang diulang dari ingatan membawa cap lama, dan siapa pun yang membaca dua
    jawaban berturut-turut bisa melihat selisihnya tanpa harus mempercayai modelnya.
    """
    a = s.scalar(select(AuditLog).where(AuditLog.aksi == "impor",
                                        AuditLog.entitas_id == str(p.id))
                 .order_by(AuditLog.id.desc()))
    return f"\n\n(data per impor terakhir {a.at:%d/%m/%Y %H:%M})" if a else ""


def jelaskan(topik: str = "beban", kunci: str = "") -> str:
    """Route one why-question to the query that answers it."""
    init_db()
    t = (topik or "beban").strip().lower()
    k = (kunci or "").strip() or None
    with SessionLocal() as s:
        p = _periode(s)
        if not p:
            return "Belum ada periode. Mulai periodenya dulu."
        if t in ("beban", "load"):
            return beban_dosen(s, p, k) + _cap_impor(s, p)
        if t in ("dosen", "lecturer"):
            return satu_dosen(s, p, k) + _cap_impor(s, p)
        if t in ("mahasiswa", "mhs", "student"):
            return satu_mahasiswa(s, p, k) + _cap_impor(s, p)
        if t in ("slot", "sesi", "jadwal"):
            return satu_slot(s, p, k) + _cap_impor(s, p)
    return (f"Topik '{topik}' tidak saya kenali. Pilihannya: " + ", ".join(TOPIK))


if __name__ == "__main__":
    print(jelaskan("beban"))
    print()
    print(jelaskan("beban", "AAA"))
    print()
    print(jelaskan("dosen", "MIT"))
    print()
    print(jelaskan("ngawur"))
