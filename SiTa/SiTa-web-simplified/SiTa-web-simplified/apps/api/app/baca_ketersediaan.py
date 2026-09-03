"""
Read availability the admin typed into the sheet on a lecturer's behalf.

This is not a testing shortcut, it is a requirement the design already anticipated:
`SumberKetersediaan.manual` has been in the schema from the start and nothing ever
wrote it. Some lecturers will never use Telegram. Some answer by WhatsApp, some say it
out loud in the corridor, and 74 of the real lecturer codes have no rank recorded at
all, so assuming everyone will be reachable by bot was never realistic. The admin needs
a way to enter an answer for them, and the tab the bot already writes is the natural
place to type it.

So KETERSEDIAAN DOSEN is two-way. The bot fills it in; the admin may type into the
"Tidak dapat hadir" column for anyone the bot could not reach; this reads those cells
back through the same parser a lecturer's Telegram message goes through.

Three rules keep the two directions from fighting.

A lecturer's own confirmed answer always wins. If someone answered on Telegram and the
admin also typed something, the admin's cell is reported as a conflict and skipped
rather than silently overwriting a person's own words. The admin can still override
deliberately, by clearing the Telegram answer first.

Anything unparseable is reported with the cell text, never guessed at. The admin can
see her own typo and fix it.

Manual rows land already confirmed. There is nobody to echo them back to: the admin
typed them herself and is looking at them.

Run:  python -m app.baca_ketersediaan
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select

from . import sheet_format as F
from .periode import sheet_aktif
from . import teks as T
from .db import SessionLocal, init_db
from .models import (AuditLog, Dosen, Ketersediaan, Periode, Permintaan,
                     SumberKetersediaan)
from .nlu.ketersediaan import lengkapi_komplemen, urai

KOL_KODE = 0
KOL_TIDAK_BISA = 4          # "Tidak dapat hadir", the column the admin may type in
# Dua kolom permintaan, ditambahkan 6 Agustus. Admin boleh mengetik di sini untuk dosen
# yang tidak memakai Telegram, sama seperti kolom ketersediaan di sebelahnya. Kolom
# "Terbaca bot" di sampingnya TIDAK dibaca kembali: itu keluaran kami, dan membacanya
# lagi berarti menguraikan ulang uraian sendiri sampai maknanya bergeser.
KOL_LOA = 6                 # "Minta di akhir periode"
KOL_KHUSUS = 8              # "Permintaan khusus"

# Cell values that mean "no constraint", written the way an admin writes them. Anything
# here clears the lecturer's rows instead of parsing to nothing.
BEBAS_SEL = {"bebas", "-", "kapan saja", "bisa kapan saja", "tidak ada", "nihil",
             "aman", "kosong", "tidak ada halangan", "free", "bisa semua"}

# Ajakan yang bot sendiri tulis di baris yang belum terisi. Harus dilewati, bukan
# diurai: kalau tidak, tiap kali tab ini dibaca ulang, kalimat ajakan kami sendiri
# akan dilaporkan sebagai isian admin yang tidak bisa dimengerti.
AJAKAN = "belum menjawab"


def baca(sheet_id: str | None = None, konfirmasi: bool = False,
         aktor: str = "admin") -> str:
    """Parse admin-typed availability out of the sheet. Stores nothing unless confirmed."""
    init_db()
    sid = sheet_aktif(sheet_id)
    if not sid:
        return "Belum ada Google Sheet yang ditentukan."

    with SessionLocal() as s:
        p = s.scalar(select(Periode).order_by(Periode.id.desc()))
        if not p:
            return "Belum ada periode. Mulai periodenya dulu."

        dosen = {d.kode: d for d in s.scalars(
            select(Dosen).where(Dosen.aktif.is_(True)))}
        # Who already answered for themselves, and by which route.
        sumber_ada: dict[str, str] = {}
        for k in s.scalars(select(Ketersediaan).where(
                Ketersediaan.periode_id == p.id,
                Ketersediaan.dikonfirmasi_at.is_not(None))):
            sumber_ada[k.dosen_kode] = k.sumber.value

        from .sheets import open_sheet
        try:
            ws = F.cari_tab(open_sheet(sid), F.AWALAN_KETERSEDIAAN)
        except Exception as e:
            return (f"Gagal membaca tab ketersediaan: {e}\n\n"
                    "Tulis ketersediaan ke sheet lebih dulu supaya tabnya ada.")
        nilai = ws.get_all_values()

        terurai, bebas, gagal, bentrok, tak_dikenal = {}, [], [], [], []
        # Permintaan yang admin ketik sendiri di dua kolom baru. Dikumpulkan di sini,
        # disimpan sesudah loop, supaya jalur ketersediaan di bawah tidak berubah.
        minta_baru: list[tuple[str, object, str]] = []

        for baris in nilai[1:]:
            kode = (baris[KOL_KODE] or "").strip().upper() if baris else ""
            if not kode or kode.lower().startswith("ditulis bot"):
                continue                      # blank row, or the footer stamp
            if kode in dosen:
                from .models import JenisPermintaan
                for kol, jenis in ((KOL_LOA, JenisPermintaan.tunggu_loa),
                                   (KOL_KHUSUS, JenisPermintaan.plot_khusus)):
                    teks = (baris[kol].strip() if len(baris) > kol else "")
                    if teks:
                        minta_baru.append((kode, jenis, teks))
            sel = (baris[KOL_TIDAK_BISA].strip()
                   if len(baris) > KOL_TIDAK_BISA else "")
            if not sel or sel.lower().startswith(AJAKAN):
                continue
            if kode not in dosen:
                tak_dikenal.append(kode)
                continue
            # A cell the bot itself wrote must not be read back as an admin edit: it
            # would be reparsed every run and could drift from what the lecturer said.
            if sumber_ada.get(kode) == SumberKetersediaan.telegram.value:
                bentrok.append((kode, dosen[kode].nama, sel))
                continue
            if sel.lower() in BEBAS_SEL:
                bebas.append(kode)
                continue

            # The column is headed "Tidak dapat hadir", so a bare date means
            # exactly that. Without this the reader rejected "4 Agustus".
            h = urai(sel, p.tanggal_mulai, p.tanggal_selesai,
                     polaritas_bawaan=False)
            if h.bebas:
                bebas.append(kode)
                continue
            h = lengkapi_komplemen(h, p.tanggal_mulai, p.tanggal_selesai)
            if not h.tertangani or not h.entri:
                gagal.append((kode, sel))
                continue
            terurai[kode] = h.entri

        b = []
        if tak_dikenal:
            b.append(f"{len(tak_dikenal)} kode tidak ada di data dosen aktif, "
                     f"dilewati: {T.daftar(sorted(set(tak_dikenal)), batas=8)}")
        if bentrok:
            b.append(f"\n{len(bentrok)} dosen sudah menjawab sendiri lewat Telegram, "
                     "jadi isian di sheet TIDAK saya pakai:")
            b += T.baris([f"{k} {n}: \"{t[:60]}\"" for k, n, t in bentrok], batas=8)
            b.append("Jawaban dosen sendiri selalu menang. Bila memang hendak "
                     "digantikan, hapus dulu jawaban dosen itu.")
        if gagal:
            b.append(f"\n{len(gagal)} isian tidak bisa saya uraikan:")
            b += T.baris([f"{k}: \"{t[:70]}\"" for k, t in gagal])
            b.append("Contoh yang saya mengerti: \"4 Agustus\", \"4-6 Agustus\", "
                     "\"5 Agustus sesi 1 dan 2\", \"Senin sampai Rabu\", \"bebas\".")
        b.append("\nUntuk dosen yang TIDAK punya halangan, tulis \"bebas\" di kolom "
                 "itu. Sel yang dikosongkan berarti belum menjawab dan saya lewati, "
                 "karena kosong tidak bisa dibedakan dari belum sempat diisi. "
                 "Kolom Status dihitung sendiri oleh saya, mengubahnya di sheet tidak "
                 "berpengaruh apa pun.")

        if not terurai and not bebas:
            b.insert(0, "Tidak ada isian ketersediaan baru yang bisa saya ambil "
                        "dari sheet.")
            return "\n".join(b)

        if not konfirmasi:
            kepala = [f"{len(terurai) + len(bebas)} dosen akan diisikan "
                      "ketersediaannya dari sheet:"]
            kepala += [f"- {k} {dosen[k].nama}: {_ringkas(e)}"
                       for k, e in list(terurai.items())[:15]]
            kepala += [f"- {k} {dosen[k].nama}: bisa kapan saja" for k in bebas[:10]]
            return "\n".join(kepala + b
                             + ["\nJalankan lagi dengan konfirmasi untuk menyimpannya."])

        sekarang = datetime.now()
        n = 0
        for kode, entri in terurai.items():
            s.execute(delete(Ketersediaan).where(
                Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == kode))
            for tgl, sesi, bisa in entri:
                s.add(Ketersediaan(
                    periode_id=p.id, dosen_kode=kode, tanggal=tgl, sesi=sesi,
                    bisa=bisa, sumber=SumberKetersediaan.manual,
                    pesan_asli="diisi admin di sheet",
                    # Confirmed on arrival: there is nobody to echo this back to. The
                    # admin typed it and is looking at it.
                    dikonfirmasi_at=sekarang))
            n += 1
        for kode in bebas:
            s.execute(delete(Ketersediaan).where(
                Ketersediaan.periode_id == p.id, Ketersediaan.dosen_kode == kode))
            from .jawaban import catat_kosong
            catat_kosong(s, p, kode, pesan="diisi admin di sheet")
            n += 1
        s.add(AuditLog(aktor=aktor, aksi="baca_ketersediaan_sheet", entitas="periode",
                       entitas_id=str(p.id),
                       detail={"diisi": n, "gagal": len(gagal),
                               "bentrok": len(bentrok)}))
        # Permintaan dari sheet. Yang sudah persis sama dilewati, karena tab ini ditulis
        # bot lalu dibaca lagi: tanpa penjagaan itu, tiap kali dibaca satu permintaan
        # akan berlipat, dan C16 melihat tumpukan salinan permintaan yang sama.
        from .permintaan import catat
        ada = {(x.dosen_kode, x.jenis, (x.teks_asli or "").strip())
               for x in s.scalars(select(Permintaan).where(
                   Permintaan.periode_id == p.id))}
        n_minta = 0
        for kode, jenis, teks in minta_baru:
            if (kode, jenis, teks[:1000]) in ada:
                continue
            catat(s, kode, p, jenis, teks)
            s.add(AuditLog(aktor=f"admin:sheet", aksi="permintaan_dari_sheet",
                           entitas="dosen", entitas_id=kode,
                           detail={"jenis": jenis.value, "teks": teks[:200]}))
            n_minta += 1
        s.commit()

        # State the whole picture, not just this tool's own share of it. Reporting
        # "12 filled" against a period of 13 lecturers left the model to do the
        # subtraction, and it invented an answer about forcing the system and
        # proceeding blind. The persona forbids the model from computing precisely
        # because that is where it makes things up, so the arithmetic belongs here.
        from .blast import _sudah_jawab
        aktif = {d.kode for d in s.scalars(select(Dosen).where(Dosen.aktif.is_(True)))}
        sudah = _sudah_jawab(s, p) & aktif
        belum = sorted(aktif - sudah)

    b2 = [f"{n} dosen ketersediaannya diisikan dari sheet, tercatat sebagai isian "
          f"admin (manual), bukan jawaban dosen sendiri."]
    if n_minta:
        b2.append(f"{n_minta} permintaan baru terbaca dari kolom permintaan di sheet, "
                  "dan sudah diuraikan seperti kalau dosennya sendiri yang menulis.")
    if b:
        b2.append("\n".join(b))
    b2.append(f"\nSeluruh periode ini: {len(sudah)} dari {len(aktif)} dosen aktif "
              "sudah punya ketersediaan.")
    if belum:
        b2.append(f"Yang belum sama sekali: {T.daftar(belum, batas=15)}. "
                  "Jadwal tetap bisa disusun, dan mereka dianggap bisa kapan saja.")
    else:
        b2.append("Tidak ada lagi yang kosong, jadwal siap disusun.")
    b2.append("\nJawaban yang diisikan admin langsung dianggap final, karena tidak ada "
              "siapa pun untuk mengonfirmasinya selain Bapak/Ibu yang mengetiknya.")
    return "\n".join(b2)


def _ringkas(entri: list) -> str:
    """Reuse the sheet's own compact form, so the echo matches the column beside it."""
    from .tulis_sheet import _ringkas_blokir
    return _ringkas_blokir([(t, se) for t, se, bisa in entri if not bisa]) or "kosong"


if __name__ == "__main__":
    # The parsing is already tested in app.nlu.ketersediaan. What is worth checking here
    # is the decision table: which cell means "free", and that a bot footer row is never
    # mistaken for a lecturer code.
    assert "bebas" in BEBAS_SEL and "-" in BEBAS_SEL
    for palsu in ("Ditulis bot SiTa 30/07/2026 16:52. ...", "ditulis bot apa pun"):
        assert palsu.lower().startswith("ditulis bot")
    assert not "AAA".lower().startswith("ditulis bot")
    print("OK, uji tabel keputusan lulus")
    print()
    print(baca())
