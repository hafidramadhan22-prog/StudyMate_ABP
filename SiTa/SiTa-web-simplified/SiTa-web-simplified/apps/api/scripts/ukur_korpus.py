"""
Measure the rule-based parser against the real lecturer answers.

The corpus is the availability form Pak Rifki pointed at in the 28 July meeting (54:10):
"Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx", sheet Form1, 877 responses.
Real sentences written by real lecturers, which is worth more than any example we invent.

Two numbers come out, and they answer two different questions.

Accuracy: how much of a lecturer's answer the rules understand without a model.

Privacy: the same figure read the other way. Anything the rules handle never leaves the
machine, so "rules handle N percent" is also "N percent of lecturer messages are never
sent to any provider". That is the sentence that settles the cloud debate with a
measurement instead of an opinion.

Output goes to laporan_korpus.txt, which is gitignored because it quotes real answers.

Run:  python -m scripts.ukur_korpus
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.nlu.ketersediaan import urai  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WB = ROOT / "Form Pendataan Kesediaan Dosen Penguji dan Pembimbing.xlsx"

# Any other export of the same form can be measured by passing its path:
#
#     python -m scripts.ukur_korpus "Ketersediaan 2526-1.xlsx"
#
# Bu Lathifah asked for exactly this at the 4 August meeting (2:01): try it on HER file,
# because "biasanya enggak semua dosen ngasih bahasa baku". Our corpus is a different
# period, so the figure it produces is about lecturers in general and not about the
# people whose answers will actually arrive this semester. The tab and the column are
# found the same way, so a fresh export needs no code change, only the path.

# The form spans several sidang periods, so measure against a window wide enough that
# no real date is clipped. We are measuring parsing, not period fit.
MULAI, SELESAI = date(2023, 1, 1), date(2027, 12, 31)

PREFIX_KETERSEDIAAN = "konfirmasi waktu sebagai pembimbing atau penguji"


def ambil(berkas: Path | None = None) -> list[str]:
    berkas = berkas or WB
    if not berkas.exists():
        raise SystemExit(f"Berkas tidak ada: {berkas}")
    wb = openpyxl.load_workbook(berkas, read_only=True, data_only=True)
    # "Form1" in our export; any other single-tab export is taken as it comes, so a
    # fresh file from the admin needs no code change.
    ws = wb["Form1"] if "Form1" in wb.sheetnames else wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    hdr = list(next(it))
    kol = [i for i, h in enumerate(hdr)
           if h and " ".join(str(h).lower().split()).startswith(PREFIX_KETERSEDIAAN)]
    out = []
    for r in it:
        for i in kol:
            if i < len(r) and r[i] not in (None, ""):
                v = " ".join(str(r[i]).split())
                if v:
                    out.append(v)
    wb.close()
    return out


def main() -> None:
    # A path on the command line measures that file instead. Bu Lathifah asked for
    # exactly this (meet 2:01): run it on HER file, because "biasanya enggak semua dosen
    # ngasih bahasa baku". Our corpus is a different period, so its figure describes
    # lecturers in general, not the people whose answers arrive this semester.
    berkas = Path(sys.argv[1]) if len(sys.argv) > 1 else WB
    if not berkas.exists():
        raise SystemExit(f"File korpus tidak ada: {berkas}")
    print(f"korpus: {berkas.name}")
    jawaban = ambil(berkas)
    bebas, oke, gagal = [], [], []
    for t in jawaban:
        h = urai(t, MULAI, SELESAI)
        (bebas if h.bebas else oke if h.tertangani else gagal).append((t, h))

    n = len(jawaban)
    n_rules = len(bebas) + len(oke)
    print(f"Korpus: {n} jawaban ketersediaan asli\n")
    print(f"  tanpa kendala (bebas)   {len(bebas):5}  {len(bebas)/n:6.1%}")
    print(f"  terurai oleh aturan     {len(oke):5}  {len(oke)/n:6.1%}")
    print(f"  perlu model             {len(gagal):5}  {len(gagal)/n:6.1%}")
    print(f"  {'-'*44}")
    print(f"  DITANGANI ATURAN        {n_rules:5}  {n_rules/n:6.1%}")
    print(f"\n  Artinya {n_rules/n:.0%} pesan dosen tidak pernah keluar dari mesin ini.")

    sebab = Counter(h.alasan_gagal or "tidak diketahui" for _, h in gagal)
    print("\nAlasan gagal terbanyak:")
    for s, c in sebab.most_common(5):
        print(f"  {c:4}  {s}")

    out = Path("laporan_korpus.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"{n} jawaban, {n_rules} ({n_rules/n:.1%}) ditangani aturan\n\n")
        f.write("=== PERLU MODEL ===\n")
        for t, h in gagal:
            f.write(f"- {t}\n    ({h.alasan_gagal})\n")
        f.write("\n=== TERURAI ATURAN ===\n")
        for t, h in oke:
            f.write(f"- {t}\n    -> {h.ringkas()}\n")
    print(f"\nRincian di {out} (gitignored, berisi kalimat asli dosen)")


if __name__ == "__main__":
    main()
