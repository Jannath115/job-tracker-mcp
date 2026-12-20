import asyncio
import json

import pytest
from fastmcp import Client

from src import db, seed
from src.server import mcp

TODAY = "2026-12-18"
EXPECTED_TOOLS = {
    "get_current_date", "add_application", "update_status", "log_contact",
    "list_applications", "get_followups_due", "add_note",
}


@pytest.fixture(autouse=True)
def seeded_env(tmp_path, monkeypatch):
    """Every test gets a fresh seeded database and a pinned date."""
    monkeypatch.setenv("JOB_TRACKER_TODAY", TODAY)
    monkeypatch.setenv("JOB_TRACKER_DB", str(tmp_path / "server_test.db"))
    conn = db.connect()
    seed.seed(conn)
    conn.close()


def _payload(result):
    """Read a tool result: structured .data first, JSON text as fallback."""
    data = getattr(result, "data", None)
    if isinstance(data, dict):
        return data
    return json.loads(result.content[0].text)


def call(name, args=None):
    async def go():
        async with Client(mcp) as client:
            return await client.call_tool(name, args or {})
    return _payload(asyncio.run(go()))


def list_tools():
    async def go():
        async with Client(mcp) as client:
            return await client.list_tools()
    return asyncio.run(go())


def test_exposes_exactly_the_expected_tools():
    assert {t.name for t in list_tools()} == EXPECTED_TOOLS


def test_every_tool_has_a_real_description():
    for t in list_tools():
        assert t.description and len(t.description) > 80, t.name


def test_status_enum_is_in_the_schema():
    tool = next(t for t in list_tools() if t.name == "update_status")
    schema = getattr(tool, "input_schema", None) or tool.inputSchema
    schema_text = json.dumps(schema)
    for status in ("applied", "interviewing", "offer", "rejected", "withdrawn"):
        assert status in schema_text


def test_get_current_date_uses_pinned_clock():
    assert call("get_current_date") == {"ok": True, "today": TODAY}


def test_followups_through_mcp_match_seed():
    r = call("get_followups_due")
    assert r["ok"] and r["count"] == 9


def test_ambiguous_update_through_mcp():
    r = call("update_status", {"status": "interviewing", "company": "Google"})
    assert r["ok"] is False and r["code"] == "ambiguous"
    assert len(r["matches"]) == 2


def test_role_disambiguates_through_mcp():
    r = call("update_status", {"status": "offer", "company": "Google",
                               "role": "Backend"})
    assert r["ok"] and r["application"]["role"] == "Backend Engineer"


def test_add_then_duplicate_through_mcp():
    first = call("add_application", {"company": "Linear", "role": "Engineer"})
    assert first["ok"]
    again = call("add_application", {"company": "linear", "role": "engineer"})
    assert again["ok"] is False and again["code"] == "duplicate"


def test_invalid_status_is_rejected_before_reaching_db():
    with pytest.raises(Exception):
        call("update_status", {"status": "interview", "company": "Stripe"})


def test_list_is_read_only():
    before = call("list_applications", {"limit": 200})
    call("list_applications", {"status": "applied"})
    assert call("list_applications", {"limit": 200}) == before