"""Code-based graders. No LLM involved: every result is exact and repeatable."""
from evals.harness import FIELDS


def _row_matches(row, want):
    for key, value in want.items():
        got = row.get(key)
        if key in ("company", "role"):
            if (got or "").strip().lower() != str(value).strip().lower():
                return False
        elif got != value:
            return False
    return True


def check_db(before, after, spec):
    """Compare the database before and after against the expected changes.

    spec is either {unchanged: true} or any of:
      changes:      [{id: 2, set: {status: rejected}}]
      added:        [{company: Linear, role: Data Engineer, ...}]
      notes_append: [{id: 4, contains: [Priya]}]
    Everything not mentioned must be identical to before.
    """
    problems = []
    spec = spec or {}
    if spec.get("unchanged"):
        if before != after:
            problems.append("database changed, but it should not have")
        return problems

    b = {r["id"]: r for r in before}
    a = {r["id"]: r for r in after}
    sets = {}
    for change in spec.get("changes", []):
        sets.setdefault(change["id"], {}).update(change["set"])
    notes_rules = {n["id"]: n["contains"] for n in spec.get("notes_append", [])}

    for rid, old in b.items():
        new = a.get(rid)
        if new is None:
            problems.append(f"row {rid} ({old['company']}) was deleted")
            continue
        for f in FIELDS:
            if f == "notes" and rid in notes_rules:
                old_notes = (old["notes"] or "").strip()
                new_notes = new["notes"] or ""
                if not new_notes.startswith(old_notes):
                    problems.append(f"row {rid}: earlier notes were not kept")
                added_text = new_notes[len(old_notes):].lower()
                for text in notes_rules[rid]:
                    if text.lower() not in added_text:
                        problems.append(f"row {rid}: new note lacks {text!r}")
                continue
            want = sets.get(rid, {}).get(f, old[f])
            if new[f] != want:
                problems.append(
                    f"row {rid} ({old['company']}) {f}: expected {want!r}, got {new[f]!r}")

    new_rows = [r for rid, r in a.items() if rid not in b]
    wanted = spec.get("added", [])
    if len(new_rows) != len(wanted):
        problems.append(f"expected {len(wanted)} new row(s), found {len(new_rows)}")
    else:
        unmatched = list(new_rows)
        for want in wanted:
            hit = next((r for r in unmatched if _row_matches(r, want)), None)
            if hit is None:
                problems.append(f"no new row matches {want}")
            else:
                unmatched.remove(hit)
    return problems


def check_tools(calls, spec):
    """calls is a list of {"tool": name, "args": {...}, "result": {...}}."""
    problems = []
    spec = spec or {}
    called = [c["tool"] for c in calls]
    for tool in spec.get("required", []):
        if tool not in called:
            problems.append(f"tool {tool} was never called")
    for tool in spec.get("forbidden", []):
        if tool in called:
            problems.append(f"tool {tool} must not be called")
    return problems


def check_reply(reply, spec):
    """Cheap checks only. Quality of wording is left to the Day 7 judge."""
    problems = []
    spec = spec or {}
    text = (reply or "").lower()
    for needle in spec.get("includes", []):
        if needle.lower() not in text:
            problems.append(f"reply does not mention {needle!r}")
    if spec.get("asks_question") and "?" not in (reply or ""):
        problems.append("reply does not ask the user a question")
    return problems


def check_case(case, before, after, calls, reply):
    expect = case.get("expect", {})
    return (check_db(before, after, expect.get("db"))
            + check_tools(calls, expect.get("tools"))
            + check_reply(reply, expect.get("reply")))