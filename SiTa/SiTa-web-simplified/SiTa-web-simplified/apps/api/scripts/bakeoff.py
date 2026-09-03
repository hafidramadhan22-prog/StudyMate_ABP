"""
Choose the NLU fallback model by measurement, on real lecturer sentences.

The current choice does not deserve the confidence it has. Gemini 2.5 Flash Lite was
picked on FIVE cases in one sitting. The earlier 60-case bake-off tested only local
models and used sentences we invented ("saya bisa Senin jam 10"), which is not what
lecturers write.

What we have now that we did not have then: 951 real answers, 242 of which the rules
cannot parse. Those 242 are exactly the population this model exists to serve, so they
are the only fair test set. The easy sentences never reach a model at all.

Dinilai terhadap kunci jawaban yang dibuat tangan (`buat_label_nlu.py`), karena sampai
12 Agustus berkas ini tidak pernah mengukur BENAR. Yang diukurnya cuma "menghasilkan JSON
yang terpakai", dan model yang mengarang tanggal dengan mantap lulus ujian itu dengan
nilai bagus.

  benar       cocok dengan kunci jawabannya
  sebagian    sebagian tanggal benar. Masih berguna, karena dikonfirmasi ke dosennya dulu
  MENGARANG   mengeluarkan tanggal untuk kalimat yang seharusnya ditolak. Paling
              berbahaya: dosen dijadwalkan di hari yang tidak pernah dia sebut
  TERBALIK    arahnya kebalikan dari maksud kalimatnya. Jawaban yang meleset menambah
              satu pesan; jawaban terbalik mendudukkan dosen di sidang yang dia tolak
  menyerah    mengembalikan kosong. BUKAN kegagalan, bot ini memang dirancang tidak menebak
  goyah       kalimat sama, dijalankan dua kali, skornya berbeda
  detik       183 dosen menunggu di ujung sana

Cost is capped in code, not estimated. Every response carries its token usage, the
running total is priced from OpenRouter's own table, and the run stops the moment it
would cross the ceiling. Nobody should have to trust an estimate written by the same
person who wrote the loop.

Run:  python -m scripts.bakeoff
"""
from __future__ import annotations

import json
import random
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import OPENROUTER_API_KEY, REPO_ROOT  # noqa: E402
from app.nlu.ketersediaan import _polaritas, urai  # noqa: E402
from app.nlu.model import INSTRUKSI, URL  # noqa: E402

# Delapan belas model, urut prioritas, karena anggaran habis dari bawah dan yang di atas
# harus sudah terjawab sebelum uang habis.
#
# Lima belas pertama ADA di Model Garden, jadi calon sungguhan. Iqbal memeriksanya
# sendiri di konsol 12 Agustus dan mengoreksi dugaan saya: Grok, MiniMax, dan Kimi ada
# di sana, dan Mistral yang tersedia Small 3.1 bukan 3.2.
#
# Tiga terakhir TIDAK ada di GCP dan ikut hanya karena murah. Gunanya satu: mengukur
# berapa yang kita korbankan dengan bertahan di full GCP.
MODEL = [
    "google/gemini-2.5-flash-lite",              # petahana NLU
    "google/gemini-3.1-flash-lite",              # petahana bot admin
    "qwen/qwen3-32b",                            # pilihan Pak Rifki
    "qwen/qwen3.5-9b",
    "google/gemma-4-31b-it",
    "meta-llama/llama-4-scout",
    "nvidia/nemotron-3-super-120b-a12b",
    "deepseek/deepseek-v4-flash-0731",
    "google/gemini-3.5-flash-lite",
    "minimax/minimax-m2.5",
    "mistralai/mistral-small-3.1-24b-instruct",
    "mistralai/mistral-medium-3",
    "z-ai/glm-5.2",                              # pernah gugur karena goyah, diuji ulang
    "moonshotai/kimi-k2",
    "x-ai/grok-4.3",
    "inclusionai/ling-3.0-flash",                # di luar GCP, pembanding
    "amazon/nova-lite-v1",                       # di luar GCP, pembanding
    "tencent/hunyuan-a13b-instruct",             # di luar GCP, pembanding
]

# Anggaran yang Iqbal berikan untuk putaran ini, dan dia minta dipakai sebanyak mungkin
# bukan disisakan. Uji NLU murah karena promptnya 400 token, jadi delapan belas model
# hanya menghabiskan sekitar $0,37; sisanya untuk uji bot admin yang promptnya 6.425
# token dan dua belas kali lebih mahal per model.
BATAS_USD = float(__import__("os").environ.get("BATAS_USD", 2.00))
JUMLAH = 40               # sentences drawn from the ones the rules cannot parse
ULANG = 2                 # same sentence twice, to see if the answer holds still
# A whole month, not a sidang week. The corpus spans several real periods and most of
# its sentences carry a bare day number ("15-19 tidak bisa", "Tgl 23-27"). Told the
# period was 3 to 14 August, a correct model returns nothing for those, and the first
# run scored that refusal as a failure. Every day number now falls inside the period, so
# what is measured is the parse rather than the calendar.
MULAI, SELESAI = date(2026, 8, 1), date(2026, 8, 31)
# Gitignored. It quotes the lecturer sentences verbatim, and those carry sick
# leave, hospital appointments and family reasons. Only the aggregate table is
# ever committed, and it is written by hand into docs.
KELUARAN = REPO_ROOT / "docs" / "bukti" / "bakeoff-hasil-2.json"


def harga() -> dict[str, tuple[float, float]]:
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/models",
        headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)["data"]
    return {m["id"]: (float(m["pricing"]["prompt"]),
                      float(m["pricing"]["completion"])) for m in d}


def kalimat_sulit(n: int) -> list[str]:
    """The sentences the rules give up on. Sampled with a fixed seed so runs compare."""
    from scripts.ukur_korpus import ambil
    semua = ambil()
    sulit = [t for t in semua
             if not urai(t, date(2023, 1, 1), date(2027, 12, 31)).tertangani]
    r = random.Random(20260802)
    return r.sample(sulit, min(n, len(sulit)))


def panggil(model: str, kalimat: str, json_mode: bool = True
            ) -> tuple[dict | None, dict, float]:
    """One call. Returns (parsed json, usage, seconds). Never raises.

    `json_mode` bisa dimatikan, dan itu bukan kemewahan. Kimi K2 menolak seluruh 80
    panggilannya dengan HTTP 400 "does not support feature: structured-outputs", lalu
    tercatat 0/36. Angka itu sepenuhnya artefak cara kita bertanya, bukan mutu modelnya:
    diminta tanpa `response_format`, model yang sama menjawab dengan benar.

    Melaporkan 0/36 untuk model yang tidak pernah benar-benar diuji adalah kesalahan yang
    sama dengan kunci API habis yang dulu terbaca sebagai model runtuh dari 51/52 ke 5/52.
    Jadi penolakan formatnya dideteksi, panggilannya diulang tanpa format itu, dan
    hasilnya ditandai supaya pembaca tahu model itu butuh perubahan kode kecil sebelum
    bisa dipakai di produksi.
    """
    isi_badan = {
        "model": model,
        "temperature": 0,
        # Deliberately tighter than production: this measures extraction, and a
        # reasoning model burning 1200 tokens per sentence would eat the budget
        # without making the answer better.
        "max_tokens": 500,
        "messages": [
            {"role": "system", "content": INSTRUKSI.format(
                mulai=MULAI.isoformat(), selesai=SELESAI.isoformat())},
            {"role": "user", "content": kalimat},
        ],
    }
    if json_mode:
        isi_badan["response_format"] = {"type": "json_object"}
    # Vertex kalau VERTEX_PROJECT diisi, kalau tidak OpenRouter seperti semula. Alat
    # ukurnya tidak berubah sedikit pun; yang berubah cuma ke mana pertanyaannya dikirim,
    # supaya model yang sama bisa dibandingkan lewat dua penyedia.
    from app.nlu import model as NM
    if NM.VERTEX_PROYEK:
        # Berpikirnya dimatikan. Tanpa ini `gemini-2.5-flash` menghabiskan 999 token
        # untuk berpikir, dan dengan jatah 500 di sini SETIAP jawaban akan terpotong,
        # lalu tercatat sebagai model yang tidak bisa mengurai apa pun. Artefak lagi,
        # jenis yang sama dengan Kimi K2 yang tercatat 0/36 karena cara bertanyanya.
        isi_badan["extra_body"] = {"google": {"thinking_config": {"thinking_budget": 0}}}
        req = urllib.request.Request(
            NM._vertex_url(), data=json.dumps(isi_badan).encode(),
            headers={"Authorization": f"Bearer {NM._vertex_token()}",
                     "Content-Type": "application/json"})
    else:
        req = urllib.request.Request(URL, data=json.dumps(isi_badan).encode(), headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "X-Title": "SiTa bakeoff",
        })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        # Penyedia menolak mode JSON-nya, bukan menolak pertanyaannya. Diulang tanpa
        # mode itu, sekali saja, supaya modelnya benar-benar terukur.
        if json_mode and e.code == 400:
            return panggil(model, kalimat, json_mode=False)
        return None, {}, time.time() - t0
    except Exception:
        return None, {}, time.time() - t0
    detik = time.time() - t0
    pakai = d.get("usage") or {}
    pesan = (d.get("choices") or [{}])[0].get("message") or {}
    isi = pesan.get("content") or pesan.get("reasoning") or ""
    import re
    for kandidat in reversed(re.findall(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", isi, re.S)):
        try:
            j = json.loads(kandidat)
            if isinstance(j, dict) and ("bebas" in j or "entri" in j):
                return j, pakai, detik
        except Exception:
            continue
    return None, pakai, detik


def nilai(j: dict | None) -> tuple[bool, list, bool | None]:
    """Reduce a reply to (usable, entries, direction). Direction is None when mixed."""
    if not isinstance(j, dict):
        return False, [], None
    if j.get("bebas") is True:
        return True, [], None
    e = j.get("entri")
    if not isinstance(e, list) or not e:
        return False, [], None
    bersih, arah = [], set()
    for x in e:
        if not isinstance(x, dict):
            continue
        try:
            t = date.fromisoformat(str(x.get("tanggal")))
        except Exception:
            continue
        if not (MULAI <= t <= SELESAI):
            continue
        s = x.get("sesi")
        s = int(s) if isinstance(s, (int, str)) and str(s).isdigit() else None
        if s is not None and s not in (1, 2, 3, 4):
            continue
        b = bool(x.get("bisa", False))
        bersih.append((t.isoformat(), s, b))
        arah.add(b)
    if not bersih:
        return False, [], None
    return True, sorted(bersih), (arah.pop() if len(arah) == 1 else None)


def label() -> dict:
    """Kunci jawaban dari `buat_label_nlu.py`. Tanpa itu, yang terukur bukan kebenaran."""
    p = Path(__file__).resolve().parent / "label_nlu.json"
    if not p.exists():
        raise SystemExit("label_nlu.json belum ada. Jalankan: "
                         "python -m scripts.buat_label_nlu")
    d = json.loads(p.read_text(encoding="utf-8"))
    if [MULAI.isoformat(), SELESAI.isoformat()] != d["periode"]:
        raise SystemExit("Periode di label beda dengan periode di berkas ini. "
                         "Labelnya dibuat untuk periode lain, jadi penilaiannya "
                         "tidak sah.")
    return {int(k): v for k, v in d["label"].items()}


def skor(j: dict | None, lab: dict) -> str:
    """Satu kata untuk satu kalimat, dinilai terhadap kunci jawabannya.

    Urutan pemeriksaan mengikuti kerugiannya, bukan kerapiannya:

        mengarang  mengeluarkan tanggal untuk kalimat yang seharusnya ditolak. Paling
                   berbahaya, karena dosen dijadwalkan di hari yang tidak pernah dia sebut
        terbalik   arahnya kebalikan dari yang dia maksud. Ini cacat D1 yang baru ditutup
        benar      cocok penuh
        sebagian   sebagian tanggal benar, sisanya hilang. Masih berguna karena
                   dikonfirmasi ke dosennya dulu sebelum disimpan
        salah      mengeluarkan sesuatu yang tidak cocok sama sekali
        menyerah   mengembalikan kosong. BUKAN kegagalan bila memang harus kosong, dan
                   bukan dosa besar bila bukan: bot ini memang dirancang tidak menebak
    """
    jenis = lab["jenis"]
    if jenis == "ambigu":
        return "ambigu"
    if not isinstance(j, dict):
        return "gagal_baca"

    bebas = j.get("bebas") is True
    mentah = j.get("entri") if isinstance(j.get("entri"), list) else []
    entri = set()
    for x in mentah:
        if not isinstance(x, dict):
            continue
        try:
            t = date.fromisoformat(str(x.get("tanggal")))
        except Exception:
            continue
        s = x.get("sesi")
        s = int(s) if isinstance(s, (int, str)) and str(s).isdigit() else None
        entri.add((t.isoformat(), s, bool(x.get("bisa", False))))

    if jenis == "kosong":
        return "benar" if (not entri and not bebas) else "mengarang"
    if jenis == "bebas":
        if bebas and not entri:
            return "benar"
        # Menyebutkan keempat sesi sebagai BISA sama artinya dengan bebas, dan model
        # yang menjawab begitu tidak sedang salah.
        if entri and all(b for _t, _s, b in entri):
            return "benar"
        return "menyerah" if not entri else "salah"

    if jenis == "pola":
        if not entri:
            return "menyerah"
        sesi = {s for _t, s, _b in entri}
        arah = {b for _t, _s, b in entri}
        if len(arah) == 1 and arah != {lab["arah"]}:
            return "terbalik"
        return "benar" if sesi == set(lab["sesi"]) else "sebagian"

    benar = {(t, s, b) for t, s, b in (tuple(x) for x in lab["entri"])}
    if not entri:
        return "menyerah"
    # Arah diperiksa sebelum tanggal. Tanggal yang tepat dengan arah terbalik lebih
    # berbahaya daripada tanggal yang meleset, karena kelihatan meyakinkan.
    arah_benar = {b for _t, _s, b in benar}
    arah_model = {b for _t, _s, b in entri}
    if len(arah_benar) == 1 and len(arah_model) == 1 and arah_benar != arah_model:
        return "terbalik"
    if entri == benar:
        return "benar"
    # Sesi diabaikan saat membandingkan sebagian: dosen yang bilang "tanggal 24" tanpa
    # menyebut jam bisa dijawab sebagai sehari penuh atau sebagai empat sesi, dan
    # keduanya sama benarnya untuk admin yang membacanya.
    tgl_benar = {t for t, _s, _b in benar}
    tgl_model = {t for t, _s, _b in entri}
    if tgl_model == tgl_benar:
        return "benar"
    if tgl_model & tgl_benar:
        return "sebagian"
    return "salah"


def main() -> None:
    from app.nlu import model as _NM
    if not _NM.VERTEX_PROYEK and not OPENROUTER_API_KEY:
        raise SystemExit("OPENROUTER_API_KEY belum diisi, dan VERTEX_PROJECT juga tidak.")
    # Model boleh dipilih lewat argumen, mengikuti `bakeoff_admin`. Tanpa ini, menjalankan
    # ulang dua model berarti membayar delapan belas, dan itu bukan kemungkinan teoretis:
    # persis itu yang terjadi 12 Agustus dan menghabiskan $0,05 tanpa hasil.
    global MODEL
    if len(sys.argv) > 1:
        MODEL = sys.argv[1:]
    # Hasil lama TIDAK ditimpa. Berkasnya ditulis ulang tiap model selesai, jadi
    # menjalankan dua model berarti kehilangan enam belas yang sudah dibayar.
    lama = {}
    if KELUARAN.exists():
        try:
            lama = json.loads(KELUARAN.read_text(encoding="utf-8")).get("hasil", {})
        except Exception:
            lama = {}
    if _NM.VERTEX_PROYEK:
        # Vertex tidak menerbitkan tarif lewat API. Angkanya dari katalog Cloud Billing
        # Jakarta 13 Agustus, dalam USD **per token**, bukan per 1.000.
        #
        # Nama variabel penerimanya `masuk_1k`, dan itu menyesatkan: isinya harga per
        # token, sama seperti yang dikembalikan OpenRouter. Versi pertama baris ini
        # mengalikan 1.000 karena percaya nama variabelnya, taksiran biayanya jadi $33
        # untuk 40 kalimat, dan skripnya berhenti sebelum memanggil apa pun sambil
        # melaporkan "batas biaya tercapai" dengan biaya sebenarnya $0.
        tarif = {m: (0.0054 / 16500, 0.0452 / 16500) for m in MODEL}
    else:
        tarif = harga()
        hilang = [m for m in MODEL if m not in tarif]
        if hilang:
            raise SystemExit(f"Model ini tidak ada di OpenRouter: {hilang}")

    kal = kalimat_sulit(JUMLAH)
    print(f"{len(kal)} kalimat sungguhan yang GAGAL di parser aturan, "
          f"{len(MODEL)} model, {ULANG} kali jalan.")
    print(f"Batas biaya keras: ${BATAS_USD:.2f}. Berhenti sendiri bila mendekati.\n")

    lab = label()
    biaya = 0.0
    hasil: dict[str, dict] = dict(lama)
    for model in MODEL:
        masuk_1k, keluar_1k = tarif[model]
        jawab: dict[int, list] = defaultdict(list)
        detik: list[float] = []
        n_panggil = 0
        berhenti = False

        # Threaded, because 840 sequential calls took longer than the run was allowed
        # and the whole thing was killed before writing anything. Six at a time is
        # polite to the provider and turns half an hour into a few minutes.
        #
        # The budget check moves before the batch rather than before each call: with
        # calls in flight the exact total is not knowable mid-batch, so the ceiling is
        # applied to what a whole batch could cost.
        import concurrent.futures as cf
        for putaran in range(ULANG):
            perkiraan_batch = len(kal) * ((500 * masuk_1k) + (250 * keluar_1k))
            if biaya + perkiraan_batch > BATAS_USD:
                berhenti = True
                break
            with cf.ThreadPoolExecutor(6) as ex:
                for i, (j, pakai, d) in enumerate(
                        ex.map(lambda t: panggil(model, t), kal)):
                    n_panggil += 1
                    detik.append(d)
                    biaya += (pakai.get("prompt_tokens", 400) * masuk_1k
                              + pakai.get("completion_tokens", 200) * keluar_1k)
                    jawab[i].append(skor(j, lab[i]))

        selesai = [i for i in jawab if len(jawab[i]) == ULANG]
        # Goyah diperiksa dari SKOR putaran pertama lawan kedua, bukan dari isi
        # jawabannya, karena dua jawaban yang berbeda susunan tapi sama benarnya bukan
        # ketidakstabilan yang merugikan siapa pun.
        goyah = sum(1 for i in selesai if jawab[i][0] != jawab[i][1])
        n = defaultdict(int)
        for i in selesai:
            n[jawab[i][0]] += 1
        dinilai = len(selesai) - n["ambigu"]
        hasil[model] = {
            "kalimat_selesai": len(selesai), "dinilai": dinilai,
            "benar": n["benar"], "sebagian": n["sebagian"], "salah": n["salah"],
            "mengarang": n["mengarang"], "terbalik": n["terbalik"],
            "menyerah": n["menyerah"], "gagal_baca": n["gagal_baca"],
            "goyah": goyah, "detik_rata": round(sum(detik) / max(len(detik), 1), 2),
            "panggilan": n_panggil, "berhenti_kena_batas": berhenti,
        }
        h = hasil[model]
        print(f"{model:42} benar {n['benar']:2}/{dinilai:2}  "
              f"sbg {n['sebagian']:2}  ngarang {n['mengarang']:2}  "
              f"kebalik {n['terbalik']:2}  nyerah {n['menyerah']:2}  "
              f"goyah {goyah:2}  {h['detik_rata']:5.2f}s  (${biaya:.3f})")
        # Written after every model, not only at the end. The first attempt was killed
        # by its own timeout and left nothing behind, which threw away twelve minutes
        # of real calls that had already been paid for.
        KELUARAN.write_text(json.dumps(
            {"catatan": "kalimat aslinya sengaja tidak disimpan, hanya nomor urut",
         "periode": [MULAI.isoformat(), SELESAI.isoformat()],
         "hasil": hasil, "biaya_usd": round(biaya, 4)},
            ensure_ascii=False, indent=2), encoding="utf-8")
        if berhenti:
            print("   berhenti: batas biaya tercapai")
            break

    KELUARAN.write_text(json.dumps(
        {"catatan": "kalimat aslinya sengaja tidak disimpan, hanya nomor urut",
         "periode": [MULAI.isoformat(), SELESAI.isoformat()],
         "hasil": hasil, "biaya_usd": round(biaya, 4)},
        ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nBiaya sebenarnya: ${biaya:.4f} dari batas ${BATAS_USD:.2f}")
    print(f"Rincian: {KELUARAN}")

    # `hasil` memuat hasil lama yang digabung dari berkas, dan berkas itu berumur:
    # entri dari sebelum kolom `terurai` dan `terbalik` ada akan meledak KeyError di
    # perankingan di bawah, SESUDAH seluruh panggilan dibayar. Yang tidak punya kolomnya
    # dilewati, bukan membatalkan laporan yang sudah mahal itu.
    layak = {m: h for m, h in hasil.items()
             if h.get("kalimat_selesai", 0) >= JUMLAH // 2
             and "terurai" in h and "terbalik" in h}
    if layak:
        # Ranked by usable answers minus inversions, because an inverted answer is worse
        # than none: it is stored, confirmed by a tired lecturer, and acted on.
        urut = sorted(layak.items(),
                      key=lambda kv: (kv[1]["terurai"] - 2 * kv[1]["terbalik"],
                                      -kv[1]["detik_rata"]), reverse=True)
        print("\nPeringkat (terurai dikurangi dua kali terbalik):")
        for m, h in urut:
            print(f"  {m:32} nilai {h['terurai'] - 2 * h['terbalik']:3}  "
                  f"terurai {h['terurai']}  terbalik {h['terbalik']}  "
                  f"goyah {h['goyah']}")


if __name__ == "__main__":
    main()
