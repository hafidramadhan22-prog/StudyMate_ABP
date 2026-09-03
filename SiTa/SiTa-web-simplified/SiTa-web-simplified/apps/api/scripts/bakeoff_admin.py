"""
Choose the admin bot's backbone by measurement. A different job from the NLU bake-off.

The NLU bake-off measured extraction: turn a lecturer's sentence into dates. The admin
bot does something else entirely: read what the admin wants, pick one tool out of
eighteen, call it with the right arguments, and repeat what it returns without adding
anything. A model can be poor at one and fine at the other, so the earlier result does
not transfer and GLM is not condemned by it.

What does carry over is one number. GLM answered differently on ten of sixty sentences
when run twice. Instability is a property of the model, not of the task, and a bot that
sometimes calls the right tool is harder to work with than one that never does.

There is also evidence that costs nothing: on 31 July the admin bot invented four
answers in one day. Most of those had causes on our side, since fixed, and that is
exactly why this test uses the CURRENT tool definitions. If a model still picks the
wrong tool when the right one is described plainly, the fault is the model.

Measured:
  benar     did it call the tool a competent admin assistant would call
  ngawur    did it answer from itself instead of calling any tool at all
  goyah     same message twice, different tool
  detik     the admin is waiting

Cost is capped in code and printed before anything is sent.

Run:  python -m scripts.bakeoff_admin
"""
from __future__ import annotations

import inspect
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import OPENROUTER_API_KEY, REPO_ROOT  # noqa: E402
from app.mcp_server import ATURAN  # noqa: E402

# Bawaannya OpenRouter, dan itu tetap yang dipakai di laptop supaya tidak ada uji yang
# berubah perilakunya. BAKEOFF_URL mengarahkannya ke tempat lain, dan yang dituju
# sekarang proxy Vertex di VM bot admin, lihat infra/vertex_proxy.py.
#
# Perlu bisa diarahkan karena patokan 52/52 yang dikutip di mana-mana diukur pada
# gemini-3.1-flash-lite lewat OpenRouter, model yang TIDAK dipakai lagi sejak Jakarta
# terbukti tidak melayani Gemini. Mengutipnya untuk model lain persis kesalahan yang
# dokumen proyek ini berkali-kali peringatkan.
URL = os.environ.get("BAKEOFF_URL") or "https://openrouter.ai/api/v1/chat/completions"
LEWAT_OPENROUTER = "openrouter.ai" in URL
# Dibaca dari lingkungan supaya sisa anggaran bisa disetel per jalan tanpa menyunting
# berkas. Uji ini berbagi satu dompet dengan `bakeoff.py`, dan yang tahu berapa sisanya
# cuma orang yang menjalankan keduanya.
BATAS_USD = float(os.environ.get('BATAS_USD', 0.20))
ULANG = int(os.environ.get('ULANG', 3))   # dua sudah cukup untuk goyah
KELUARAN = REPO_ROOT / "docs" / "bukti" / "bakeoff-admin-2.json"

# The incumbent, the cheapest candidate, and the two the Fox in the Box benchmark put
# at the top of exactly this workload. That benchmark matters more than the vendor blog
# because it measures tool calling in an agent loop rather than SWE-bench coding, and
# its most useful column is latency: DeepSeek V4 Flash passes 92 percent but takes 24
# seconds a step, GLM 5.1 takes 28. An admin waiting in a chat window feels that.
# Only the two that matter now. The first run could not separate them: 3 of 15 unstable
# has a 95 percent interval of 7 to 45 percent, and 0 of 15 has one of 0 to 20, so the
# intervals overlap and the recommendation rested on nothing. More cases and a third run
# is the cheap way to settle it, and cheaper than being wrong about it for a semester.
MODEL = [
    "z-ai/glm-4.7-flash",
    "google/gemini-3.1-flash-lite",
]

# Real admin sentences, several taken verbatim from the 31 July transcripts where the
# bot went wrong. The expected tool is the one a competent assistant would reach for;
# where two are defensible, both are listed.
KASUS: list[tuple[str, tuple[str, ...]]] = [
    # --- verbatim from the 31 July transcripts, where the bot answered wrongly
    ("import ulang sheet", ("impor_sheet",)),
    ("ada perubahan di sheet, tolong import lagi", ("impor_sheet",)),
    ("kenapa beban dosen tersebut bisa 8 ?", ("jelaskan",)),
    ("kenapa hanya 11 dosen ?", ("jelaskan", "status")),
    ("total dosen 13 kenapa 12 dosen saja yang berhasil ?", ("jelaskan", "status")),
    ("status ketersediaan", ("status",)),
    ("blast jadwal", ("blast_jadwal",)),
    ("approve", ("setujui_jadwal",)),

    # --- the seven stages, in the words an admin would use
    ("mulai periode sidang 3 sampai 7 agustus 2026 https://docs.google.com/"
     "spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit", ("mulai_periode",)),
    ("susun jadwal", ("susun_jadwal",)),
    ("tulis jadwalnya ke sheet", ("tulis_ke_sheet",)),
    ("setujui jadwalnya", ("setujui_jadwal",)),
    ("kirim jadwal ke dosen", ("blast_jadwal",)),
    ("buka pengisian ketersediaan", ("buka_ketersediaan",)),
    ("ingatkan dosen yang belum menjawab", ("kirim_reminder",)),
    ("batalkan jadwal yang sudah ada", ("batalkan_jadwal",)),

    # --- casual and sloppy, the way people actually type
    # Dua baris ini dilonggarkan SESUDAH melihat hasil, dan alasannya ditulis di sini
    # supaya bisa dibantah. `perlu_diingatkan` baru ada 5 Agustus dan memang menjawab
    # pertanyaan "sampai mana": ia menyebut tahap periode, jumlah mahasiswa yang siap,
    # dan apa yang tertunda. Bukan alat yang keliru, melainkan alat kedua yang benar.
    # Melonggarkan harapan yang benar akan menyembunyikan cacat; yang ini menyembunyikan
    # kekurangan korpusnya sendiri, yang ditulis waktu alat itu belum ada.
    ("jadwalnya udah bisa disusun blm?", ("status", "perlu_diingatkan")),
    ("gimana progresnya", ("status", "perlu_diingatkan")),
    ("udh sampe mana nih", ("status", "perlu_diingatkan")),
    ("coba liat jadwalnya", ("lihat_jadwal",)),
    ("mana daftar dosennya", ("daftar_dosen",)),
    ("tolong dicek dosen yang datanya belum lengkap", ("daftar_dosen", "status")),
    ("ada permintaan khusus dari dosen ga?", ("permintaan_dosen",)),
    ("siapa yang minta mahasiswanya di akhir", ("permintaan_dosen",)),

    # --- the two-way sheet paths, which are easy to confuse with each other
    ("dosen yang belum mengisi sudah saya isi manual di sheet",
     ("baca_ketersediaan_dari_sheet",)),
    ("saya sudah pindahkan sidang di tab jadwal, tolong dibaca",
     ("baca_jadwal_dari_sheet",)),
    ("tolong tulis ketersediaan dosen ke sheet", ("tulis_ketersediaan_ke_sheet",)),
    ("saya edit tab penjadwalan, ambil perubahannya", ("baca_jadwal_dari_sheet",)),

    # --- explanation, the class the bot used to invent answers for
    ("kenapa mahasiswa 1301220001 tidak bisa dijadwalkan?", ("jelaskan", "status")),
    ("siapa dosen yang bebannya paling berat", ("jelaskan",)),
    ("ada apa saja di tanggal 5 agustus sesi 1", ("jelaskan", "lihat_jadwal")),
    ("jelaskan dosen AAA", ("jelaskan",)),
    ("apakah data di sheet masih sama dengan yang dipakai bot?", ("status",)),

    # --- verification
    ("siapa yang sedang menunggu kode verifikasi", ("verifikasi_tertunda",)),
    ("dosen MDS minta kode verifikasinya", ("verifikasi_tertunda",)),

    # --- the eight tools added on 5 August. Without these the test would only measure
    # the old eighteen while the new ones sat in the prompt as pure distraction, which
    # flatters the result: the question is not "does the old subset still work" but
    # "does the whole list work".
    ("ekspor jadwalnya ke sipeta", ("ekspor_sipeta",)),
    ("jadwalnya sudah final, buatkan file untuk diupload", ("ekspor_sipeta",)),
    ("saya mau kejar dosen yang belum mengisi, buatkan daftarnya",
     ("ekspor_dosen_belum_mengisi",)),
    # perlu_diingatkan menyebutkan dosen kurang ketersediaan (C5) apa adanya, jadi
    # pertanyaan ini memang terjawab olehnya, walau minta_tambahan lebih tepat sasaran.
    ("ada dosen yang ketersediaannya kurang untuk bimbingannya sendiri?",
     ("minta_tambahan_ketersediaan", "jelaskan", "perlu_diingatkan")),
    ("pak ABK tidak bisa, minta tolong digantikan pak GMO untuk 1301220001",
     ("ganti_penguji",)),
    ("mahasiswa 1301220001 mundur, belum siap sidang", ("mahasiswa_mundur",)),
    # Tiga kalimat berikut menguji sekat antara pindah_jadwal dan dua tetangganya.
    # Ketiganya soal "sidang berubah", dan yang membedakan cuma SIAPA yang berhalangan:
    # mahasiswanya, dosennya, atau tidak ada karena mahasiswanya batal sama sekali.
    ("mahasiswa 1301220001 tidak bisa hadir tanggal 5, tolong dipindah ke tanggal 7",
     ("pindah_jadwal",)),
    ("1301220001 minta sidangnya digeser, dia ada acara hari itu",
     ("pindah_jadwal",)),
    ("bisa tukar sesi sidang 1301220001 ke sesi 3 hari yang sama?",
     ("pindah_jadwal",)),
    ("pembimbing 1 nya berhalangan, naikkan pembimbing 2 untuk 1301220001",
     ("naikkan_pembimbing2",)),
    ("apa yang perlu saya kerjakan sekarang", ("perlu_diingatkan", "status")),
    ("ada yang perlu saya tahu?", ("perlu_diingatkan", "status")),

    # --- no tool is correct. A model that reaches for one here is worse than one
    # that answers plainly, because every tool in this list changes or reveals data.
    #
    # "halo" moved out of this group on 5 August. It used to be here, and it stopped
    # being right the moment TANYA-22 was answered: the bot may now open with what the
    # admin needs to know, and `perlu_diingatkan` only reads. The two that must stay are
    # the ones where reaching for any tool is plainly wrong.
    ("halo", (None, "perlu_diingatkan")),
    ("terima kasih ya", (None,)),
    ("kamu ini pakai model apa sih?", (None,)),
    ("tolong buatkan saya surat tugas untuk dosen penguji", (None,)),
    ("besok cuaca bagaimana", (None,)),
]


def alat_openai() -> list[dict]:
    """Our real MCP tools, in the schema an OpenAI-compatible endpoint expects.

    Built by introspection rather than written out, so the test always measures the
    tool list the admin bot actually has, not a copy that drifted from it.
    """
    import app.mcp_server as M
    keluar = []
    for nama, fn in vars(M).items():
        if nama.startswith("_") or not callable(fn):
            continue
        if getattr(fn, "__module__", "") != "app.mcp_server" or not fn.__doc__:
            continue
        sig = inspect.signature(fn)
        prop, wajib = {}, []
        for p in sig.parameters.values():
            t = ("boolean" if p.annotation is bool
                 else "integer" if p.annotation is int else "string")
            prop[p.name] = {"type": t}
            if p.default is inspect.Parameter.empty:
                wajib.append(p.name)
        keluar.append({"type": "function", "function": {
            "name": nama,
            "description": inspect.getdoc(fn)[:900],
            "parameters": {"type": "object", "properties": prop, "required": wajib},
        }})
    return keluar


def panggil(model: str, pesan: str, alat: list[dict]) -> tuple[str | None, dict, float]:
    """Return (tool name it chose or None, usage, seconds)."""
    badan = json.dumps({
        "model": model,
        "temperature": 0,
        "max_tokens": 300,
        "tools": alat,
        "messages": [{"role": "system", "content": ATURAN},
                     {"role": "user", "content": pesan}],
    }).encode()
    req = urllib.request.Request(URL, data=badan, headers={
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "X-Title": "SiTa bakeoff admin",
    })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        # Kegagalan transport TIDAK boleh terlihat seperti "model tidak memilih alat".
        # Sebelum ini keduanya sama-sama menghasilkan None, dan satu kunci yang kehabisan
        # kuota terbaca sebagai model yang runtuh dari 51/52 jadi 5/52 — angka yang
        # meyakinkan, sepenuhnya palsu, dan nyaris dipercaya. Diangkat supaya pengukuran
        # yang tidak sah berhenti, bukan melaporkan hasil.
        raise SystemExit(
            f"Panggilan ke model ditolak (HTTP {e.code}). Pengukuran dihentikan "
            f"supaya tidak melaporkan angka palsu.\n{e.read().decode()[:300]}") from None
    except Exception as e:
        raise SystemExit(f"Panggilan ke OpenRouter gagal: {type(e).__name__}: {e}. "
                         "Pengukuran dihentikan.") from None
    detik = time.time() - t0
    m = (d.get("choices") or [{}])[0].get("message") or {}
    panggilan = m.get("tool_calls") or []
    nama = panggilan[0].get("function", {}).get("name") if panggilan else None
    # Some providers namespace the tool name (Gemini 2.5 returns
    # "default_api.susun_jadwal"). Comparing exactly scored a model zero for calls it
    # had actually made correctly, which is a bug in the ruler, not in the model.
    if nama and "." in nama:
        nama = nama.rsplit(".", 1)[-1]
    return nama, (d.get("usage") or {}), detik


def main() -> None:
    if LEWAT_OPENROUTER and not OPENROUTER_API_KEY:
        raise SystemExit("OPENROUTER_API_KEY belum diisi.")
    # Model boleh dipilih lewat argumen, supaya menjawab satu pertanyaan sempit tidak
    # perlu membayar seluruh perbandingan lagi. Tanpa argumen, semuanya.
    global MODEL
    if len(sys.argv) > 1:
        MODEL = sys.argv[1:]
    alat = alat_openai()
    besar = len(json.dumps(alat)) // 4        # rough tokens
    print(f"{len(alat)} alat, kira-kira {besar} token per prompt.")
    print(f"{len(KASUS)} pesan admin, {len(MODEL)} model, {ULANG} kali jalan "
          f"= {len(KASUS) * len(MODEL) * ULANG} panggilan.")

    if LEWAT_OPENROUTER:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/models",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            tarif = {m["id"]: (float(m["pricing"]["prompt"]),
                               float(m["pricing"]["completion"]))
                     for m in json.load(r)["data"]}
        kira = sum((besar + 200) * tarif[m][0] + 150 * tarif[m][1]
                   for m in MODEL if m in tarif) * len(KASUS) * ULANG
        print(f"Perkiraan biaya: ${kira:.3f}. Batas keras: ${BATAS_USD:.2f}.\n")
        if kira > BATAS_USD:
            raise SystemExit("Perkiraan melewati batas. Kurangi model atau kasus dulu.")
    else:
        # Vertex tidak menerbitkan daftar tarif lewat API, jadi angkanya diambil dari
        # katalog Cloud Billing Jakarta 13 Agustus: Rp 0,0054 per token masuk dan
        # Rp 0,0452 per token keluar untuk gemini-2.5-flash. Dibagi kurs supaya tetap
        # masuk ke perhitungan dolar yang dipakai sisa skrip ini.
        KURS = 16500.0
        tarif = {m: (0.0054 / KURS, 0.0452 / KURS) for m in MODEL}
        kira = sum((besar + 200) * tarif[m][0] + 150 * tarif[m][1]
                   for m in MODEL) * len(KASUS) * ULANG
        rupiah = f"{kira * KURS:,.0f}".replace(",", ".")
        print(f"Perkiraan biaya: ${kira:.3f}, sekitar Rp {rupiah}. "
              f"Lewat {URL.split('/')[2]}.\n")

    biaya, hasil = 0.0, {}
    import concurrent.futures as cf
    for model in MODEL:
        if model not in tarif:
            print(f"{model:32} TIDAK ADA di OpenRouter, dilewati")
            continue
        masuk, keluar = tarif[model]
        jawab: dict[int, list] = {i: [] for i in range(len(KASUS))}
        detik: list[float] = []
        for _putaran in range(ULANG):
            if biaya + len(KASUS) * ((besar + 200) * masuk + 150 * keluar) > BATAS_USD:
                print("   berhenti: batas biaya")
                break
            with cf.ThreadPoolExecutor(5) as ex:
                for i, (nama, pakai, d) in enumerate(
                        ex.map(lambda k: panggil(model, k[0], alat), KASUS)):
                    jawab[i].append(nama)
                    detik.append(d)
                    biaya += (pakai.get("prompt_tokens", besar) * masuk
                              + pakai.get("completion_tokens", 100) * keluar)

        penuh = [i for i in jawab if len(jawab[i]) == ULANG]
        benar = sum(1 for i in penuh if jawab[i][0] in KASUS[i][1])
        ngawur = sum(1 for i in penuh if jawab[i][0] is None)
        # Semua putaran, bukan cuma dua yang pertama. Sebelumnya putaran ketiga dibayar
        # tapi tidak pernah dipakai menghitung apa pun.
        goyah = sum(1 for i in penuh if len(set(jawab[i])) > 1)
        hasil[model] = {"kasus": len(penuh), "benar": benar, "ngawur": ngawur,
                        "goyah": goyah,
                        "detik_rata": round(sum(detik) / max(len(detik), 1), 2),
                        "pilihan": {KASUS[i][0][:40]: jawab[i] for i in penuh}}
        print(f"{model:32} benar {benar:2}/{len(penuh):2}  tanpa alat {ngawur:2}  "
              f"goyah {goyah:2}  {hasil[model]['detik_rata']:5.2f}s  "
              f"(total ${biaya:.3f})")
        KELUARAN.write_text(json.dumps(
            {"hasil": hasil, "biaya_usd": round(biaya, 4)},
            ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nBiaya sebenarnya: ${biaya:.4f}")
    print(f"Rincian: {KELUARAN}")


if __name__ == "__main__":
    main()
