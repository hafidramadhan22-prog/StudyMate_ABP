"""
Check the four things DOC_STANDARD promises, because promises nobody can check rot.

Three of its rules went unfollowed from the day the standard was written, 27 July 2026,
until 11 August. Not through carelessness: nothing ever compared the documents against
the rules, so nothing ever said so. That is what this script is for.

It REPORTS and never fixes. Automatically rewriting prose is how sentences nobody has
read end up in a document that people trust.

Run: python -m scripts.periksa_dokumen
Exit code 1 when anything fails, so it can gate a commit later if the team wants it.
"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[3]
DOCS = AKAR / "docs"
LUAR = [AKAR / "README.md", AKAR / "CLAUDE.md"]

# Indonesian function words. Crude on a single word, reliable on prose, and it is the
# same test that found the drift in the first place.
ID = re.compile(r"\b(yang|dengan|tidak|sudah|karena|jadi|untuk|bukan|adalah|dari)\b", re.I)

# Indonesian that is supposed to be there, with the rule that allows it.
DIKECUALIKAN = {
    "MESSAGE_CORPUS.md": "verbatim bot wording (rule 5)",
    "TOOLS.md": "Function column, lifted from tool docstrings",
}


def _baris(p: Path) -> list[tuple[int, str]]:
    return list(enumerate(io.open(p, encoding="utf-8").read().split("\n"), 1))


def em_dash() -> list[str]:
    """Rule 7. No em-dash anywhere we write."""
    salah = []
    for p in sorted(DOCS.glob("*.md")) + LUAR:
        for n, baris in _baris(p):
            if "—" in baris:
                salah.append(f"{p.name}:{n} em-dash")
    return salah


def bahasa() -> list[str]:
    """Section 1. docs/ is English, with the exceptions above.

    A quoted Indonesian sentence inside English prose is fine and common: it is how a
    lecturer's actual words get recorded. So a line only counts as a violation when the
    Indonesian sits OUTSIDE quotation marks and outside a code span.
    """
    salah = []
    for p in sorted(DOCS.glob("*.md")):
        if p.name in DIKECUALIKAN:
            continue
        for n, baris in _baris(p):
            telanjang = re.sub(r'"[^"]*"|`[^`]*`|\*\*[^*]*\*\*', " ", baris)
            kena = ID.findall(telanjang)
            if len(kena) >= 2:          # dua kata fungsi = prosa, bukan istilah
                salah.append(f"{p.name}:{n} Indonesian prose: {baris.strip()[:60]}")
    return salah


def terdaftar() -> list[str]:
    """Section 2. Every document in docs/ appears in the document-set table."""
    std = (DOCS / "DOC_STANDARD.md").read_text(encoding="utf-8")
    return [f"docs/{p.name} is not listed in DOC_STANDARD section 2"
            for p in sorted(DOCS.glob("*.md")) if p.name not in std]


def berkas_disebut() -> list[str]:
    """Rule 2. Every changelog entry from v4.16 on names the files it touched.

    Deliberately not applied to older entries: rule 1 forbids editing them, and adding a
    file list after the fact would be exactly that.
    """
    teks = (DOCS / "DEVELOPMENT_PLAN.md").read_text(encoding="utf-8")
    blok = re.split(r"^### v", teks, flags=re.M)[1:]
    salah = []
    for b in blok:
        m = re.match(r"(\d+\.\d+)", b)
        if not m:
            continue
        v = tuple(int(x) for x in m.group(1).split("."))
        if v >= (4, 16) and "**Files:**" not in b:
            salah.append(f"changelog v{m.group(1)} does not list the files it touched")
    return salah


if __name__ == "__main__":
    semua = []
    for nama, fn in (("rule 7, em-dash", em_dash),
                     ("section 1, language", bahasa),
                     ("section 2, document set", terdaftar),
                     ("rule 2, files listed", berkas_disebut)):
        salah = fn()
        print(f"{'OK  ' if not salah else 'FAIL'}  {nama}"
              f"{'' if not salah else f' ({len(salah)})'}")
        semua += salah

    for x in semua[:25]:
        print(f"       {x}")
    if len(semua) > 25:
        print(f"       ... and {len(semua) - 25} more")

    if semua:
        print(f"\n{len(semua)} findings. This script reports; fixing prose is a human job.")
    sys.exit(1 if semua else 0)
