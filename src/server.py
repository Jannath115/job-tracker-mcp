"""MCP server for the job tracker.

This file only describes tools to the model and delegates to db.py.
Never print() to stdout here: with the stdio transport, stdout is the
protocol channel, and stray output corrupts it. Use
print(..., file=sys.stderr) for debugging.
"""
import sys
from pathlib import Path
from typing import Annotated, Literal

# Claude Desktop launches the server by file path, not from the project
# root, so make `from src import db` work either way.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastmcp import FastMCP
from pydantic import Field

from src import db

mcp = FastMCP("job-tracker")

Status = Literal["applied", "interviewing", "offer", "rejected", "withdrawn"]
IsoDate = Annotated[
    str, Field(description="Date in YYYY-MM-DD format, e.g. 2026-12-18")]


def _run(fn, *args, **kwargs):
    """Open a connection per call, run the db function, always close it."""
    conn = db.connect()
    try:
        return fn(conn, *args, **kwargs)
    finally:
        conn.close()


@mcp.tool
def get_current_date() -> dict:
    """Get today's date in YYYY-MM-DD format. Call this before using any
    date argument when the user says a relative date such as "today",
    "yesterday", "last Friday", or "in a week". Read-only."""
    return {"ok": True, "today": db.get_today().isoformat()}


@mcp.tool
def add_application(
    company: str,
    role: str,
    applied_date: IsoDate | None = None,
    link: str | None = None,
    notes: str = "",
) -> dict:
    """Add a new job application the user has submitted. Use when the user
    says they applied to a company or want to start tracking a role. Status
    starts as "applied" and applied_date defaults to today. Do not use this
    to change an existing application; use update_status for that. If the
    same company and role already exist, this returns a duplicate error."""
    return _run(db.add_application, company, role,
                applied_date=applied_date, link=link, notes=notes)


@mcp.tool
def update_status(
    status: Status,
    application_id: int | None = None,
    company: str | None = None,
    role: str | None = None,
) -> dict:
    """Change the status of an existing application (applied, interviewing,
    offer, rejected, or withdrawn). Use when the user reports an outcome or
    progress, such as getting an interview, an offer, or a rejection.
    Identify the application by company (plus role if the company has
    several), or by application_id. If several applications match, nothing
    is changed and the matches are returned so you can ask the user which
    one. To track a brand-new application, use add_application instead.
    Does not record contact dates; use log_contact for that."""
    return _run(db.update_status, status, application_id=application_id,
                company=company, role=role)


@mcp.tool
def log_contact(
    application_id: int | None = None,
    company: str | None = None,
    role: str | None = None,
    contact_date: IsoDate | None = None,
    next_followup_date: IsoDate | None = None,
) -> dict:
    """Record that the user contacted a company or heard back from them (an
    email sent, a follow-up, a recruiter call, or a reply that does not
    change the application's status). Updates the last contact date
    (default today) and optionally sets when to follow up next. Use when
    the user says they followed up, emailed, or spoke with someone. If the
    reply is a rejection, an offer, or an interview invitation, use
    update_status instead. Does not change the application's status."""
    return _run(db.log_contact, application_id=application_id,
                company=company, role=role, contact_date=contact_date,
                next_followup_date=next_followup_date)

@mcp.tool
def list_applications(
    status: Status | None = None,
    company: str | None = None,
    limit: int = 50,
) -> dict:
    """List the user's job applications, optionally filtered by status or
    company. Read-only. Use for overview questions such as "what's my
    pipeline?", "show my interviews", or "what did I apply to at Google?".
    To find applications that need follow-up, use get_followups_due instead."""
    return _run(db.list_applications, status=status, company=company,
                limit=limit)


@mcp.tool
def get_followups_due(days_since_contact: int = 7) -> dict:
    """List active applications (status applied or interviewing) that need
    a follow-up: either their scheduled follow-up date has passed, or there
    has been no contact in the last N days (default 7). Read-only. Use when
    the user asks who they need to follow up with, what is overdue, or who
    they have not heard from. Applications that are rejected, withdrawn, or
    at the offer stage are never included."""
    return _run(db.get_followups_due, days_since_contact=days_since_contact)


@mcp.tool
def add_note(
    note: str,
    application_id: int | None = None,
    company: str | None = None,
    role: str | None = None,
) -> dict:
    """Add a note to an existing application, such as interview details,
    names, or a reminder. Notes are appended and never overwrite earlier
    notes. Use when the user wants to remember something about an
    application. Does not record contact (use log_contact) or change status
    (use update_status)."""
    return _run(db.add_note, note, application_id=application_id,
                company=company, role=role)


if __name__ == "__main__":
    mcp.run()