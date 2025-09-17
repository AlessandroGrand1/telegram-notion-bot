import re
from dateutil.parser import parse as parse_date

def parse_args(text: str, user_map: dict[str, str]):
    assignees = []
    for at in re.findall(r"@([\w\d_]+)", text or ""):
        key = at.lower()
        if key in user_map:
            assignees.append(user_map[key])
    due = None
    m = re.search(r"\bdue:([^\s]+)", text or "", re.I)
    if m:
        try:
            due = parse_date(m.group(1)).date().isoformat()
        except Exception:
            pass
    project = next(iter(re.findall(r"#([\w\-]+)", text or "")), None)
    return {"assignees": assignees, "due": due, "project": project}

