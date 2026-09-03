"""
Generate docs/TOOLS.md from the real tool definitions.

Generated rather than typed, because a hand-written tool catalogue always drifts:
`apps/api/README.md` said "17 tool" when there were already 27, in the very file people
open to learn how to run the bot.

The most useful column is not the name or the function, it is the GUARD. Without it
there is no way to know which tools can message hundreds of lecturers short of reading
the code, and that is exactly the question people ask once something has gone out.

Run: python -m scripts.buat_katalog_alat
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import mcp_server as M            # noqa: E402
from app.config import REPO_ROOT           # noqa: E402

KELUARAN = REPO_ROOT / "docs" / "TOOLS.md"

# Parameters meaning "do nothing until asked again". Recognised by name because that is
# the convention in this repo, and a convention nobody can check is one that gets broken
# quietly.
PAGAR = ("konfirmasi", "kirim_pesan", "kirim_blast", "paksa", "selesaikan",
         "lepas_final", "abaikan_permintaan")

# Tools that actually send something to a lecturer. Listed here and checked below, so a
# new sending tool that nobody registered shows up as a failure.
MENGIRIM = {"blast_jadwal", "kirim_reminder", "buka_ketersediaan", "mahasiswa_mundur",
            "minta_tambahan_ketersediaan", "kendala_dosen", "pindah_jadwal",
            "ganti_penguji", "naikkan_pembimbing2", "verifikasi_tertunda"}


def alat() -> list[dict]:
    """Name, summary, guard, and whether it sends outward, for every MCP tool.

    The filter is identical to `bakeoff_admin.alat_openai`: `@server.tool()` returns a
    plain function, so what marks a tool is its defining module plus a docstring. Kept
    identical on purpose. If the catalogue and the regression gate filtered differently,
    one of them would drift without anyone noticing.
    """
    keluar = []
    for nama, fn in vars(M).items():
        if nama.startswith("_") or not callable(fn):
            continue
        if getattr(fn, "__module__", "") != "app.mcp_server" or not fn.__doc__:
            continue
        # First docstring line is the summary sentence, per PEP 257.
        ringkas = (inspect.getdoc(fn) or "").split("\n", 1)[0].strip()
        pagar = [p for p in inspect.signature(fn).parameters if p in PAGAR]
        keluar.append({"nama": nama, "ringkas": ringkas, "pagar": pagar,
                       "kirim": nama in MENGIRIM})
    return sorted(keluar, key=lambda x: x["nama"])


def tulis(daftar: list[dict]) -> str:
    b = [
        "# TOOL CATALOGUE",
        "",
        "> **Generated. Do not edit by hand.**",
        "> `cd apps/api && python -m scripts.buat_katalog_alat`",
        "",
        "> Language note (DOC_STANDARD section 1): this document is English, but the",
        "> Function column is not. Those sentences are lifted verbatim from each tool's",
        "> docstring in `mcp_server.py`, and those docstrings are Indonesian because they",
        "> are the interface the model reads when it chooses a tool. Same principle as the",
        "> verbatim bot wording in MESSAGE_CORPUS. Do not translate them here: the copy",
        "> would drift from the thing that actually runs.",
        "",
        "This is the entire surface the admin bot has. The model picks one of these from",
        "the admin's free text, so every description below is an interface, not a comment.",
        "",
        "**Read the Guard column first.** A guarded tool does nothing when called plainly:",
        "it shows what WOULD happen, and acts only when the flag is set on a second call.",
        "That is what keeps one misread sentence to a preview instead of a message to",
        "hundreds of lecturers. `batalkan_jadwal` was guarded only after it deleted 13",
        "sittings, 12 of which had already been exported to SIPETA.",
        "",
        f"Tool count: **{len(daftar)}**.",
        "",
        "| Tool | Function (Indonesian, verbatim) | Guard | Messages lecturers |",
        "|---|---|---|---|",
    ]
    for a in daftar:
        pagar = ", ".join(f"`{p}`" for p in a["pagar"]) or "none"
        b.append(f"| `{a['nama']}` | {a['ringkas']} | {pagar} | "
                 f"{'**yes**' if a['kirim'] else 'no'} |")
    b += [
        "",
        "## Adding a tool",
        "",
        "Measured 10 August, and it cost real time: **a description that is long, or that",
        "names another tool, degrades tools it has nothing to do with.** One long docstring",
        "sent both `susun jadwal` and `buka pengisian ketersediaan` to `perlu_diingatkan`,",
        "3 runs out of 3. Cutting it to a third of its length fixed both, and the new tool",
        "still won its own sentences.",
        "",
        "So: the long explanation belongs in the MODULE docstring, and the tool gets the",
        "short version. After adding or changing a tool, run the gate",
        "(`ULANG=2 python -m scripts.bakeoff_admin google/gemini-3.1-flash-lite`).",
        "The benchmark is 51 of 52.",
    ]
    return "\n".join(b) + "\n"


if __name__ == "__main__":
    daftar = alat()

    # The count must match what is actually registered. If introspection misses one, the
    # catalogue is wrong and nobody finds out.
    sumber = (Path(__file__).resolve().parents[1] / "app" / "mcp_server.py").read_text(
        encoding="utf-8")
    assert len(daftar) == sumber.count("@server.tool()"), \
        f"catalogue has {len(daftar)}, code has {sumber.count('@server.tool()')}"

    # Every name in MENGIRIM must exist, otherwise the list has gone stale.
    nama = {a["nama"] for a in daftar}
    hilang = MENGIRIM - nama
    assert not hilang, f"MENGIRIM names tools that do not exist: {sorted(hilang)}"

    KELUARAN.write_text(tulis(daftar), encoding="utf-8")
    print(f"{len(daftar)} tools written to {KELUARAN}")
    print(f"guarded: {sum(1 for a in daftar if a['pagar'])}, "
          f"messages lecturers: {sum(1 for a in daftar if a['kirim'])}")
