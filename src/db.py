"""Database layer for the job tracker.

Pure Python + SQLite. No MCP code lives here, so every behavior in
docs/tools.md can be unit-tested without a model.
"""
import functools
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "tracker.db"

STATUSES = ("applied", "interviewing", "offer", "rejected", "withdrawn")
ACTIVE_STATUSES = ("applied", "interviewing")


# ---------------------------------------------------------------- helpers
class InvalidInput(Exception):
    """Raised for bad arguments. Converted to an 'invalid_input' result."""


def _ok(**fields):
    return {"ok": True, **fields}


def _err(code, message, **extra):
    return {"ok": False, "code": code, "message": message, **extra}


def _safe(fn):
    """Turn InvalidInput exceptions into the standard error envelope."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except InvalidInput as e:
            return _err("invalid_input", str(e))
    return wrapper


def _parse_iso(value, field):
    """Strict YYYY-MM-DD parsing. Returns a date object."""
    if not isinstance(value, str) or len(value.strip()) != 10:
        raise InvalidInput(
            f"{field} must be a date in YYYY-MM-DD format, got {value!r}.")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise InvalidInput(
            f"{field} must be a real calendar date in YYYY-MM-DD format, "
            f"got {value!r}.")


def get_today():
    """The single source of 'today'. Tests and evals pin it with the
    JOB_TRACKER_TODAY environment variable (YYYY-MM-DD)."""
    pinned = os.environ.get("JOB_TRACKER_TODAY")
    if pinned:
        return _parse_iso(pinned, "JOB_TRACKER_TODAY")
    return date.today()


def _clean_text(value, field, max_len, required=True):
    if value is None:
        if required:
            raise InvalidInput(f"{field} is required.")
        return None
    if not isinstance(value, str):
        raise InvalidInput(f"{field} must be text.")
    value = value.strip()
    if required and not value:
        raise InvalidInput(f"{field} must not be empty.")
    if len(value) > max_len:
        raise InvalidInput(f"{field} must be at most {max_len} characters.")
    return value


def _check_status(status):
    if status not in STATUSES:
        raise InvalidInput(
            f"Invalid status {status!r}. Allowed: {', '.join(STATUSES)}.")
    return status


def _app(row):
    """sqlite Row -> Application dict (see docs/tools.md 1.5)."""
    return {
        "id": row["id"],
        "company": row["company"],
        "role": row["role"],
        "status": row["status"],
        "applied_date": row["applied_date"],
        "last_contact_date": row["last_contact_date"],
        "next_followup_date": row["next_followup_date"],
        "link": row["link"],
        "notes": row["notes"],
    }


def _get(conn, application_id):
    return conn.execute(
        "SELECT * FROM applications WHERE id = ?", (application_id,)
    ).fetchone()


def _resolve(conn, application_id, company, role):
    """Find exactly one application (docs/tools.md 1.3).

    Returns (row, None) on success or (None, error_dict).
    Raises InvalidInput if no identifier was given.
    """
    if application_id is not None:
        if not isinstance(application_id, int) or isinstance(application_id, bool):
            raise InvalidInput("application_id must be an integer.")
        row = _get(conn, application_id)
        if row is None:
            return None, _err(
                "not_found", f"No application with id {application_id}.")
        return row, None

    if not isinstance(company, str) or not company.strip():
        raise InvalidInput("Provide either application_id or company.")
    company = company.strip()
    role = role.strip() if isinstance(role, str) and role.strip() else None

    rows = conn.execute(
        "SELECT * FROM applications "
        "WHERE lower(trim(company)) = lower(?) ORDER BY id",
        (company,),
    ).fetchall()
    if role:
        rows = [r for r in rows if role.lower() in r["role"].lower()]

    if not rows:
        label = f"'{company}'" + (f" with a role matching '{role}'" if role else "")
        return None, _err("not_found", f"No application found for {label}.")
    if len(rows) > 1:
        matches = [
            {"id": r["id"], "company": r["company"],
             "role": r["role"], "status": r["status"]}
            for r in rows
        ]
        return None, _err(
            "ambiguous",
            f"{len(rows)} applications match '{company}'. Ask the user which "
            f"one, or retry with application_id.",
            matches=matches,
        )
    return rows[0], None


# ------------------------------------------------------------- connection
def get_db_path():
    return os.environ.get("JOB_TRACKER_DB", str(DEFAULT_DB_PATH))


def connect(db_path=None):
    """Open a connection and make sure the schema exists."""
    conn = sqlite3.connect(db_path or get_db_path())
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_PATH.read_text())
    return conn


# ------------------------------------------------------------------ tools
@_safe
def add_application(conn, company, role, applied_date=None, link=None, notes=""):
    company = _clean_text(company, "company", 100)
    role = _clean_text(role, "role", 100)
    link = _clean_text(link, "link", 500, required=False)
    notes = _clean_text(notes, "notes", 1000, required=False) or ""
    applied = (_parse_iso(applied_date, "applied_date")
               if applied_date is not None else get_today())

    existing = conn.execute(
        "SELECT * FROM applications "
        "WHERE lower(trim(company)) = lower(?) AND lower(trim(role)) = lower(?)",
        (company, role),
    ).fetchone()
    if existing:
        return _err(
            "duplicate",
            f"An application for {company} / {role} already exists "
            f"(id {existing['id']}). Use update_status or add_note instead.",
            existing=_app(existing),
        )

    cur = conn.execute(
        "INSERT INTO applications (company, role, status, applied_date, link, notes) "
        "VALUES (?, ?, 'applied', ?, ?, ?)",
        (company, role, applied.isoformat(), link, notes),
    )
    conn.commit()
    return _ok(application=_app(_get(conn, cur.lastrowid)))


@_safe
def update_status(conn, status, application_id=None, company=None, role=None):
    _check_status(status)
    row, err = _resolve(conn, application_id, company, role)
    if err:
        return err
    previous = row["status"]
    changed = previous != status
    if changed:
        conn.execute("UPDATE applications SET status = ? WHERE id = ?",
                     (status, row["id"]))
        conn.commit()
    return _ok(application=_app(_get(conn, row["id"])),
               previous_status=previous, changed=changed)


@_safe
def log_contact(conn, application_id=None, company=None, role=None,
                contact_date=None, next_followup_date=None):
    contact = (_parse_iso(contact_date, "contact_date")
               if contact_date is not None else get_today())
    nxt = (_parse_iso(next_followup_date, "next_followup_date")
           if next_followup_date is not None else None)
    if nxt is not None and nxt < contact:
        raise InvalidInput(
            "next_followup_date must not be before contact_date.")

    row, err = _resolve(conn, application_id, company, role)
    if err:
        return err

    if nxt is not None:
        new_next = nxt.isoformat()
    else:
        existing = row["next_followup_date"]
        # A follow-up date that is now in the past (relative to this
        # contact) is stale; a future one is kept.
        new_next = None if (existing and existing <= contact.isoformat()) else existing

    conn.execute(
        "UPDATE applications SET last_contact_date = ?, next_followup_date = ? "
        "WHERE id = ?",
        (contact.isoformat(), new_next, row["id"]),
    )
    conn.commit()
    return _ok(application=_app(_get(conn, row["id"])))


@_safe
def list_applications(conn, status=None, company=None, limit=50):
    if status is not None:
        _check_status(status)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
        raise InvalidInput("limit must be an integer from 1 to 200.")

    sql = "SELECT * FROM applications WHERE 1=1"
    params = []
    if status is not None:
        sql += " AND status = ?"
        params.append(status)
    if company is not None and company.strip():
        sql += " AND lower(trim(company)) = lower(?)"
        params.append(company.strip())
    sql += " ORDER BY applied_date IS NULL, applied_date DESC, id"
    sql += " LIMIT ?"
    params.append(limit + 1)          # fetch one extra to detect truncation

    rows = conn.execute(sql, params).fetchall()
    truncated = len(rows) > limit
    rows = rows[:limit]
    result = _ok(count=len(rows), applications=[_app(r) for r in rows])
    if truncated:
        result["truncated"] = True
    return result


@_safe
def get_followups_due(conn, days_since_contact=7):
    if (not isinstance(days_since_contact, int)
            or isinstance(days_since_contact, bool)
            or not 1 <= days_since_contact <= 365):
        raise InvalidInput("days_since_contact must be an integer from 1 to 365.")

    today = get_today()
    placeholders = ",".join("?" for _ in ACTIVE_STATUSES)
    rows = conn.execute(
        f"SELECT * FROM applications WHERE status IN ({placeholders}) ORDER BY id",
        ACTIVE_STATUSES,
    ).fetchall()

    due = []   # (days_overdue, id, entry)
    for r in rows:
        ref = r["last_contact_date"] or r["applied_date"]
        days_since = ((today - _parse_iso(ref, "date")).days
                      if ref else None)

        if r["next_followup_date"]:
            nf = _parse_iso(r["next_followup_date"], "next_followup_date")
            if nf > today:
                continue                       # scheduled on purpose
            overdue = (today - nf).days
            reason = (f"Follow-up date {nf.isoformat()} has passed"
                      if nf < today else "Follow-up is scheduled for today")
        else:
            if days_since is None or days_since < days_since_contact:
                continue
            overdue = days_since - days_since_contact
            reason = f"No contact for {days_since} days"

        due.append((overdue, r["id"], {
            "application": _app(r),
            "days_since_contact": days_since,
            "reason": reason,
        }))

    due.sort(key=lambda t: (-t[0], t[1]))
    followups = [entry for _, _, entry in due]
    return _ok(today=today.isoformat(), count=len(followups),
               followups=followups)


@_safe
def add_note(conn, note, application_id=None, company=None, role=None):
    note = _clean_text(note, "note", 1000)
    row, err = _resolve(conn, application_id, company, role)
    if err:
        return err
    line = f"[{get_today().isoformat()}] {note}"
    existing = row["notes"] or ""
    new_notes = f"{existing}\n{line}" if existing else line
    conn.execute("UPDATE applications SET notes = ? WHERE id = ?",
                 (new_notes, row["id"]))
    conn.commit()
    return _ok(application=_app(_get(conn, row["id"])))