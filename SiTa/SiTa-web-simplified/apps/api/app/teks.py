"""
One rule for shortening a list, because eighteen copies of it disagreed.

Every report here caps its lists so a Telegram message stays readable, and every cap
used to be a bare slice. A slice is silent: the admin sees ten names under a heading
that says eleven, and has no way to know whether the eleventh is missing from the list
or missing from the system.

That is not a cosmetic difference. Asked why a blast covered 11 lecturers, the admin bot
counted the ten names it could see, could not reconcile them with the eleven claimed,
and filled the gap with an invented explanation. The model was given a contradiction and
did what models do with contradictions.

So: a shortened list always says how much it left out.
"""
from __future__ import annotations

from collections.abc import Iterable


def daftar(item: Iterable, batas: int = 10, pemisah: str = ", ") -> str:
    """Inline list, e.g. "AAA, BBB, CCC dan 4 lagi"."""
    x = [str(i) for i in item]
    if len(x) <= batas:
        return pemisah.join(x)
    return pemisah.join(x[:batas]) + f" dan {len(x) - batas} lagi"


def baris(item: Iterable, batas: int = 10, awalan: str = "- ") -> list[str]:
    """Bullet list as lines, with a final line naming what was left out."""
    x = [str(i) for i in item]
    keluar = [f"{awalan}{i}" for i in x[:batas]]
    if len(x) > batas:
        keluar.append(f"{awalan}...dan {len(x) - batas} lagi")
    return keluar


if __name__ == "__main__":
    assert daftar(["A", "B"]) == "A, B"
    assert daftar([str(i) for i in range(12)], batas=10).endswith("dan 2 lagi")
    assert daftar([], batas=3) == ""
    # The boundary is where a silent slice hides exactly one item, which is the case
    # that produced the invented answer.
    assert daftar(list("ABCDEFGHIJK"), batas=10) == "A, B, C, D, E, F, G, H, I, J dan 1 lagi"
    assert daftar(list("ABCDEFGHIJ"), batas=10) == "A, B, C, D, E, F, G, H, I, J"
    assert baris(["x", "y"], batas=1) == ["- x", "- ...dan 1 lagi"]
    assert baris(["x"], batas=1) == ["- x"]
    print("OK, uji pemendekan daftar lulus")
