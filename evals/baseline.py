"""How many cases pass on code checks alone for two lazy 'models'?"""
import tempfile
from pathlib import Path

from evals import checks, harness

SUITE = harness.load_suite()


def passing(reply):
    passed = []
    with tempfile.TemporaryDirectory() as tmp:
        for case in SUITE["cases"]:
            conn = harness.make_db(SUITE["fixtures"][case["fixture"]],
                                   Path(tmp) / "b.db")
            rows = harness.dump_db(conn)
            conn.close()
            if not checks.check_case(case, rows, rows, [], reply):
                passed.append(case["id"])
    return passed


if __name__ == "__main__":
    silent = passing("")
    asker = passing("Which one do you mean?")
    print(f"Does nothing, says nothing: {len(silent)}/30 -> {silent}")
    print(f"Never acts, always asks:    {len(asker)}/30 -> {asker}")