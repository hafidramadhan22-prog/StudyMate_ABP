"""
Past plotting: the input rules C2 and C6 both need (TANYA-23, answered 4 August).

C2 says that when a student's candidate-examiner columns are empty, the examiners come
from the previous semester's plotting. C6 uses the same rows the other way round, as a
preference for pairs who have sat together before.

Bu Lathifah answered the "how does it get in" question twice in one breath: an Excel file
loaded before scheduling, and after that, a finished period becomes history by itself
(18:35, 18:49). Both are honoured here without a second mechanism: imported rows live in
`riwayat`, finished periods are read straight out of `jadwal`, and every query below
reads the two together. Nothing has to remember to copy anything.

WHAT THE REAL FILE ACTUALLY SAYS, measured 5 August, because the number this module was
designed around was wrong. `2526-1_Proses Penjadwalan Sidang.xlsx` keeps THREE tabs of
the same schedule at different stages of editing: `Plotting Ruangan` (236 rows),
`Plotting Ruangan NEW` (225) and `publish-s1if` (195). Adding them gives 656 sittings and
"51 percent of pairs repeat", which is the figure in alur-jadwal.md and in the dummy
generator. Deduplicated by NIM it is 456 sittings, 370 distinct pairs, and only
**18 percent repeat at least twice**. The 51 percent was the same schedule counted three
times.

That changes what to expect from each rule, so it is worth being blunt:

- C2 still works. 456 real sittings say plenty about who examines in which KK, and that
  is all the fallback needs.
- C6 is thin. Four fifths of pairs happened exactly once, so for most students there is
  no past partner to prefer. It stays a soft preference, and it must never be allowed to
  outweigh anything real.

The unique key on (sumber, nim) is what keeps the three tabs from tripling every pair.
"""
from __future__ import annotations

from collections import Counter

from sqlalchemy import select

from .models import Jadwal, Mahasiswa, Riwayat

# Placeholders that appear where a lecturer code should be. "-" alone accounts for five
# sittings in the real file.
BUKAN_KODE = {"", "-", "--", "?", "tba", "n/a", "na", "none", "#n/a"}


def sah(kode) -> str | None:
    """The code, uppercased, or None when the cell is a placeholder rather than a name."""
    k = str(kode or "").strip()
    return k.upper() if k and k.lower() not in BUKAN_KODE else None


def impor(s, sumber: str, baris: list[dict]) -> tuple[int, int]:
    """Store past sittings. Returns (stored, skipped).

    A row without both examiners is skipped rather than stored half empty: it is a
    student who had not been plotted yet when that tab was saved, and counting it would
    say something false about who examines whom.

    Re-importing the same source updates in place instead of duplicating, so running the
    import twice is harmless. That matters more than it sounds: the natural way to load
    this file is to try one tab, look at the result, then try another.
    """
    # The session runs with autoflush off, so rows added by an earlier call in the same
    # session are invisible to this query until flushed. Importing the second tab would
    # then insert a duplicate NIM and die on the unique key. This has bitten four times
    # in this codebase; the fix is always the same line.
    s.flush()
    ada = {r.nim: r for r in s.scalars(select(Riwayat).where(Riwayat.sumber == sumber))}
    masuk = lewat = 0
    for b in baris:
        nim = str(b.get("nim") or "").strip()
        p1, p2 = sah(b.get("penguji1")), sah(b.get("penguji2"))
        if not nim or not p1 or not p2 or p1 == p2:
            lewat += 1
            continue
        r = ada.get(nim)
        if r is None:
            r = Riwayat(sumber=sumber, nim=nim, penguji1=p1, penguji2=p2)
            s.add(r)
            ada[nim] = r
            masuk += 1
        r.penguji1, r.penguji2 = p1, p2
        # Everything besides the examiners only fills a gap, never empties one. The tabs
        # do not carry the same columns: the published one has no KK at all, and letting
        # it overwrite would erase what the earlier tab knew about the same student.
        r.kk = (b.get("kk") or None) or r.kk
        r.pemb1 = sah(b.get("pemb1")) or r.pemb1
        r.pemb2 = sah(b.get("pemb2")) or r.pemb2
        r.tanggal = b.get("tanggal") or r.tanggal
    return masuk, lewat


def _sidang(s, kecuali_periode: int | None = None) -> list[tuple[str | None, str, str]]:
    """Every past sitting as (kk, penguji1, penguji2), imported and self-made alike.

    The current period is excluded by id. Reading a schedule as its own history would let
    the first draft justify itself on the second solve, which is the sort of loop nobody
    notices until the same two people have examined together nine semesters running.
    """
    out = [(r.kk, r.penguji1, r.penguji2) for r in s.scalars(select(Riwayat))]
    q = select(Mahasiswa.kk, Jadwal.penguji1, Jadwal.penguji2).where(
        Mahasiswa.id == Jadwal.mahasiswa_id)
    if kecuali_periode is not None:
        q = q.where(Jadwal.periode_id != kecuali_periode)
    out += [(kk, a, b) for kk, a, b in s.execute(q) if a and b]
    return out


def pasangan(s, kecuali_periode: int | None = None) -> Counter:
    """C6. How often each unordered pair of examiners has sat together."""
    return Counter(tuple(sorted((a, b))) for _, a, b in _sidang(s, kecuali_periode))


def pasangan_berbobot(s, kecuali_periode: int | None = None) -> dict[tuple, int]:
    """C6 with recency: the same pairs, weighted so a recent semester counts for more.

    Bu Lathifah asked for this directly, "yang paling baru lebih berbobot" (TANYA-24,
    48:23). The ordering it needs comes from periode.id, which only exists for periods
    this system ran itself.

    Imported history sits at the bottom on purpose. It has no usable date at all: the
    real file's TGL column holds a bare day of the month, 14 or 10 or 9, with no month
    and no year. So it cannot be ordered against anything and it is older than every
    period the system has run, which makes weight 1 both the safe answer and the true one.

    Today this returns the same numbers a plain count would: there is exactly one source
    and no self-made period yet. It starts to matter at the second semester, and it is
    written now so that nobody has to remember to write it then.
    """
    dari_periode: dict[int, list[tuple]] = {}
    q = select(Jadwal.periode_id, Jadwal.penguji1, Jadwal.penguji2)
    if kecuali_periode is not None:
        q = q.where(Jadwal.periode_id != kecuali_periode)
    for pid, a, b in s.execute(q):
        if a and b:
            dari_periode.setdefault(pid, []).append(tuple(sorted((a, b))))

    bobot: dict[tuple, int] = {}
    for p in [tuple(sorted((r.penguji1, r.penguji2))) for r in s.scalars(select(Riwayat))]:
        bobot[p] = bobot.get(p, 0) + 1
    # Oldest period gets 2, the next 3, and so on: always above the imported floor of 1,
    # and always below whatever comes after it.
    for n, pid in enumerate(sorted(dari_periode), start=2):
        for p in dari_periode[pid]:
            bobot[p] = bobot.get(p, 0) + n
    return bobot


def cadangan(s, kk: str | None, kecuali: set[str], dikenal: set[str],
             batas: int = 4, kecuali_periode: int | None = None) -> list[str]:
    """C2. Stand-in candidate examiners for a student whose columns are empty.

    Ranked by how often they have examined in this KK, because frequency is the only
    signal the history carries about who is willing and qualified to examine this
    material.

    Strictly inside the KK, and empty when the KK has no history or did not parse. The
    obvious generosity here, widening to the whole faculty when a KK is thin, was
    deliberately not written: it would quietly hand a student an examiner from an
    unrelated field, and it would look exactly like a rule working. A student nobody can
    staff from their own KK is a decision for the admin, not a gap for us to paper over.

    Returns more than the two the solver needs. Handing it exactly two would leave it no
    room to satisfy C3 (Examiner 1 must hold a rank) or C10 (nobody in two places at
    once), and it would refuse a student the history could have saved.
    """
    if not kk:
        return []
    hitung: Counter = Counter()
    for k, a, b in _sidang(s, kecuali_periode):
        if k != kk:
            continue
        hitung[a] += 1
        hitung[b] += 1
    urut = [d for d, _ in hitung.most_common()
            if d in dikenal and d not in kecuali]
    return urut[:batas]


if __name__ == "__main__":
    from .db import SessionLocal, init_db, pakai_db_uji
    print(f"basis data uji: {pakai_db_uji('riwayat')}")
    init_db()

    from sqlalchemy import delete
    with SessionLocal() as s:
        s.execute(delete(Riwayat))
        s.commit()

        # Bentuk aslinya: satu berkas, tiga tab berisi jadwal yang sama pada tahap
        # penyuntingan berbeda. Tab kedua memuat NIM yang sama dengan penguji yang sudah
        # diralat, dan satu baris yang pengujinya masih "-".
        tab1 = [{"nim": "1", "kk": "CITI", "penguji1": "AAA", "penguji2": "BBB"},
                {"nim": "2", "kk": "CITI", "penguji1": "AAA", "penguji2": "CCC"},
                {"nim": "3", "kk": "SEAL", "penguji1": "DDD", "penguji2": "EEE"}]
        tab2 = [{"nim": "1", "kk": "CITI", "penguji1": "AAA", "penguji2": "BBB"},
                {"nim": "2", "kk": "CITI", "penguji1": "AAA", "penguji2": "BBB"},
                {"nim": "4", "kk": "CITI", "penguji1": "-", "penguji2": ""}]
        masuk, lewat = impor(s, "Ganjil 2425", tab1)
        assert (masuk, lewat) == (3, 0), (masuk, lewat)
        masuk, lewat = impor(s, "Ganjil 2425", tab2)
        s.commit()
        assert (masuk, lewat) == (0, 1), (masuk, lewat)

        # Inti soalnya: tiga tab yang sama tidak boleh melipatgandakan pasangan, dan
        # ralat di tab terakhir yang menang.
        pas = pasangan(s)
        assert pas[("AAA", "BBB")] == 2, pas
        assert ("AAA", "CCC") not in pas, "ralat di tab berikutnya harus menimpa"
        assert sum(pas.values()) == 3, pas

        dikenal = {"AAA", "BBB", "CCC", "DDD", "EEE", "FFF"}
        # Pembimbing sendiri tidak boleh muncul sebagai cadangan (C11).
        c = cadangan(s, "CITI", kecuali={"AAA"}, dikenal=dikenal)
        assert c[0] == "BBB", c
        assert "AAA" not in c, c
        # KK tanpa riwayat tidak dipaksakan. Mengambil penguji dari KK lain akan
        # terlihat seperti aturan yang bekerja, padahal itu tebakan.
        assert cadangan(s, "DSIS", kecuali=set(), dikenal=dikenal) == []
        assert cadangan(s, None, kecuali=set(), dikenal=dikenal) == []
        # Kode yang tidak ada di master dosen tidak pernah diusulkan.
        assert cadangan(s, "CITI", kecuali=set(), dikenal={"BBB"}) == ["BBB"]

        # C6 dengan bobot kebaruan. Tanpa periode yang sudah selesai, hasilnya sama
        # dengan hitungan biasa, dan itu memang keadaan hari ini.
        assert pasangan_berbobot(s) == dict(pasangan(s)), pasangan_berbobot(s)

    print("OK, riwayat: tab ganda tidak melipatgandakan pasangan, cadangan C2 keluar")
