# telegram-notion-bot

Telegram → Notion bot. Paste/forward items in Telegram and create rows in a Notion database.

DM your bot: /todo buy milk → you should get a Notion URL back.

In a group: reply to any message with /todo → a Notion task appears (Source link if group is public)

## Quick start
```bash
python -m venv .venv
# mac/linux: source .venv/bin/activate
# windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# set secrets
cp .env.example .env  # then edit .env and fill TELEGRAM_TOKEN, NOTION_TOKEN, NOTION_DATABASE_ID

# run
python app.py
