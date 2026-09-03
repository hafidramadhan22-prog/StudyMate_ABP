import asyncio
import secrets
import sys

import httpx

from .config import settings


async def main() -> None:
    if not settings.telegram_bot_token:
        raise SystemExit("Isi TELEGRAM_BOT_TOKEN/SITA_TELEGRAM_BOT_TOKEN di .env.")
    webhook_url = (sys.argv[1] if len(sys.argv) > 1 else "").rstrip("/")
    async with httpx.AsyncClient(timeout=20) as client:
        me = (await client.get(f"https://api.telegram.org/bot{settings.telegram_bot_token}/getMe")).json()
        if not me.get("ok"):
            raise SystemExit(f"Token bot tidak valid: {me}")
        print(f"Bot terverifikasi: @{me['result']['username']}")
        if me["result"]["username"].lower() != settings.telegram_bot_username.lstrip("@").lower():
            raise SystemExit(f"Token ini bukan milik @{settings.telegram_bot_username}.")
        if not webhook_url:
            print("Berikan base URL HTTPS sebagai argumen untuk mendaftarkan webhook.")
            return
        secret = settings.telegram_webhook_secret or secrets.token_urlsafe(24)
        result = (
            await client.post(
                f"https://api.telegram.org/bot{settings.telegram_bot_token}/setWebhook",
                json={
                    "url": f"{webhook_url}/telegram/webhook",
                    "secret_token": secret,
                    "allowed_updates": ["message", "callback_query"],
                    "drop_pending_updates": False,
                },
            )
        ).json()
        print(result)
        if not settings.telegram_webhook_secret:
            print(f"Simpan ini di .env lalu restart API:\nSITA_TELEGRAM_WEBHOOK_SECRET={secret}")


if __name__ == "__main__":
    asyncio.run(main())
