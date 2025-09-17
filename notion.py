# notion.py
# Notion helpers with .env loading, fast-fail checks, and property auto-detection

import os
from functools import lru_cache
from dotenv import load_dotenv

# Ensure .env is loaded even if this module is imported early
load_dotenv(override=True)

from notion_client import Client

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_DB_ID = os.getenv("NOTION_DATABASE_ID")

if not NOTION_TOKEN:
    raise RuntimeError(
        "NOTION_TOKEN missing. Paste your Notion Internal Integration Secret "
        "(starts with 'secret_') into .env"
    )
if not NOTION_DB_ID or NOTION_DB_ID.lower() == "none":
    raise RuntimeError(
        "NOTION_DATABASE_ID missing. Put your DB id (e.g., 270ca741810480cfb3bac1977ec1985e) into .env"
    )

# Notion client (default Notion-Version is fine for these endpoints)
notion = Client(auth=NOTION_TOKEN)

@lru_cache
def _resolve_db_props() -> dict:
    """
    Auto-detect property names by type so your Notion property labels
    don't need to match the code exactly.
    Returns keys: title, status, assignee, due, source, (optional) notes
    """
    db = notion.databases.retrieve(NOTION_DB_ID)
    props = db["properties"]
    out: dict[str, str] = {}

    for name, p in props.items():
        t = p.get("type")
        if t == "title":
            out["title"] = name
        elif t == "status" and "status" not in out:
            out["status"] = name
        elif t == "people" and "assignee" not in out:
            out["assignee"] = name
        elif t == "date" and "due" not in out:
            out["due"] = name
        elif t == "url" and "source" not in out:
            out["source"] = name
        elif t == "rich_text" and name.lower() == "notes":
            out["notes"] = name

    if "title" not in out:
        raise RuntimeError("Your Notion database needs a Title property (e.g., 'Name').")
    return out

def create_task(*, title: str, source_url: str | None = None,
                assignees: list[str] | None = None, due: str | None = None,
                status: str = "To Do") -> str:
    """
    Create a Notion task row and return the page URL.
    - title: main title (we trim to 200 chars; full text can go into 'Notes' if present)
    - source_url: t.me link (public) or telegram:chat_id/msg_id reference
    - assignees: list of Notion user IDs
    - due: YYYY-MM-DD
    - status: default 'To Do'
    """
    names = _resolve_db_props()

    props: dict = {
        names["title"]: {"title": [{"text": {"content": title[:200]}}]},
    }
    if "status" in names:
        props[names["status"]] = {"status": {"name": status}}
    if assignees and "assignee" in names:
        props[names["assignee"]] = {
            "people": [{"object": "user", "id": uid} for uid in assignees]
        }
    if due and "due" in names:
        props[names["due"]] = {"date": {"start": due}}
    if source_url and "source" in names:
        props[names["source"]] = {"url": source_url}

    # If we truncated the title and a 'Notes' rich_text property exists, store full text there.
    if "notes" in names and len(title) > 200:
        props[names["notes"]] = {"rich_text": [{"text": {"content": title}}]}

    page = notion.pages.create(parent={"database_id": NOTION_DB_ID}, properties=props)
    return page["url"]
