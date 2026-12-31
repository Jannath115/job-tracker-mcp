"""Shared helpers for the eval suite: load cases, build databases, call tools.

Used by the validation tests today and by the runner on Day 6.
(Day 6 will route model tool calls through the MCP client instead of
calling db directly, so the model sees exactly what Claude Desktop sees.)
"""
import os
from datetime import date
from pathlib import Path

import yaml

from src import db

CASES_PATH = Path(__file__).resolve().parent / "cases.yaml"
FIELDS = ["company", "role", "status", "applied_date",
          "last_contact_date", "next_followup_date", "link", "notes"]
WRITE_TOOLS = {"add_application", "update_status", "log_contact", "add_note"}
READ_TOOLS = {"list_applications", "get_followups_due", "get_current_date"}


def _normalize(obj):
    """YAML turns unquoted dates into date objects. Convert them to ISO strings."""
    if isinstance(obj, dict):
        return {k: _normalize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize(v) for v in obj]
    if isinstance(obj, date):
        return obj.isoformat()
    return obj


def load_suite(path=CASES_PATH):
    return _normalize(yaml.safe_load(Path(path).read_text()))


def full_row(row):
    out = {f: None for f in FIELDS}
    out["notes"] = ""
    out.update(row)
    return out


def make_db(rows, path):
    """Create a fresh database file holding these rows (ids 1..n, in order)."""
    path = str(path)
    if os.path.exists(path):
        os.remove(path)
    conn = db.connect(path)
    for i, row in enumerate(rows, start=1):
        r = full_row(row)
        conn.execute(
            "INSERT INTO applications (id, company, role, status, applied_date, "
            "last_contact_date, next_followup_date, link, notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (i, *[r[f] for f in FIELDS]),
        )
    conn.commit()
    return conn


def dump_db(conn):
    cols = ", ".join(FIELDS)
    rows = conn.execute(f"SELECT id, {cols} FROM applications ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def call_tool(conn, name, args):
    if name == "get_current_date":
        return {"ok": True, "today": db.get_today().isoformat()}
    if name not in WRITE_TOOLS | READ_TOOLS:
        return {"ok": False, "code": "unknown_tool",
                "message": f"No tool named {name}."}
    try:
        return getattr(db, name)(conn, **args)
    except TypeError as e:
        return {"ok": False, "code": "invalid_input",
                "message": f"Bad arguments: {e}"}