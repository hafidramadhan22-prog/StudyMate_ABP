"""
Print the Telegram user ID of whoever recently messaged the bot.

Two jobs at once: it proves TELEGRAM_BOT_TOKEN works, and it gives you the numeric IDs
for ADMIN_TELEGRAM_IDS without trusting a third-party bot with your account.

Numeric IDs, not @usernames: a username can be changed or given up, the numeric ID
cannot. Admin rights must hang on the thing that cannot move.

Run:  python -m scripts.telegram_id
Then: open your bot in Telegram, send it anything, run this again.
"""
from __future__ import annotations

import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import need  # noqa: E402


def main() -> None:
    token = need("TELEGRAM_BOT_TOKEN")
    api = f"https://api.telegram.org/bot{token}"

    me = requests.get(f"{api}/getMe", timeout=10).json()
    if not me.get("ok"):
        raise SystemExit(f"Token ditolak Telegram: {me.get('description')}")
    print(f"Bot aktif: @{me['result']['username']} ({me['result']['first_name']})\n")

    upd = requests.get(f"{api}/getUpdates", timeout=10).json()
    pengirim = {}
    for u in upd.get("result", []):
        msg = u.get("message") or u.get("edited_message") or {}
        f = msg.get("from")
        if f:
            pengirim[f["id"]] = " ".join(
                x for x in (f.get("first_name"), f.get("last_name"), f"@{f['username']}"
                            if f.get("username") else None) if x)

    if not pengirim:
        print("Belum ada pesan masuk.")
        print("Buka bot di Telegram, kirim pesan apa saja, lalu jalankan ini lagi.")
        print("\nCatatan: kalau Hermes sedang polling bot yang sama, dia mengambil")
        print("update duluan dan di sini kosong terus. Matikan Hermes sebentar.")
        return

    print("ID yang pernah mengirim pesan ke bot ini:")
    for uid, nama in pengirim.items():
        print(f"  {uid}   {nama}")
    print(f"\nSalin ke .env di root:\nADMIN_TELEGRAM_IDS={','.join(str(i) for i in pengirim)}")
    print("Isi hanya ID admin. Dosen tidak boleh masuk daftar ini.")


if __name__ == "__main__":
    main()
