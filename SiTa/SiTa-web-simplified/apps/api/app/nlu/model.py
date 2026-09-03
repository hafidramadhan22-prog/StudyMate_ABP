"""
Model fallback for the availability parser (SPEC A-03, N-08).

Rules handle 72 percent of the real corpus. This file exists only for the rest, and
that ordering matters more than it looks: the model sees the HARD sentences, never the
easy ones, because the easy ones never get here.

Three rules govern what leaves the machine.

Only the sentence is sent, and nothing is added to it: no lecturer name, no lecturer
code, no NIM, no period name. The model converts text into dates and needs nothing else.

**That is a statement about what WE add, not about what the lecturer wrote, and the
difference was measured on 14 August rather than assumed.** Of 3.905 real free-text
answers, **168, which is 4.3%, contain a 10-digit NIM**, and 3.8% name a student,
because some lecturers write things like "1301XXXXXX - NAME, capstone examiner". One
answer is a pasted WhatsApp thread complete with a lecturer's name and title.

So the honest sentence is: we send the lecturer's own words, unedited, and a small but
real fraction of those words carry student identifiers. Anything stronger than that was
wrong, and it had been repeated in RAB-GCP.md and the changelog for days on the strength
of this docstring.

Redaction was considered and NOT done, by Iqbal's decision on 14 August: the processing
stays in Singapore and the sentences go as typed. `NLU_OFFLINE=1` still stops every call
in one place for anyone who wants nothing to leave at all.

The output is never trusted as given. Every date is checked against the period, every
session against 1 to 4, and anything outside is dropped rather than repaired. A model
that invents 30 February must not be able to write 30 February into a schedule.

Whatever survives still goes through the same echo-and-confirm path as a rule-based
parse. That is why swapping models is cheap: a weaker model does not corrupt data, it
just makes more lecturers press Ubah.
"""
from __future__ import annotations

import json
import os
import re
import threading
import urllib.request
from datetime import date

from ..config import NLU_MODEL, NLU_TIMEOUT, OPENROUTER_API_KEY
from .ketersediaan import Hasil

URL = "https://openrouter.ai/api/v1/chat/completions"

# Vertex AI, dinyalakan dengan mengisi VERTEX_PROJECT. Bawaannya OpenRouter, dan itu
# disengaja: laptop dan seluruh uji yang ada tidak boleh berubah perilakunya.
#
# Endpoint Vertex bentuknya sama dengan OpenAI, jadi yang berubah cuma alamat dan cara
# mengisi header. INSTRUKSI, response_format, dan seluruh penguraian di bawah tetap utuh.
#
# Singapura, bukan Jakarta. Diperiksa 13 Agustus: Jakarta menolak semua model Gemini,
# dan ketiga versi flash-lite juga tidak ada di Singapura, jadi modelnya `2.5-flash`
# yang BUKAN lite. Angka mutu NLU yang tercatat sebelum ini diukur pada flash-lite lewat
# OpenRouter, jadi tidak berlaku di sini sampai diukur ulang.
VERTEX_PROYEK = os.environ.get("VERTEX_PROJECT") or ""
VERTEX_LOKASI = os.environ.get("VERTEX_LOCATION") or "asia-southeast1"
VERTEX_MODEL = os.environ.get("VERTEX_NLU_MODEL") or "google/gemini-2.5-flash"


def _vertex_url() -> str:
    return (f"https://{VERTEX_LOKASI}-aiplatform.googleapis.com/v1/projects/"
            f"{VERTEX_PROYEK}/locations/{VERTEX_LOKASI}/endpoints/openapi/chat/completions")


def _vertex_token() -> str:
    """Token dari kredensial mesinnya sendiri, tanpa berkas kunci di mana pun.

    Di Cloud Run datang dari identitas layanan; di laptop dari
    `gcloud auth application-default login`, yang BUKAN pengulangan `gcloud auth login`
    dan disimpan di tempat berbeda.

    Dikunci karena `refresh()` menimpa token di objek yang sama, dan dua pemanggil yang
    menyegarkan bersamaan membuat yang ketiga membaca token setengah tertulis. Google
    menjawabnya 401 UNAUTHENTICATED, dan itu benar-benar terjadi 14 Agustus di proxy
    bot admin: satu permintaan berurutan lolos, seratus paralel gagal.
    """
    import google.auth
    import google.auth.transport.requests

    global _kredensial
    with _kunci_token:
        try:
            _kredensial
        except NameError:
            _kredensial, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"])
        if not _kredensial.valid:
            _kredensial.refresh(google.auth.transport.requests.Request())
        return _kredensial.token


_kunci_token = threading.Lock()

INSTRUKSI = """Anda mengubah kalimat dosen menjadi data terstruktur. Jawab HANYA JSON.

Konteks: dosen diminta menyebutkan kapan mereka TIDAK dapat hadir menguji sidang.
Periode berlangsung dari {mulai} sampai {selesai} (format YYYY-MM-DD).
Sesi: 1 = 08.00, 2 = 10.00, 3 = 13.00, 4 = 15.00.

Keluarkan objek JSON dengan bentuk persis:
{{"bebas": false, "entri": [{{"tanggal": "YYYY-MM-DD", "sesi": 1, "bisa": false}}]}}

Aturan:
- "bebas": true HANYA bila dosen menyatakan tidak ada kendala sama sekali. Bila true, "entri" harus [].
- "sesi": null berarti sehari penuh.
- "bisa": false berarti TIDAK dapat hadir. true berarti hanya waktu itu yang bisa.
- Hanya tanggal di dalam periode. Jangan mengarang tanggal yang tidak disebut.
- Bila kalimat menyebut hari (Senin, Selasa), keluarkan semua tanggal hari itu di dalam periode.
- Bila Anda tidak yakin, keluarkan {{"bebas": false, "entri": []}}. Jangan menebak.
- Jangan menambahkan penjelasan apa pun di luar JSON."""


def tersedia() -> bool:
    """Whether the model fallback may be called at all.

    NLU_OFFLINE is the kill switch. It exists for two reasons that turned out to be the
    same reason: a self-test that reaches a paid API is a bad test (slow, costs money,
    fails on a train, and is not deterministic), and someone watching an OpenRouter bill
    needs a way to stop every call in one place without deleting a key they still want.

    It also matters for principle 1: until the cloud question has a written answer, being
    able to prove no lecturer sentence left the machine is worth one environment variable.
    """
    if (os.environ.get("NLU_OFFLINE") or "").strip().lower() in ("1", "true", "ya"):
        return False
    # Vertex tidak punya kunci untuk diperiksa: yang menentukan boleh tidaknya adalah
    # identitas mesinnya. Jadi yang dicek keberadaan projectnya.
    return bool(VERTEX_PROYEK or OPENROUTER_API_KEY)


def _panggil(kalimat: str, mulai: date, selesai: date) -> dict | None:
    badan = {
        # Nama modelnya ikut penyedianya. NLU_MODEL berisi nama OpenRouter, dan
        # Vertex tidak mengenalnya.
        "model": VERTEX_MODEL if VERTEX_PROYEK else NLU_MODEL,
        "temperature": 0,
        "max_tokens": 1200,   # reasoning models spend budget before answering
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system",
             "content": INSTRUKSI.format(mulai=mulai.isoformat(), selesai=selesai.isoformat())},
            {"role": "user", "content": kalimat},
        ],
    }
    if VERTEX_PROYEK:
        # Berpikirnya DIMATIKAN, dan ini bukan penghematan kecil.
        #
        # `gemini-2.5-flash` berpikir dulu sebelum menjawab, dan pikirannya memakan
        # jatah keluaran yang sama. Diukur 14 Agustus pada kalimat "saya tidak bisa hari
        # Selasa dan Rabu pagi": 999 token habis untuk berpikir dari jatah 1.200, jadi
        # JSON-nya TERPOTONG di tengah dan seluruh jawaban terbuang. Gejalanya bukan
        # galat melainkan `tertangani=False`, yang terbaca seperti model tidak paham.
        #
        # Dengan thinking_budget 0: 0 token berpikir, jawaban utuh dalam 425 token, dan
        # biayanya turun dari sekitar Rp 72 per panggilan jadi Rp 21. Tugas ini memang
        # ekstraksi sempit, bukan penalaran, dan bake-off 12 Agustus sudah menunjukkan
        # model yang berpikir justru lebih buruk di sini.
        #
        # `reasoning_effort: none` ditolak Vertex dengan HTTP 400; yang diterima ini.
        badan["extra_body"] = {"google": {"thinking_config": {"thinking_budget": 0}}}
    badan = json.dumps(badan).encode()
    if VERTEX_PROYEK:
        req = urllib.request.Request(_vertex_url(), data=badan, headers={
            "Authorization": f"Bearer {_vertex_token()}",
            "Content-Type": "application/json",
        })
    else:
        req = urllib.request.Request(URL, data=badan, headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "X-Title": "SiTa NLU",
        })
    from ..jejak import jejak
    with jejak("model"), urllib.request.urlopen(req, timeout=NLU_TIMEOUT) as r:
        d = json.load(r)
    pesan = d["choices"][0]["message"]
    # Reasoning models (GLM among them) leave "content" empty and put the answer in
    # "reasoning". Reading only one field silently yields None on half the models.
    isi = pesan.get("content") or pesan.get("reasoning") or ""
    # Take the LAST balanced object, not the first. A reasoning model's stream often
    # contains draft objects before the final answer, and a greedy match would splice
    # the whole monologue into one broken blob.
    for kandidat in reversed(re.findall(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", isi, re.S)):
        try:
            d = json.loads(kandidat)
            if isinstance(d, dict) and ("bebas" in d or "entri" in d):
                return d
        except Exception:
            continue
    return None


def urai_model(kalimat: str, mulai: date, selesai: date) -> Hasil:
    """Parse with the model. Returns tertangani=False when it cannot be trusted."""
    h = Hasil()
    if not tersedia():
        h.alasan_gagal = "kunci API model belum diisi"
        return h
    try:
        d = _panggil(kalimat, mulai, selesai)
    except Exception as e:
        h.alasan_gagal = f"panggilan model gagal: {type(e).__name__}"
        return h
    if not isinstance(d, dict):
        h.alasan_gagal = "keluaran model bukan JSON objek"
        return h

    if d.get("bebas") is True:
        h.bebas = h.tertangani = True
        return h

    entri = d.get("entri")
    if not isinstance(entri, list) or not entri:
        h.alasan_gagal = "model tidak menghasilkan entri"
        return h

    dibuang = 0
    for e in entri:
        if not isinstance(e, dict):
            dibuang += 1
            continue
        try:
            tgl = date.fromisoformat(str(e.get("tanggal")))
        except Exception:
            dibuang += 1
            continue
        if not (mulai <= tgl <= selesai):     # outside the period is not repaired
            dibuang += 1
            continue
        sesi = e.get("sesi")
        if sesi is not None:
            try:
                sesi = int(sesi)
            except Exception:
                dibuang += 1
                continue
            if sesi not in (1, 2, 3, 4):
                dibuang += 1
                continue
        h.entri.append((tgl, sesi, bool(e.get("bisa", False))))

    if dibuang:
        h.catatan.append(f"{dibuang} entri dari model dibuang karena di luar periode "
                         "atau tidak sah")
    if not h.entri:
        h.alasan_gagal = "tidak ada entri model yang sah"
        return h

    # Polarity guard. Measured against the corpus, the model's worst failure is not
    # missing an answer but inverting it: "19-20, 26-27 bersedia di plot" came back as
    # four blocked days, and "mohon diplot di rentang 4-8 Agustus" as five. Both would
    # have locked in the exact opposite of what the lecturer offered.
    #
    # The rules cannot parse these sentences, but they can still read their direction, and
    # a direction is enough to refuse. Asking again costs one message; a silent inversion
    # costs a lecturer sitting in a defence they said they could not attend.
    from .ketersediaan import _polaritas
    arah = _polaritas(kalimat)
    if arah is not None and all(b is not arah for _, _, b in h.entri):
        h.entri.clear()
        h.alasan_gagal = ("arah jawaban model bertentangan dengan kalimatnya "
                          f"(kalimat menyatakan {'bisa' if arah else 'tidak bisa'})")
        return h

    h.tertangani = True
    return h


if __name__ == "__main__":
    M, S = date(2026, 8, 3), date(2026, 8, 7)
    kasus = [
        "Selain jadwal mengajar saya, silakan diplot kapan saja",
        "minggu pertama agak padat, mungkin hindari awal pekan",
        "saya ada acara keluarga di pertengahan periode",
        "aman semua",
    ]
    if not tersedia():
        raise SystemExit("OPENROUTER_API_KEY belum ada")
    for k in kasus:
        h = urai_model(k, M, S)
        tag = "bebas " if h.bebas else ("OK    " if h.tertangani else "GAGAL ")
        print(f"{tag} | {k[:46]:48} | {h.ringkas()[:60] if h.tertangani else h.alasan_gagal}")

    # A model must never be able to write a date outside the period.
    palsu = {"bebas": False, "entri": [{"tanggal": "2030-01-01", "sesi": 9, "bisa": False}]}
    import unittest.mock as mock
    with mock.patch(f"{__name__}._panggil", return_value=palsu):
        h = urai_model("apa saja", M, S)
    assert not h.tertangani, "entri di luar periode harus ditolak, bukan diperbaiki"
    print("\nOK, keluaran model di luar periode ditolak")
