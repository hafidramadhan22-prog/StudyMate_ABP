import json
from datetime import datetime, timedelta
from html import escape

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import (
    MeetingParticipant,
    OutboxEvent,
    ProcessedTelegramUpdate,
    TelegramAccount,
    TelegramActionToken,
    TelegramLinkToken,
)
from .security import new_token, token_hash
from .services import get_meeting, respond_meeting


class TelegramClient:
    def __init__(self, token: str | None = None):
        self.token = token or settings.telegram_bot_token

    async def call(self, method: str, payload: dict) -> dict:
        if not self.token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN belum dikonfigurasi.")
        timeout = max(15, int(payload.get("timeout", 0)) + 10)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(f"https://api.telegram.org/bot{self.token}/{method}", json=payload)
            response.raise_for_status()
            result = response.json()
            if not result.get("ok"):
                raise RuntimeError(result.get("description", "Telegram API gagal."))
            return result["result"]

    async def send_message(self, chat_id: str, text: str, reply_markup: dict | None = None) -> None:
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        await self.call("sendMessage", payload)

    async def answer_callback(self, callback_id: str, text: str) -> None:
        await self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def create_link_token(db: Session, telegram_user_id: str, chat_id: str, username: str | None) -> str:
    raw = new_token(24)
    db.add(
        TelegramLinkToken(
            token_hash=token_hash(raw),
            telegram_user_id=telegram_user_id,
            chat_id=chat_id,
            username=username,
            expires_at=datetime.utcnow() + timedelta(minutes=settings.telegram_link_minutes),
        )
    )
    db.commit()
    return raw


def link_preview(db: Session, raw: str) -> dict:
    token = db.scalar(select(TelegramLinkToken).where(TelegramLinkToken.token_hash == token_hash(raw)))
    if not token:
        return {"tokenStatus": "invalid", "message": "Tautan tidak valid."}
    if token.used_at:
        return {"tokenStatus": "used", "message": "Tautan sudah pernah digunakan."}
    if token.expires_at <= datetime.utcnow():
        return {"tokenStatus": "expired", "message": "Tautan sudah kedaluwarsa."}
    conflict = db.scalar(select(TelegramAccount).where(TelegramAccount.telegram_user_id == token.telegram_user_id, TelegramAccount.revoked_at.is_(None)))
    if conflict:
        return {"tokenStatus": "conflict", "telegramUsername": token.username, "message": "Akun Telegram sudah tertaut."}
    return {"tokenStatus": "valid", "telegramUsername": token.username}


def confirm_link(db: Session, raw: str, user_id: str) -> TelegramAccount:
    token = db.scalar(select(TelegramLinkToken).where(TelegramLinkToken.token_hash == token_hash(raw)))
    preview = link_preview(db, raw)
    if preview["tokenStatus"] != "valid" or not token:
        raise HTTPException(status_code=409, detail=preview.get("message", "Tautan tidak dapat digunakan."))
    old = db.scalar(select(TelegramAccount).where(TelegramAccount.user_id == user_id))
    if old:
        old.telegram_user_id = token.telegram_user_id
        old.chat_id = token.chat_id
        old.username = token.username
        old.linked_at = datetime.utcnow()
        old.revoked_at = None
        account = old
    else:
        account = TelegramAccount(user_id=user_id, telegram_user_id=token.telegram_user_id, chat_id=token.chat_id, username=token.username)
        db.add(account)
    token.used_at = datetime.utcnow()
    db.commit()
    return account


def account_by_telegram(db: Session, telegram_user_id: str) -> TelegramAccount | None:
    return db.scalar(select(TelegramAccount).where(TelegramAccount.telegram_user_id == telegram_user_id, TelegramAccount.revoked_at.is_(None)))


def pending_keyboard(db: Session, participant: MeetingParticipant) -> dict:
    rows = []
    ids = []
    for response, label in (("accepted", "✅ Hadir"), ("declined", "❌ Tidak hadir")):
        short = new_token(8)[:12]
        db.add(TelegramActionToken(id=short, participant_id=participant.id, response=response, expires_at=datetime.utcnow() + timedelta(days=14)))
        ids.append((short, label))
    db.commit()
    rows.append([{"text": label, "callback_data": f"rsp:{short}"} for short, label in ids])
    return {"inline_keyboard": rows}


async def handle_update(db: Session, update: dict, client: TelegramClient) -> None:
    update_id = update.get("update_id")
    if update_id is None or db.get(ProcessedTelegramUpdate, update_id):
        return
    db.add(ProcessedTelegramUpdate(update_id=update_id))
    db.commit()

    if "callback_query" in update:
        callback = update["callback_query"]
        data = callback.get("data", "")
        telegram_user_id = str(callback.get("from", {}).get("id", ""))
        if not data.startswith("rsp:"):
            await client.answer_callback(callback["id"], "Aksi tidak dikenal.")
            return
        action = db.get(TelegramActionToken, data[4:])
        account = account_by_telegram(db, telegram_user_id)
        if not action or action.used_at or action.expires_at <= datetime.utcnow() or not account:
            await client.answer_callback(callback["id"], "Aksi tidak valid atau kedaluwarsa.")
            return
        participant = db.get(MeetingParticipant, action.participant_id)
        if not participant or participant.user_id != account.user_id:
            await client.answer_callback(callback["id"], "Aksi ini bukan milik akun Anda.")
            return
        respond_meeting(db, account.user, participant.meeting_id, action.response)
        action.used_at = datetime.utcnow()
        db.commit()
        await client.answer_callback(callback["id"], "Respons tersimpan di SiTa.")
        return

    message = update.get("message") or {}
    sender = message.get("from") or {}
    chat = message.get("chat") or {}
    text = (message.get("text") or "").split("@", 1)[0].strip().lower()
    telegram_user_id, chat_id = str(sender.get("id", "")), str(chat.get("id", ""))
    if not telegram_user_id or not chat_id:
        return
    if chat.get("type") not in {None, "private"}:
        await client.send_message(chat_id, "Gunakan bot SiTa melalui chat pribadi untuk menjaga data meeting.")
        return
    account = account_by_telegram(db, telegram_user_id)
    if text.startswith("/start"):
        if account:
            await client.send_message(chat_id, "Akun Telegram ini sudah terhubung ke SiTa. Gunakan /agenda atau /undangan.")
            return
        raw = create_link_token(db, telegram_user_id, chat_id, sender.get("username"))
        url = f"{settings.public_web_url.rstrip('/')}/link/telegram?token={raw}"
        await client.send_message(chat_id, f"Hubungkan Telegram ke akun dosen SiTa melalui tautan sekali pakai ini:\n{escape(url)}\n\nTautan berlaku {settings.telegram_link_minutes} menit.")
        return
    if not account:
        await client.send_message(chat_id, "Akun belum terhubung. Ketik /start untuk membuat tautan aman.")
        return
    if text.startswith("/agenda") or text.startswith("/undangan"):
        pending_only = text.startswith("/undangan")
        items = list(db.scalars(select(MeetingParticipant).where(MeetingParticipant.user_id == account.user_id).order_by(MeetingParticipant.id.desc())).all())
        items = [item for item in items if not pending_only or item.response == "pending"][:10]
        if not items:
            await client.send_message(chat_id, "Belum ada agenda yang sesuai.")
        for participant in items:
            meeting = get_meeting(db, participant.meeting_id)
            body = f"<b>{escape(meeting.title)}</b>\n{meeting.meeting_date:%d-%m-%Y} · {meeting.start_time:%H:%M}–{meeting.end_time:%H:%M} WIB\n{escape(meeting.location)}\n\n{escape(meeting.agenda)}\nStatus: {participant.response}"
            keyboard = pending_keyboard(db, participant) if participant.response == "pending" else None
            await client.send_message(chat_id, body, keyboard)
        return
    await client.send_message(chat_id, "Perintah SiTa:\n/start — hubungkan akun\n/agenda — lihat agenda\n/undangan — respons undangan")


async def process_outbox_once(db: Session, client: TelegramClient) -> int:
    events = list(
        db.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.kind.in_(("meeting.created", "meeting.response_changed", "meeting.cancelled")),
                OutboxEvent.processed_at.is_(None),
                OutboxEvent.attempts < 5,
            )
            .order_by(OutboxEvent.created_at)
            .limit(20)
        ).all()
    )
    processed = 0
    for event in events:
        try:
            meeting = get_meeting(db, event.aggregate_id)
            targets: list[tuple[TelegramAccount, MeetingParticipant | None]] = []
            if event.kind in {"meeting.created", "meeting.cancelled"}:
                for participant in meeting.participants:
                    account = db.scalar(select(TelegramAccount).where(TelegramAccount.user_id == participant.user_id, TelegramAccount.revoked_at.is_(None)))
                    if account:
                        targets.append((account, participant))
            elif event.kind == "meeting.response_changed":
                account = db.scalar(select(TelegramAccount).where(TelegramAccount.user_id == meeting.creator_id, TelegramAccount.revoked_at.is_(None)))
                if account:
                    targets.append((account, None))
            for account, participant in targets:
                prefix = "Event dibatalkan" if event.kind == "meeting.cancelled" else ("Respons peserta berubah" if event.kind == "meeting.response_changed" else "Undangan meeting baru")
                body = f"<b>{prefix}</b>\n{escape(meeting.title)}\n{meeting.meeting_date:%d-%m-%Y} · {meeting.start_time:%H:%M}–{meeting.end_time:%H:%M} WIB\n{escape(meeting.location)}"
                keyboard = pending_keyboard(db, participant) if event.kind == "meeting.created" and participant else None
                await client.send_message(account.chat_id, body, keyboard)
            event.processed_at = datetime.utcnow()
            processed += 1
        except Exception:
            event.attempts += 1
        db.commit()
    return processed
