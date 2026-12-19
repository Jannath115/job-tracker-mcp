import pytest
from src import db

TODAY = "2026-12-18"


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setenv("JOB_TRACKER_TODAY", TODAY)
    c = db.connect(str(tmp_path / "test.db"))
    yield c
    c.close()


def add(conn, company="Google", role="Backend Engineer", **kw):
    result = db.add_application(conn, company, role, **kw)
    assert result["ok"], result
    return result["application"]


# ------------------------------------------------------- add_application
def test_add_defaults(conn):
    app = add(conn)
    assert app["status"] == "applied"
    assert app["applied_date"] == TODAY
    assert app["notes"] == ""
    assert app["last_contact_date"] is None


def test_add_duplicate_rejected_case_insensitive(conn):
    add(conn, "Google", "Backend Engineer")
    r = db.add_application(conn, " google ", "BACKEND engineer")
    assert r["ok"] is False and r["code"] == "duplicate"
    assert len(db.list_applications(conn)["applications"]) == 1


def test_add_same_company_other_role_allowed(conn):
    add(conn, "Google", "Backend Engineer")
    add(conn, "Google", "Data Scientist")
    assert db.list_applications(conn)["count"] == 2


@pytest.mark.parametrize("kwargs", [
    {"company": "", "role": "x"},
    {"company": "x", "role": "   "},
    {"company": "x", "role": "y", "applied_date": "2026-02-30"},
    {"company": "x", "role": "y", "applied_date": "12/11/2026"},
])
def test_add_invalid_input(conn, kwargs):
    r = db.add_application(conn, **kwargs)
    assert r["ok"] is False and r["code"] == "invalid_input"


# ---------------------------------------------------------- update_status
def test_update_status_and_changed_flag(conn):
    add(conn, "Stripe", "Backend Engineer")
    r = db.update_status(conn, "interviewing", company="stripe")
    assert r["ok"] and r["changed"] is True
    assert r["previous_status"] == "applied"
    assert r["application"]["status"] == "interviewing"
    again = db.update_status(conn, "interviewing", company="Stripe")
    assert again["ok"] and again["changed"] is False


def test_update_status_invalid_status(conn):
    add(conn, "Stripe", "Backend Engineer")
    r = db.update_status(conn, "interview", company="Stripe")
    assert r["ok"] is False and r["code"] == "invalid_input"
    assert "interviewing" in r["message"]


def test_update_status_not_found(conn):
    r = db.update_status(conn, "rejected", company="Foo Corp")
    assert r["ok"] is False and r["code"] == "not_found"
    assert "Foo Corp" in r["message"]


def test_update_status_ambiguous_changes_nothing(conn):
    add(conn, "Google", "Backend Engineer")
    add(conn, "Google", "Data Scientist")
    r = db.update_status(conn, "interviewing", company="google")
    assert r["ok"] is False and r["code"] == "ambiguous"
    assert len(r["matches"]) == 2
    statuses = [a["status"] for a in db.list_applications(conn)["applications"]]
    assert statuses == ["applied", "applied"]


def test_update_status_role_disambiguates(conn):
    add(conn, "Google", "Backend Engineer")
    add(conn, "Google", "Data Scientist")
    r = db.update_status(conn, "interviewing", company="Google", role="data")
    assert r["ok"] and r["application"]["role"] == "Data Scientist"


def test_update_status_by_id(conn):
    a = add(conn, "Google", "Backend Engineer")
    add(conn, "Google", "Data Scientist")
    r = db.update_status(conn, "offer", application_id=a["id"])
    assert r["ok"] and r["application"]["id"] == a["id"]


def test_update_requires_an_identifier(conn):
    r = db.update_status(conn, "offer")
    assert r["ok"] is False and r["code"] == "invalid_input"


# ------------------------------------------------------------ log_contact
def test_log_contact_sets_dates(conn):
    add(conn, "Notion", "Software Engineer")
    r = db.log_contact(conn, company="Notion", next_followup_date="2026-12-25")
    app = r["application"]
    assert app["last_contact_date"] == TODAY
    assert app["next_followup_date"] == "2026-12-25"
    assert app["status"] == "applied"          # status untouched


def test_log_contact_followup_before_contact_invalid(conn):
    add(conn, "Notion", "Software Engineer")
    r = db.log_contact(conn, company="Notion", contact_date="2026-12-10",
                       next_followup_date="2026-12-09")
    assert r["ok"] is False and r["code"] == "invalid_input"


def test_log_contact_clears_stale_followup(conn):
    add(conn, "X", "Dev", applied_date="2026-12-01")
    db.log_contact(conn, company="X", contact_date="2026-12-05",
                   next_followup_date="2026-12-10")
    r = db.log_contact(conn, company="X", contact_date="2026-12-12")
    assert r["application"]["next_followup_date"] is None


def test_log_contact_keeps_future_followup(conn):
    add(conn, "X", "Dev", applied_date="2026-12-01")
    db.log_contact(conn, company="X", contact_date="2026-12-05",
                   next_followup_date="2026-12-30")
    r = db.log_contact(conn, company="X", contact_date="2026-12-12")
    assert r["application"]["next_followup_date"] == "2026-12-30"


# ------------------------------------------------------ list_applications
def test_list_sorted_newest_first_and_filtered(conn):
    add(conn, "A", "Dev", applied_date="2026-12-01")
    add(conn, "B", "Dev", applied_date="2026-12-10")
    add(conn, "C", "Dev", applied_date="2026-12-15")
    order = [a["company"] for a in db.list_applications(conn)["applications"]]
    assert order == ["C", "B", "A"]
    db.update_status(conn, "interviewing", company="B")
    only = db.list_applications(conn, status="interviewing")
    assert [a["company"] for a in only["applications"]] == ["B"]


def test_list_limit_and_truncated(conn):
    for name in "ABC":
        add(conn, name, "Dev")
    r = db.list_applications(conn, limit=2)
    assert r["count"] == 2 and r["truncated"] is True
    assert "truncated" not in db.list_applications(conn, limit=3)


def test_list_is_read_only(conn):
    add(conn, "A", "Dev")
    before = db.list_applications(conn)
    db.list_applications(conn, status="applied")
    assert db.list_applications(conn) == before


def test_list_invalid_args(conn):
    assert db.list_applications(conn, status="nope")["code"] == "invalid_input"
    assert db.list_applications(conn, limit=0)["code"] == "invalid_input"


# ------------------------------------------------------ get_followups_due
def test_followup_rules(conn):
    add(conn, "A", "Dev", applied_date="2026-12-08")      # 10 days, due
    add(conn, "B", "Dev", applied_date="2026-11-01")
    db.log_contact(conn, company="B", contact_date="2026-11-10",
                   next_followup_date="2026-12-25")       # scheduled future
    add(conn, "C", "Dev", applied_date="2026-12-15")      # 3 days, not due
    add(conn, "D", "Dev", applied_date="2026-12-10")
    db.log_contact(conn, company="D", contact_date="2026-12-10",
                   next_followup_date="2026-12-17")       # passed, due
    r = db.get_followups_due(conn)
    assert r["today"] == TODAY
    names = [f["application"]["company"] for f in r["followups"]]
    assert names == ["A", "D"]                            # most overdue first
    assert r["followups"][0]["reason"] == "No contact for 10 days"
    assert "has passed" in r["followups"][1]["reason"]


def test_followups_exclude_inactive(conn):
    for name, status in [("A", "rejected"), ("B", "offer"), ("C", "withdrawn")]:
        add(conn, name, "Dev", applied_date="2026-10-01")
        db.update_status(conn, status, company=name)
    assert db.get_followups_due(conn)["count"] == 0


def test_followups_custom_threshold(conn):
    add(conn, "A", "Dev", applied_date="2026-12-12")      # 6 days
    assert db.get_followups_due(conn)["count"] == 0       # default 7
    assert db.get_followups_due(conn, days_since_contact=5)["count"] == 1


def test_followups_invalid_days(conn):
    assert db.get_followups_due(conn, days_since_contact=0)["code"] == "invalid_input"


# --------------------------------------------------------------- add_note
def test_add_note_appends_never_overwrites(conn):
    add(conn, "Datadog", "SRE")
    db.add_note(conn, "Phone screen Friday", company="Datadog")
    r = db.add_note(conn, "Ask about on-call", company="Datadog")
    assert r["application"]["notes"] == (
        f"[{TODAY}] Phone screen Friday\n[{TODAY}] Ask about on-call")


def test_add_note_empty_invalid(conn):
    add(conn, "Datadog", "SRE")
    r = db.add_note(conn, "   ", company="Datadog")
    assert r["ok"] is False and r["code"] == "invalid_input"

    
def test_seed_produces_expected_followups(conn):
    from src import seed
    assert seed.seed(conn) == 20
    r = db.get_followups_due(conn)
    names = {f["application"]["company"] for f in r["followups"]}
    assert names == {"Google", "Stripe", "Airbnb", "Acme", "Uber",
                     "Databricks", "Atlassian", "Snowflake", "Microsoft"}