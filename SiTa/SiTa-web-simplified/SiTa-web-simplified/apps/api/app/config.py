"""
Settings, loaded once from the repo-root .env.

The .env lives at the repo root (next to .env.example and docker-compose.yml), not
inside apps/api, so there is one file to fill in rather than one per app. The path is
resolved from this file's location, so it works whether you run from the repo root or
from apps/api.

Real environment variables always win over .env, which is what makes deployment and
one-off overrides work: SHEET_ID=other python -m scripts.impor_sheet
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parents[1]      # apps/api
REPO_ROOT = API_DIR.parents[1]                     # sita
ENV_FILE = REPO_ROOT / ".env"

load_dotenv(ENV_FILE, override=False)


def get(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name, default)
    return v.strip() if isinstance(v, str) else v


def need(name: str) -> str:
    """Fetch a required setting, or fail with a message that says how to fix it."""
    v = SHEET_ID if name == "SHEET_ID" else get(name)
    if not v:
        raise SystemExit(
            f"{name} belum diisi.\n"
            f"Isi di {ENV_FILE}\n"
            f"Contohnya ada di {REPO_ROOT / '.env.example'}"
        )
    return v


# Database. SQLite by default so development needs no Docker.
DATABASE_URL = get("DATABASE_URL") or f"sqlite:///{API_DIR / 'sita.db'}"

def sheet_id(v: str | None) -> str | None:
    """Accept either a bare ID or a pasted URL. Copying the whole URL is the normal
    human thing to do, and the resulting 404 says nothing useful about why."""
    if not v:
        return v
    if "/" in v:
        m = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]+)", v)
        if m:
            return m.group(1)
        v = v.split("/")[0]          # bare id followed by /edit?...
    return v.split("?")[0].split("#")[0].strip()


# Google Sheets
SHEET_ID = sheet_id(get("SHEET_ID"))
GOOGLE_CREDENTIALS = Path(get("GOOGLE_CREDENTIALS") or (REPO_ROOT / "service_account.json"))

# NLU. Model names live here only, never in code (P-06). The NLU model is deliberately
# separate from the agent model: parsing one sentence is a narrow job that a much
# smaller and cheaper model can do, while the admin agent needs solid tool calling.
def _openrouter_key() -> str | None:
    k = get("OPENROUTER_API_KEY")
    if k:
        return k
    # Fall back to Hermes's own env so there is one key to rotate, not two.
    p = Path(os.path.expandvars(r"%LOCALAPPDATA%\hermes\.env"))
    if p.exists():
        m = re.search(r"(?m)^OPENROUTER_API_KEY=(\S+)",
                      p.read_text(encoding="utf-8", errors="replace"))
        if m:
            return m.group(1)
    return None


OPENROUTER_API_KEY = _openrouter_key()
# Measured on 5 hard corpus sentences: GLM 4.7 Flash 1/5 at 6.7s, Qwen3.7 Flash 4/5 at
# 9.0s, Gemini 2.5 Flash Lite 4/5 at 1.7s. Reasoning models do badly here because the
# task is narrow extraction, not thinking. Deliberately NOT the same model as the admin
# agent, which needs tool calling instead.
NLU_MODEL = get("NLU_MODEL") or "google/gemini-2.5-flash-lite"
# Diukur 12 Agustus pada model yang dipakai: 2,1 sampai 2,7 detik per panggilan. Tiga
# puluh detik berarti sebelas kali lipat kejadian terburuk yang pernah terlihat, dan
# selama itu dosennya menatap layar diam lalu mengirim ulang pesannya. Lima belas sudah
# lima kali lipat, dan yang gagal tetap dijawab parser aturan, bukan dibiarkan hening.
NLU_TIMEOUT = int(get("NLU_TIMEOUT") or 15)

GEMINI_API_KEY = get("GEMINI_API_KEY")
GEMINI_MODEL = get("GEMINI_MODEL") or "gemini-2.0-flash"
OLLAMA_BASE_URL = get("OLLAMA_BASE_URL") or "http://localhost:11434"
OLLAMA_MODEL = get("OLLAMA_MODEL") or "qwen3:4b"

# Shown whenever the bot sends a lecturer to a human. Kept in config so it can be
# corrected without a code change when the admin on duty changes.
KONTAK_ADMIN = get("KONTAK_ADMIN") or "Admin prodi Fakultas Informatika"

# Email, used only to send verification codes to lecturers. Phone numbers vanished from
# the lecturer sheet on 30 July, so email is the only channel that can prove someone
# owns the code they are claiming.
#
# All five may be empty. The bot then falls back to handing the code to the admin to
# relay, which is honest about being a stopgap rather than failing silently.
# Both spellings are accepted. The .env has carried SMTP_PASSWORD and SMTP_FROM since
# M0, and this file later introduced SMTP_PASS and SMTP_DARI without checking, so a
# filled-in .env silently read as empty. The older names win because they are the ones
# already written down.
SMTP_HOST = get("SMTP_HOST")
SMTP_PORT = int(get("SMTP_PORT") or 587)
SMTP_USER = get("SMTP_USER")
SMTP_PASS = get("SMTP_PASSWORD") or get("SMTP_PASS")
# Falling back to the login address: for Gmail and most campus servers the sender must
# be the authenticated account anyway, so asking for it twice only invites a mismatch.
SMTP_DARI = get("SMTP_FROM") or get("SMTP_DARI") or SMTP_USER


def smtp_siap() -> bool:
    return bool(SMTP_HOST and SMTP_USER and SMTP_PASS and SMTP_DARI)


# Telegram
TELEGRAM_BOT_TOKEN = get("TELEGRAM_BOT_TOKEN")
# Bot ADMIN, bot yang berbeda dengan bot dosen di atas dan token yang berbeda pula.
#
# Proses ini selama ini cuma mengenal token bot dosen, jadi tiap kali `dosen_bot`
# menjanjikan "sudah saya teruskan ke admin prodi" tidak ada apa pun yang bisa dipakai
# mengirimnya. Janji itu tertulis di sepuluh tempat dan dilanggar semuanya.
#
# Kosong berarti pemberitahuan ke admin MATI DENGAN TENANG, bukan galat. Mesin yang cuma
# menjalankan bot dosen memang tidak punya token ini, dan bot yang berhenti melayani
# dosen gara-gara admin tidak bisa dihubungi adalah kerusakan yang jauh lebih besar
# daripada yang mau dicegah.
TELEGRAM_ADMIN_BOT_TOKEN = get("TELEGRAM_ADMIN_BOT_TOKEN")
ADMIN_TELEGRAM_IDS = {
    int(x) for x in (get("ADMIN_TELEGRAM_IDS") or "").replace(" ", "").split(",") if x
}

# Website rapat (cabang `website-sita` milik Hafid), yang berbagi login dengan bot ini.
#
# Arah panggilannya SATU: bot dosen memanggil web, tidak pernah sebaliknya. Web yang
# membuat permintaan login dan memegang session-nya sendiri; bot cuma memberi tahu
# "orang yang mengetuk tautan ini adalah dosen KODE". Karena itu di sini tidak ada
# tabel challenge dan tidak ada endpoint baru sama sekali.
#
# Kosong berarti fitur mati: `/start web_<token>` dijawab dengan penolakan yang sopan,
# bukan galat. Itu keadaan bawaan di mesin yang tidak menjalankan web.
WEB_API_URL = (get("WEB_API_URL") or "").rstrip("/")
# Rahasia bersama, satu-satunya yang membuat web percaya bahwa pesan "dosen ini sudah
# terverifikasi" memang datang dari bot dan bukan dari siapa pun yang menebak alamatnya.
WEB_API_TOKEN = get("WEB_API_TOKEN")


def web_siap() -> bool:
    return bool(WEB_API_URL and WEB_API_TOKEN)


# --------------------------------------------------------------------------------------
# Peta berkas .env, dan pemeriksaan silang antar berkas.
#
# Ada EMPAT berkas .env yang menghidupi sistem ini, dan dua di antaranya milik program
# lain sehingga nama variabel maupun letaknya bukan kita yang menentukan:
#
#   sita/.env                       kode kita              token bot DOSEN
#   ~/.../hermes/profiles/admin/    Hermes                 token bot ADMIN, whitelist
#   sita-web/.env                   API web                rahasia bersama
#   sita-web/apps/web/.env          Vite, IKUT KE BROWSER  alamat dan path saja
#
# Menyatukannya tidak mungkin, dan alasannya bukan selera: dua berkas pertama sama-sama
# memakai nama `TELEGRAM_BOT_TOKEN` dengan nilai berbeda, dan satu berkas tidak bisa
# memegang dua nilai untuk satu nama. Berkas keempat ikut terkompilasi ke bundel browser,
# jadi menaruh rahasia di sana sama dengan menerbitkannya.
#
# Yang bisa diperbaiki bukan jumlah berkasnya melainkan tidak adanya satu tempat untuk
# MELIHAT keempatnya sekaligus. Itu yang dikerjakan di bawah. Nilai tidak pernah dicetak,
# cuma "terisi" atau "KOSONG", dan perbandingan antar berkas dilakukan tanpa
# menampilkan apa yang dibandingkan.
# --------------------------------------------------------------------------------------

WEB_REPO = Path(get("WEB_REPO_DIR") or (REPO_ROOT.parent / "sita-web"))


def _baca_env(berkas: Path) -> dict[str, str]:
    """Isi satu berkas .env sebagai dict, tanpa menyentuh os.environ.

    Sengaja tidak memakai `load_dotenv`: memuat berkas milik program lain ke dalam
    proses ini akan menimpa `TELEGRAM_BOT_TOKEN` kita dengan token bot admin, dan
    perintah pemeriksa yang mengubah keadaan yang diperiksanya adalah perangkap.
    """
    isi: dict[str, str] = {}
    if not berkas.exists():
        return isi
    for baris in berkas.read_text(encoding="utf-8", errors="replace").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        nama, _, nilai = baris.partition("=")
        isi[nama.strip()] = nilai.split(" #")[0].strip().strip('"').strip("'")
    return isi


def berkas_hermes() -> Path | None:
    """Berkas .env profil admin Hermes. Tebakannya dua, laptop dan server berbeda."""
    lokal = get("HERMES_ADMIN_ENV")
    if lokal and Path(lokal).exists():
        return Path(lokal)
    for p in (Path(os.environ.get("LOCALAPPDATA") or "~").expanduser()
              / "hermes" / "profiles" / "admin" / ".env",
              Path.home() / ".hermes" / ".env"):
        if p.exists():
            return p
    return None


def peta_env() -> list[str]:
    """Laporan keempat berkas .env plus pemeriksaan silangnya. Tanpa satu pun nilai."""
    hermes = berkas_hermes()
    daftar = [
        ("sidang, kode kita", ENV_FILE, ("TELEGRAM_BOT_TOKEN", "SHEET_ID")),
        ("admin, milik Hermes", hermes, ("TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_USERS")),
        ("web, API", WEB_REPO / ".env", ("SITA_SERVICE_TOKEN", "SITA_TELEGRAM_BOT_USERNAME")),
        ("web, browser", WEB_REPO / "apps" / "web" / ".env",
         ("VITE_API_BASE_URL", "VITE_TELEGRAM_BOT_USERNAME")),
    ]
    isi: dict[str, dict[str, str]] = {}
    baris = []
    for nama, berkas, wajib in daftar:
        if berkas is None or not berkas.exists():
            baris.append(f"  {nama:22} TIDAK ADA   {berkas or '(letaknya tidak ketemu)'}")
            isi[nama] = {}
            continue
        d = _baca_env(berkas)
        isi[nama] = d
        kurang = [k for k in wajib if not d.get(k)]
        kabar = "lengkap" if not kurang else "KURANG " + ", ".join(kurang)
        baris.append(f"  {nama:22} {len(d):2} kunci, {kabar}")
        baris.append(f"  {'':22} {berkas}")

    baris.append("")
    if not isi["web, API"] and not isi["web, browser"]:
        # Mesin yang cuma menjalankan bot sidang, termasuk VM produksi. Menandai
        # pemeriksaan web sebagai SALAH di sana adalah alarm palsu, dan alarm palsu
        # yang rutin adalah cara paling cepat membuat orang berhenti membaca alarm.
        baris.append("  Website tidak dipasang di mesin ini, jadi pemeriksaan silang")
        baris.append("  yang menyangkut web dilewati. Itu bukan kesalahan.")
        baris.append("")
    baris.append("  Pemeriksaan silang, yang gagalnya tidak pernah bersuara:")
    for kalimat, hasil in _silang(isi):
        baris.append(f"    {'OK   ' if hasil else 'SALAH'}  {kalimat}")
    return baris


def _silang(isi: dict[str, dict[str, str]]) -> list[tuple[str, bool]]:
    sidang = isi.get("sidang, kode kita", {})
    admin = isi.get("admin, milik Hermes", {})
    web = isi.get("web, API", {})
    browser = isi.get("web, browser", {})
    hasil: list[tuple[str, bool]] = []

    # Dua bot berbeda, dan ini satu-satunya pemeriksaan yang berlaku di mesin mana pun,
    # termasuk yang tidak memasang website sama sekali.
    t1, t2 = sidang.get("TELEGRAM_BOT_TOKEN", ""), admin.get("TELEGRAM_BOT_TOKEN", "")
    if t1 or t2:
        hasil.append(("token bot dosen dan bot admin memang berbeda",
                      bool(t1) and bool(t2) and t1 != t2))

    if not web and not browser:
        return hasil

    # Yang paling sering salah dan paling sulit ditebak sebabnya: rahasia bersama beda.
    # Gejalanya bot menjawab "website menolak", dan tidak ada yang menunjuk ke sini.
    a, b = get("WEB_API_TOKEN") or "", web.get("SITA_SERVICE_TOKEN", "")
    hasil.append(("rahasia bersama bot dan web cocok", bool(a) and a == b))

    # Web tidak boleh menjalankan botnya sendiri di susunan ini, alasan yang sama.
    hasil.append(("web TIDAK memegang token bot, jadi tidak ikut membaca Telegram",
                  not web.get("SITA_TELEGRAM_BOT_TOKEN")))

    # Nama bot beda antara API dan browser berarti tautan yang dibuat mengarah ke bot
    # yang tidak dijalankan siapa pun, dan halamannya menunggu selamanya.
    n1 = web.get("SITA_TELEGRAM_BOT_USERNAME", "").lstrip("@")
    n2 = browser.get("VITE_TELEGRAM_BOT_USERNAME", "").lstrip("@")
    hasil.append((f"nama bot sama di API dan browser ({n1 or 'kosong'})",
                  bool(n1) and n1 == n2))

    # Browser memanggil alamat yang bot juga panggil.
    hasil.append(("alamat API web sama dilihat dari bot dan dari browser",
                  bool(WEB_API_URL) and
                  browser.get("VITE_API_BASE_URL", "").rstrip("/").replace(
                      "localhost", "127.0.0.1") == WEB_API_URL.replace(
                      "localhost", "127.0.0.1")))
    return hasil


def _uji() -> None:
    """Buktikan tiap pemeriksaan silang BISA gagal, bukan cuma bisa bilang OK.

    Laporan yang selalu menjawab OK lebih berbahaya daripada tidak ada laporan, karena
    ia menghasilkan rasa aman yang tidak diperiksa siapa pun. Jadi tiap baris di
    `_silang` disini dijalankan dua kali: sekali dengan isi yang benar, sekali dengan
    satu hal dirusak, dan yang diuji adalah bahwa ia BERUBAH jadi salah.
    """
    global WEB_API_URL
    asli = WEB_API_URL
    WEB_API_URL = "http://127.0.0.1:8000"
    os.environ["WEB_API_TOKEN"] = "rahasia-sama"

    def bikin(**rusak) -> dict[str, dict[str, str]]:
        d = {
            "sidang, kode kita": {"TELEGRAM_BOT_TOKEN": "token-dosen"},
            "admin, milik Hermes": {"TELEGRAM_BOT_TOKEN": "token-admin"},
            "web, API": {"SITA_SERVICE_TOKEN": "rahasia-sama",
                         "SITA_TELEGRAM_BOT_USERNAME": "bot_uji",
                         "SITA_TELEGRAM_BOT_TOKEN": ""},
            "web, browser": {"VITE_API_BASE_URL": "http://localhost:8000",
                             "VITE_TELEGRAM_BOT_USERNAME": "@bot_uji"},
        }
        for jalur, nilai in rusak.items():
            berkas, kunci = jalur.split("|")
            d[berkas][kunci] = nilai
        return d

    benar = _silang(bikin())
    assert all(h for _, h in benar), [k for k, h in benar if not h]
    print(f"OK  {len(benar)} pemeriksaan lulus waktu semuanya benar")

    # Tiap baris dirusak satu per satu, dan yang dipastikan: baris ITU yang jadi salah.
    # Dicocokkan lewat isi kalimatnya, bukan lewat nomor urut. Urutan pemeriksaan
    # pernah berubah sekali dan uji ini langsung menuduh baris yang salah.
    perusak = [
        ("rahasia bersama beda", "rahasia bersama",
         {"web, API|SITA_SERVICE_TOKEN": "rahasia-lain"}),
        ("kedua bot pakai token yang sama", "memang berbeda",
         {"admin, milik Hermes|TELEGRAM_BOT_TOKEN": "token-dosen"}),
        ("web ikut memegang token bot", "TIDAK memegang",
         {"web, API|SITA_TELEGRAM_BOT_TOKEN": "token-dosen"}),
        ("nama bot beda antara API dan browser", "nama bot sama",
         {"web, browser|VITE_TELEGRAM_BOT_USERNAME": "bot_lain"}),
        ("alamat API beda antara bot dan browser", "alamat API web",
         {"web, browser|VITE_API_BASE_URL": "http://localhost:9999"}),
    ]
    for kalimat, penanda, rusak in perusak:
        hasil = _silang(bikin(**rusak))
        jatuh = [k for k, h in hasil if not h]
        assert len(jatuh) == 1, f"'{kalimat}' menjatuhkan {len(jatuh)} baris: {jatuh}"
        assert penanda in jatuh[0], f"'{kalimat}' menjatuhkan baris yang salah: {jatuh[0]}"
        print(f"OK  ketahuan: {kalimat}")

    WEB_API_URL = asli
    print("\nSEMUA LULUS. Tiap baris bisa gagal, jadi 'OK' berarti sesuatu.")


if __name__ == "__main__":
    import sys
    if "--uji" in sys.argv:
        _uji()
        raise SystemExit(0)
    print(f"repo root : {REPO_ROOT}")
    print(f".env      : {ENV_FILE} {'(ada)' if ENV_FILE.exists() else '(BELUM DIBUAT)'}")
    print(f"kredensial: {GOOGLE_CREDENTIALS} {'(ada)' if GOOGLE_CREDENTIALS.exists() else '(BELUM ADA)'}")
    print(f"database  : {DATABASE_URL}")
    print()
    # Never print secret values, only whether they are set.
    for name in ("SHEET_ID", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN"):
        v = get(name)
        print(f"{name:20} {'terisi' if v else 'KOSONG'}")
    print(f"{'ADMIN_TELEGRAM_IDS':20} {len(ADMIN_TELEGRAM_IDS)} id")
    print(f"{'SMTP':20} {'siap, OTP langsung ke email dosen' if smtp_siap() else 'BELUM DISETEL, OTP akan lewat admin'}")
    print()
    print("EMPAT berkas .env, dan dua di antaranya milik program lain:")
    for b in peta_env():
        print(b)
