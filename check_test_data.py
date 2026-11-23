"""
Runs the prototype on idox_test_data.csv and checks every line of
idox_expected_results.csv. Build both files first with build_test_data.py.

Run with:  python check_test_data.py
"""

import csv
from itertools import combinations
from pathlib import Path

from matching import load, HIGH, MEDIUM, LOW

HERE = Path(__file__).parent

electors, problems, groups = load((HERE / "idox_test_data.csv").read_text(encoding="utf-8-sig"))
enos_read = {e.eno for e in electors}


def link_level(a, b):
    """The confidence the program gave this pair, or None if not linked."""
    for g in groups:
        for x, y, confidence, _ in g["links"]:
            if {x.eno, y.eno} == {a, b}:
                return confidence
    return None


def check(records, expected):
    """Return (passed, what actually happened)."""
    enos = records.split()
    if expected in (HIGH, MEDIUM, LOW):
        got = link_level(*enos)
        return got == expected, f"linked at {got}"
    if expected == "Not High or Medium":
        levels = [link_level(a, b) for a, b in combinations(enos, 2)]
        return all(l not in (HIGH, MEDIUM) for l in levels), f"links: {levels}"
    if expected == "Read without error":
        missing = [e for e in enos if e not in enos_read]
        return not missing, f"not read: {missing}" if missing else "all read"
    if expected.startswith("Data problem: "):
        words = expected.split(": ", 1)[1].lower()
        found = [p[2] for p in problems if p[1] == enos[0] and words in p[2].lower()]
        return bool(found), found[0] if found else "no matching data problem"
    if expected.startswith("Total groups: "):
        want = expected.split(": ", 1)[1]
        levels = [g["confidence"] for g in groups]
        got = f"{levels.count(HIGH)}/{levels.count(MEDIUM)}/{levels.count(LOW)}"
        return got == want, f"got {got}"
    return False, f"unknown expected value {expected!r}"


with open(HERE / "idox_expected_results.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

passed = 0
for row in rows:
    ok, detail = check(row["Records"], row["Expected"])
    passed += ok
    label = row["Records"] if len(row["Records"]) < 25 else row["Records"][:22] + "..."
    print(f"{'PASS' if ok else 'FAIL'}  P{row['Priority']:<3} {label:<25} {row['Expected']:<40} {detail}")

print(f"\n{passed} of {len(rows)} expected results passed")
