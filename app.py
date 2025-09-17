# app.py
# Telegram -> Notion Tasks bot (polling)
# - Loads .env BEFORE importing Notion helpers
# - Has clear startup checks & safe defaults
# - Works in DMs (/todo <text>) and in groups as a reply to a message (/todo)

import os
import logging
from dotenv import load_dotenv

# Load environment variables ASAP so other modules can read them
load_dotenv(override=True)

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

# Optional rate limiter: works if you installed the extra:
#   pip install "python-telegram-bot[rate-limiter]==22.3"
# Otherwise we just skip it.
try:
    from telegram.ext import AIORateLimiter  # type: ignore
except Exception:  # pragma: no cover
    AIORateLimiter = None  # type: ignore

from notion import create_task
# If you already have parser.py, keep using it. If not, we fall back to a simple inline parser.
try:
    from parser import parse_args  # type: ignore
except Exception:
    # Minimal inline parser: @assignee, due:YYYY-MM-DD or due:tomorrow, #project (ignored for now)
    import re
    from datetime import datetime, timedelta

    def parse_args(text: str, user_map: dict[str, str]):
        assignees = []
        for at in re.findall(r"@([\w\d_]+)", text or ""):
            key = at.lower()
            if key in user_map:
                assignees.append(user_map[key])

        due = None
        m = re.search(r"\bdue:([^\s]+)", text or "", re.I)
        if m:
            token = m.group(1).lower()
            if token in {"today"}:
                due = datetime.utcnow().date().isoformat()
            elif token in {"tomorrow"}:
                due = (datetime.utcnow().date() + timedelta(days=1)).isoformat()
            else:
                # very light parsing: expect YYYY-MM-DD
                try:
                    y, mo, d = map(int, token.split("-"))
                    due = datetime(y, mo, d).date().isoformat()
                except Exception:
                    pass

        project = None  # reserved for future use: re.findall(r"#([\w\-]+)", text or "")
        return {"assignees": assignees, "due": due, "project": project}

# --- Startup validation -------------------------------------------------------

BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("TELEGRAM_TOKEN is missing. Put it in .env next to app.py")
if ":" not in BOT_TOKEN or not BOT_TOKEN.split(":")[0].isdigit():
    raise RuntimeError("TELEGRAM_TOKEN format looks wrong. Paste the exact token from @BotFather.")

# Map Telegram usernames -> Notion user IDs (users should run /linkme once)
USER_MAP: dict[str, str] = {}  # e.g. {"alessandro": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"}

# --- Helpers -----------------------------------------------------------------

def build_msg_link(chat, msg_id: int) -> str:
    """
    Public groups/channels have a username -> clickable t.me link.
    Private groups don't -> store a reference string (still useful).
    """
    if getattr(chat, "username", None):
        return f"https://t.me/{chat.username}/{msg_id}"
    return f"telegram:chat_id={chat.id}&msg_id={msg_id}"

# --- Handlers ----------------------------------------------------------------

async def todo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.effective_message
    base_text, source_url = None, None

    if m.reply_to_message:  # /todo used as a reply in a chat
        src = m.reply_to_message
        base_text = (src.text or src.caption or "").strip()
        source_url = build_msg_link(update.effective_chat, src.message_id)
    else:  # /todo <text>
        base_text = " ".join(context.args).strip()

    if not base_text:
        return await m.reply_text("Tip: reply to a message with /todo, or run /todo <text>")

    meta = parse_args(m.text or "", USER_MAP)

    try:
        url = create_task(
            title=base_text,
            source_url=source_url,
            assignees=meta["assignees"],
            due=meta["due"],
        )
        await m.reply_text(f"✅ Sent to Notion: {url}")
    except Exception:
        logging.exception("Notion error")
        await m.reply_text("⚠️ Couldn't create the Notion task. Check tokens, DB sharing, and property types.")

async def linkme(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /linkme your@email.com
    Links the caller's Telegram username to a Notion user id (so @mention assigns).
    """
    if not context.args:
        return await update.message.reply_text("Usage: /linkme <your-email-in-notion>")

    from notion_client import Client  # lazy import to avoid startup cost
    email = context.args[0].lower()
    notion = Client(auth=os.getenv("NOTION_TOKEN"))
    users = notion.users.list()
    match = None
    for u in users.get("results", []):
        p = u.get("person")
        if p and p.get("email", "").lower() == email:
            match = u["id"]
            break
    if not match:
        return await update.message.reply_text("Couldn't find that email in Notion users.")
    tg_username = (update.effective_user.username or str(update.effective_user.id)).lower()
    USER_MAP[tg_username] = match
    await update.message.reply_text("Linked! Mention @yourusername next time to assign.")

# --- Main --------------------------------------------------------------------

def main():
    logging.basicConfig(level=logging.INFO)

    builder = Application.builder().token(BOT_TOKEN)
    if AIORateLimiter:
        builder = builder.rate_limiter(AIORateLimiter())

    app = builder.build()
    app.add_handler(CommandHandler("todo", todo))
    app.add_handler(CommandHandler("linkme", linkme))

    # Polling = easiest to run locally or on simple hosting
    app.run_polling()

if __name__ == "__main__":
    main()

