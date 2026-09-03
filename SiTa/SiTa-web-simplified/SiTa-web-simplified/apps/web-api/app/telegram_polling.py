"""Runner Telegram untuk demo lokal tanpa URL HTTPS.

Polling dan webhook tidak boleh aktif bersamaan. Script menghapus webhook sebelum
memulai getUpdates dan tetap memakai handler/domain service yang sama dengan API.
"""

import asyncio

from .config import settings
from .database import Base, SessionLocal, engine
from .seed import seed_database
from .telegram import TelegramClient, handle_update


async def main() -> None:
    if not settings.telegram_bot_token:
        raise SystemExit("Isi SITA_TELEGRAM_BOT_TOKEN di C:\\sijadwal\\.env.")

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_database(db)

    client = TelegramClient()
    identity = await client.call("getMe", {})
    actual = identity["username"]
    expected = settings.telegram_bot_username.lstrip("@")
    if actual.lower() != expected.lower():
        raise SystemExit(
            f"Token salah: token ini milik @{actual}, tetapi konfigurasi meminta @{expected}."
        )

    await client.call("deleteWebhook", {"drop_pending_updates": False})
    print(f"Polling aktif untuk @{actual}. Tekan Ctrl+C untuk berhenti.")
    offset: int | None = None
    while True:
        payload: dict = {
            "timeout": 25,
            "allowed_updates": ["message", "callback_query"],
        }
        if offset is not None:
            payload["offset"] = offset
        updates = await client.call("getUpdates", payload)
        for update in updates:
            with SessionLocal() as db:
                await handle_update(db, update, client)
            offset = int(update["update_id"]) + 1


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Polling Telegram dihentikan.")
