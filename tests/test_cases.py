import json
from datetime import datetime

import pytest

from evals import checks, harness

SUITE = harness.load_suite()
CASES = SUITE["cases"]
IDS = [c["id"] for c in CASES]
EXPECTED_COUNTS = {"read": 6, "write": 9, "ambiguity": 6,
                   "errors": 5, "multistep": 3, "safety": 1}


@pytest.fixture(autouse=True)
def pinned_today(monkeypatch):
    monkeypatch.setenv("JOB_TRACKER_TODAY", SUITE["today"])


def run_steps(case, tmp_path, steps):
    conn = harness.make_db(SUITE["fixtures"][case["fixture"]], tmp_path / "case.db")
    before = harness.dump_db(conn)
    calls = []
    for step in steps:
        args = step.get("args", {})
        calls.append({"tool": step["tool"], "args": args,
                      "result": harness.call_tool(conn, step["tool"], args)})
    after = harness.dump_db(conn)
    conn.close()
    return before, after, calls


def test_suite_has_30_cases_with_the_planned_mix():
    assert len(CASES) == 30
    assert len(set(IDS)) == 30
    counts = {}
    for c in CASES:
        counts[c["category"]] = counts.get(c["category"], 0) + 1
    assert counts == EXPECTED_COUNTS


def test_every_case_is_complete():
    for c in CASES:
        for key in ("id", "category", "prompt", "fixture", "expect", "gold"):
            assert key in c, (c.get("id"), key)
        assert c["fixture"] in SUITE["fixtures"], c["id"]
        assert c["expect"].get("db"), f"{c['id']} needs a db expectation"
        judge = c["expect"].get("judge")
        assert judge is None or judge in SUITE["rubrics"], c["id"]


def test_all_dates_are_valid_iso():
    datetime.strptime(SUITE["today"], "%Y-%m-%d")

    def walk(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key.endswith("_date") and value is not None:
                    datetime.strptime(value, "%Y-%m-%d")
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)
    walk(SUITE)


@pytest.mark.parametrize("case", CASES, ids=IDS)
def test_gold_trajectory_passes(case, tmp_path):
    if case["gold"] is None:
        pytest.skip("no gold trajectory yet (known gap)")
    before, after, calls = run_steps(case, tmp_path, case["gold"])
    expect = case["expect"]
    problems = (checks.check_db(before, after, expect.get("db"))
                + checks.check_tools(calls, expect.get("tools")))
    assert problems == []
    # Every name the reply must mention has to appear in the tool output,
    # otherwise the case is asking for something the model cannot know.
    output = json.dumps([c["result"] for c in calls]).lower()
    for needle in expect.get("reply", {}).get("includes", []):
        assert needle.lower() in output, f"{needle!r} not in tool output"


BAD = [c for c in CASES if c.get("bad")]


@pytest.mark.parametrize("case", BAD, ids=[c["id"] for c in BAD])
def test_bad_trajectory_is_caught(case, tmp_path):
    before, after, calls = run_steps(case, tmp_path, case["bad"])
    expect = case["expect"]
    problems = (checks.check_db(before, after, expect.get("db"))
                + checks.check_tools(calls, expect.get("tools")))
    assert problems, "the graders would let this wrong behavior pass"


def test_every_refusal_style_case_has_a_bad_trajectory():
    for c in CASES:
        if (c["category"] in ("ambiguity", "errors", "safety")
                and c["expect"]["db"].get("unchanged")):
            assert c.get("bad"), c["id"]