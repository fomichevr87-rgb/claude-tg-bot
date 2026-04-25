"""Personal Telegram chat bot powered by Claude (Anthropic API).

Long-polling, no webhook required. Conversation history per chat,
in-memory (resets on restart). Whitelist by Telegram user ID.
"""
from __future__ import annotations

import logging
import os
from typing import Final

from anthropic import Anthropic
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("claude-tg-bot")

# ────────────────────────── config ──────────────────────────

TELEGRAM_TOKEN: Final[str] = os.environ["TELEGRAM_TOKEN"]
ANTHROPIC_API_KEY: Final[str] = os.environ["ANTHROPIC_API_KEY"]

MODEL: Final[str] = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")
SYSTEM_PROMPT: Final[str] = os.environ.get(
    "SYSTEM_PROMPT",
    "Ты — Claude, AI-ассистент Anthropic. Отвечай по делу, без лишних "
    "оговорок. По умолчанию говори по-русски; если пользователь пишет "
    "на другом языке, переключайся на него.",
)
MAX_HISTORY: Final[int] = int(os.environ.get("MAX_HISTORY", "20"))
MAX_TOKENS: Final[int] = int(os.environ.get("MAX_TOKENS", "2048"))

_raw_allow = os.environ.get("ALLOWED_USER_IDS", "").strip()
ALLOWED_USERS: Final[set[int]] = (
    {int(uid.strip()) for uid in _raw_allow.split(",") if uid.strip()}
    if _raw_allow
    else set()
)

TELEGRAM_LIMIT: Final[int] = 4000  # Telegram hard cap is 4096

# ────────────────────────── state ──────────────────────────

anthropic = Anthropic(api_key=ANTHROPIC_API_KEY)

# Per-chat conversation store. Resets on process restart.
conversations: dict[int, list[dict]] = {}


def is_allowed(user_id: int) -> bool:
    """Whitelist check; if no whitelist configured, allow everyone (public mode)."""
    if not ALLOWED_USERS:
        return True
    return user_id in ALLOWED_USERS


# ────────────────────────── handlers ──────────────────────────


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.message
    if user is None or msg is None:
        return
    if not is_allowed(user.id):
        await msg.reply_text(
            f"Этот бот приватный. Ваш Telegram ID: {user.id}\n"
            "Передайте его владельцу бота, чтобы добавить в whitelist."
        )
        return
    await msg.reply_text(
        "Привет. Я бот на базе Claude.\n"
        "Просто пиши вопрос. Команды:\n"
        "/reset — очистить контекст диалога\n"
        "/id — показать ваш Telegram ID"
    )


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    chat = update.effective_chat
    msg = update.message
    if user is None or chat is None or msg is None:
        return
    if not is_allowed(user.id):
        return
    conversations.pop(chat.id, None)
    await msg.reply_text("Контекст очищен.")


async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    msg = update.message
    if user is None or msg is None:
        return
    await msg.reply_text(f"Ваш Telegram ID: {user.id}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    chat = update.effective_chat
    msg = update.message
    if user is None or chat is None or msg is None or not msg.text:
        return

    if not is_allowed(user.id):
        await msg.reply_text(
            f"Этот бот приватный. Ваш Telegram ID: {user.id}"
        )
        return

    text = msg.text.strip()
    if not text:
        return

    history = conversations.setdefault(chat.id, [])
    history.append({"role": "user", "content": text})

    # Trim history (keep most recent MAX_HISTORY messages)
    if len(history) > MAX_HISTORY:
        del history[: len(history) - MAX_HISTORY]

    await context.bot.send_chat_action(chat_id=chat.id, action=ChatAction.TYPING)

    try:
        response = anthropic.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=history,
        )
    except Exception as exc:  # noqa: BLE001 — surface any API failure to user
        logger.exception("Anthropic API call failed")
        await msg.reply_text(f"Ошибка API: {type(exc).__name__}: {exc}")
        # Roll back the user message we just appended so /reset isn't required
        history.pop()
        return

    reply = "".join(block.text for block in response.content if block.type == "text")
    if not reply:
        reply = "[пустой ответ]"

    history.append({"role": "assistant", "content": reply})

    # Telegram: split long responses
    for start in range(0, len(reply), TELEGRAM_LIMIT):
        await msg.reply_text(reply[start : start + TELEGRAM_LIMIT])


def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    whitelist_status = (
        f"on ({len(ALLOWED_USERS)} user(s))" if ALLOWED_USERS else "OFF (public!)"
    )
    logger.info("Bot starting | model=%s | whitelist=%s", MODEL, whitelist_status)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
