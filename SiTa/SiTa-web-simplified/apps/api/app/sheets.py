"""
Google Sheets access. Service account, not user OAuth, because this runs on a server.

Setup once:
  1. console.cloud.google.com, new project, enable "Google Sheets API"
  2. Create a service account, add a JSON key, download it
  3. Save it as service_account.json at the repo root (gitignored)
  4. Open your Sheet, Share, paste the service account's client_email, give Editor

Step 4 is the one everyone forgets. Without it every read returns 403 even though the
credentials are valid, because the account simply cannot see the file.
"""
from __future__ import annotations

import gspread
from google.oauth2.service_account import Credentials

from .config import GOOGLE_CREDENTIALS

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def client() -> gspread.Client:
    """Klien Sheets, dari berkas kunci bila ada, kalau tidak dari identitas mesinnya.

    Dua jalur, dan yang kedua khusus untuk di GCP.

    Di laptop, berkas `service_account.json` memang satu-satunya cara: tidak ada
    identitas yang menempel pada mesinnya.

    Di VM Google, mesinnya SUDAH punya identitas sendiri, dan memakainya berarti tidak
    ada berkas kunci yang perlu disalin ke sana, dijaga, atau dirotasi. Itu pola yang
    sama dengan pemanggilan model lewat `infra/vertex_proxy.py`. Diuji 14 Agustus di
    `sita-admin`: identitas VM berhasil mendapat token Sheets.

    Syaratnya satu, dan gampang terlewat: **sheet-nya harus dibagikan ke alamat email
    service account VM itu**, persis seperti sheet ini sekarang dibagikan ke alamat di
    dalam `service_account.json`. Kalau lupa, gejalanya bukan "kredensial tidak ada"
    melainkan sheet-nya seperti tidak ditemukan.

    Urutannya berkas dulu, supaya laptop dan seluruh uji yang ada tidak berubah
    perilakunya sama sekali.
    """
    if GOOGLE_CREDENTIALS.exists():
        return gspread.authorize(
            Credentials.from_service_account_file(str(GOOGLE_CREDENTIALS), scopes=SCOPES))

    import google.auth
    try:
        kredensial, _ = google.auth.default(scopes=SCOPES)
    except Exception as e:
        raise SystemExit(
            f"Kredensial tidak ada di {GOOGLE_CREDENTIALS}, dan mesin ini juga tidak\n"
            f"punya identitas sendiri yang bisa dipakai ({e}).\n"
            "Di laptop: lihat petunjuk di bagian atas app/sheets.py.\n"
            "Di VM Google: pastikan VM-nya dibuat dengan scope cloud-platform.")
    return gspread.authorize(kredensial)


def open_sheet(sheet_id: str):
    """sheet_id is the long string in the URL between /d/ and /edit."""
    return client().open_by_key(sheet_id)


def read_tab(sheet, tab: str) -> list[dict]:
    """Return rows as dicts keyed by the header row. Missing tab gives a clear error."""
    try:
        ws = sheet.worksheet(tab)
    except gspread.WorksheetNotFound:
        names = [w.title for w in sheet.worksheets()]
        raise ValueError(f"Tab '{tab}' tidak ada. Yang tersedia: {names}") from None
    return ws.get_all_records()


def write_tab(sheet, tab: str, header: list[str], rows: list[list]) -> int:
    """Replace a tab's contents. Creates the tab if missing. Returns rows written.

    An empty header writes no header row, which the Ruangan tab needs: the real one
    starts with data on row 1.

    Only data cells are touched (W-03): we never write formulas or formatting, so the
    admin's own clash-detection formulas keep working.
    """
    lebar = len(header) if header else max((len(r) for r in rows), default=1)
    try:
        ws = sheet.worksheet(tab)
        ws.clear()
    except gspread.WorksheetNotFound:
        ws = sheet.add_worksheet(title=tab, rows=max(len(rows) + 10, 50), cols=lebar + 2)
    isi = ([header] + rows) if header else rows
    # RAW, not USER_ENTERED. Sheets treats a cell starting with =, +, -, or @ as a
    # formula, so a phone number like "+62 811..." silently becomes =62 811... and
    # renders as #ERROR!. We write data, never formulas, so RAW is the correct default
    # and it also keeps the admin's own formulas the only formulas in the file (W-03).
    ws.update(isi, value_input_option="RAW")
    return len(rows)


if __name__ == "__main__":
    # Smoke test against the real sheet. SHEET_ID comes from the repo-root .env.
    from .config import need
    sh = open_sheet(need("SHEET_ID"))
    print(f"OK, terhubung ke '{sh.title}'")
    for w in sh.worksheets():
        print(f"  tab '{w.title}': {w.row_count} baris")
