"""
Duplicate elector matching logic.

Kept separate from the Streamlit screens so it can be tested on its own.
This is a prototype using simple, explainable rules. It is not a
production matching engine.

Steps:
1. read_file      reads the export as it comes (title line, comments, blanks)
2. normalise_name tidies names so small differences do not hide a match
3. compare        scores one pair of records and gives plain reasons
4. find_groups    links matching pairs into groups (A~B and B~C = one group)
"""

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from difflib import SequenceMatcher
from itertools import combinations

HIGH, MEDIUM, LOW = "High", "Medium", "Low"
RANK = {HIGH: 3, MEDIUM: 2, LOW: 1}

TITLES = {"mr", "mrs", "ms", "miss", "dr", "prof", "rev", "sir"}

# A small nickname list. A real system would use a much bigger one.
NICKNAMES = {
    "bob": "robert", "rob": "robert", "bobby": "robert",
    "bill": "william", "will": "william", "liz": "elizabeth",
    "beth": "elizabeth", "jim": "james", "jimmy": "james",
    "mike": "michael", "dave": "david", "tom": "thomas",
    "kate": "katherine", "katie": "katherine", "sam": "samuel",
}

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class Elector:
    eno: str
    name: str
    dob: date | None
    dob_text: str
    email: str
    line: int
    issues: list = field(default_factory=list)


# ---------------------------------------------------------------- reading

def read_file(text, today=None):
    """Read the export exactly as the customer gives it.

    Returns (electors, problems). Problems are rows we could not read, or
    values that look wrong. A bad value is reported, never guessed.
    """
    today = today or date.today()
    electors, problems = [], []
    seen_enos = {}
    lines = text.splitlines()

    header_found = False
    for number, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue  # blank lines and comments are skipped
        if not header_found:
            # Anything before the ENO,Name,DOB,Email header is a title line.
            if stripped.replace(" ", "").lower() == "eno,name,dob,email":
                header_found = True
            continue

        row = next(csv.reader([raw]))
        if len(row) != 4:
            problems.append((number, row[0] if row else "", f"Expected 4 columns, found {len(row)}"))
            continue

        eno, name, dob_text, email = (part.strip() for part in row)
        issues = []

        if not eno:
            issues.append("Elector number is blank")
        if not name:
            issues.append("Name is blank")
        if not dob_text:
            issues.append("Date of birth missing")
        dob = None
        if dob_text:
            try:
                dob = datetime.strptime(dob_text, "%d/%m/%Y").date()
                if dob > today:
                    issues.append("Date of birth is in the future")
                    dob = None
                elif (today - dob).days < 14 * 365:
                    issues.append("Younger than the minimum registration age")
            except ValueError:
                issues.append(f"Date '{dob_text}' is not a valid DD/MM/YYYY date")
        if not email:
            issues.append("Email missing")
        elif not EMAIL_PATTERN.match(email):
            issues.append(f"Email '{email}' is not valid")
        if eno and eno in seen_enos:
            issues.append(f"Elector number also used on line {seen_enos[eno]}")
        seen_enos.setdefault(eno, number)

        person = Elector(eno, name, dob, dob_text, email.lower(), number, issues)
        electors.append(person)
        for issue in issues:
            problems.append((number, eno, issue))

    # Problems with the whole file use line 0, so the screens can show them
    # as a clear message instead of a row (expected results F3, F4 and F5).
    if not header_found:
        problems.append((0, "", header_problem(lines)))
    elif not electors and not problems:
        problems.append((0, "", "No electors found: the file has a title and header but no rows"))
    return electors, problems


def header_problem(lines):
    """Explain why the ENO,Name,DOB,Email header was not found."""
    content = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
    if not content:
        return "The file is empty"
    if len(content) < 2:
        return "No header found: expected ENO,Name,DOB,Email on line 2"
    # Line 2 should be the header (assumption Q5)
    found = [c.strip().lower() for c in content[1].split(",")]
    missing = [c for c in ("ENO", "Name", "DOB", "Email") if c.lower() not in found]
    if missing:
        return f"Header is missing these columns: {', '.join(missing)}"
    return "Header columns are in a different order: expected ENO,Name,DOB,Email"


# ---------------------------------------------------------------- names

def normalise_name(name):
    """Lower case, remove accents, punctuation, titles and extra spaces.

    'Dr  Zoë O'Neill' becomes ['zoe', 'oneill'].
    """
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower().replace("-", " ")
    name = re.sub(r"[^a-z\s]", "", name)
    parts = [p for p in name.split() if p not in TITLES]
    return parts


def first_name(parts):
    if not parts:
        return ""
    return NICKNAMES.get(parts[0], parts[0])


def similar(a, b):
    """How alike two strings are, from 0 to 1. Catches one letter typos."""
    return SequenceMatcher(None, a, b).ratio()


def name_match(a, b):
    """Compare two names. Returns (strength, reason) or (None, None).

    strength is 'strong' (same person very likely) or 'weak'.
    """
    pa, pb = normalise_name(a), normalise_name(b)
    if not pa or not pb:
        return None, None

    if pa == pb:
        same_raw = " ".join(a.split()) == " ".join(b.split())
        return "strong", "Same name" if same_raw else "Same name apart from capitals, spacing or punctuation"

    fa, fb = first_name(pa), first_name(pb)
    la, lb = pa[-1], pb[-1]

    # Same first and last name, middle names differ or are initials.
    if fa == fb and la == lb:
        if pa[0] != pb[0]:
            return "weak", f"Nickname: {pa[0].title()} and {pb[0].title()}"
        return "strong", "Same first name and surname, middle name or initial differs"

    # One letter typo in a name.
    if len(pa) == len(pb) and all(similar(x, y) >= 0.85 for x, y in zip(pa, pb)):
        return "strong", "Name differs by a small spelling difference"

    # Surname extended, for example after marriage (Pittman to Pittman Smith).
    if fa == fb and (set(pa[1:]) < set(pb[1:]) or set(pb[1:]) < set(pa[1:])):
        return "weak", "Same first name, surname extended"

    # First name and surname swapped.
    if sorted(pa) == sorted(pb):
        return "weak", "First name and surname swapped"

    return None, None


# ---------------------------------------------------------------- dates

def dob_relation(a, b):
    """Return 'same', 'near', 'missing' or 'different'."""
    if a is None or b is None:
        return "missing"
    if a == b:
        return "same"
    if abs((a - b).days) == 1:
        return "near"
    if a.year == b.year and a.day == b.month and a.month == b.day:
        return "near"  # day and month swapped
    # Last two digits of the year swapped (1969 typed as 1996). The century
    # must match, otherwise 1960 and 2006 would count as a typing error.
    if (a.day == b.day and a.month == b.month and a.year // 100 == b.year // 100
            and str(a.year)[2:] == str(b.year)[2:][::-1]):
        return "near"
    return "different"


# ---------------------------------------------------------------- pairs

def compare(a, b):
    """Score one pair. Returns (confidence, reasons) or (None, reasons).

    The rules lean towards caution: sharing only an email or only a
    birthday is never enough, because families share emails and many
    people share birthdays.
    """
    strength, name_reason = name_match(a.name, b.name)
    dob = dob_relation(a.dob, b.dob)
    same_email = bool(a.email) and a.email == b.email
    reasons = []

    if strength is None:
        # Names do not match. One special case: same first name, DOB and
        # email but different surname could be a surname change. Flag it
        # for checking but never as High.
        pa, pb = normalise_name(a.name), normalise_name(b.name)
        if pa and pb and first_name(pa) == first_name(pb) and dob == "same" and same_email:
            return MEDIUM, ["Same first name, DOB and email", "Surname differs: check for a name change"]
        return None, []

    reasons.append(name_reason)
    if dob == "same":
        reasons.append("Same date of birth")
    elif dob == "near":
        reasons.append("Date of birth very close (possible typing error)")
    elif dob == "missing":
        reasons.append("Date of birth missing on at least one record")
    else:
        reasons.append("Dates of birth differ")
    if same_email:
        reasons.append("Same email")
    elif a.email and b.email:
        reasons.append("Emails differ")

    # Different dates of birth: likely different people (father and son).
    if dob == "different":
        return None, []

    if strength == "strong":
        if dob == "same":
            return HIGH, reasons
        if dob == "near":
            return MEDIUM, reasons  # a near DOB always needs a human check
        # DOB missing: the email is the only other evidence
        if same_email:
            return HIGH, reasons
        return LOW, reasons  # only the name agrees

    # weak name match
    if dob in ("same", "near") or same_email:
        return MEDIUM, reasons
    return LOW, reasons


# ---------------------------------------------------------------- groups

def find_groups(electors):
    """Compare every pair and link matches into groups.

    Comparing every pair is fine for the sample. A full register of
    500,000 rows would need blocking (only comparing records that share a
    surname, DOB or email) to finish in reasonable time.
    """
    links = []
    for a, b in combinations(electors, 2):
        if a.eno == b.eno:
            continue  # a repeated ENO is a data problem, not a duplicate
        confidence, reasons = compare(a, b)
        if confidence:
            links.append((a, b, confidence, reasons))

    # Union find: records linked by any chain end up in one group.
    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, _, _ in links:
        parent[root(id(a))] = root(id(b))

    groups = {}
    for a, b, confidence, reasons in links:
        g = groups.setdefault(root(id(a)), {"members": {}, "links": []})
        g["members"][id(a)] = a
        g["members"][id(b)] = b
        g["links"].append((a, b, confidence, reasons))

    result = []
    for g in groups.values():
        members = sorted(g["members"].values(), key=lambda e: e.line)
        best = max(g["links"], key=lambda link: RANK[link[2]])
        result.append({
            "members": members,
            "links": g["links"],
            "confidence": best[2],
            "summary": "; ".join(best[3]),
        })
    result.sort(key=lambda g: (-RANK[g["confidence"]], normalise_name(g["members"][0].name)[-1:]))
    for number, g in enumerate(result, start=1):
        g["id"] = number
    return result


def load(text):
    electors, problems = read_file(text)
    return electors, problems, find_groups(electors)


if __name__ == "__main__":
    import sys
    data = open(sys.argv[1], encoding="utf-8-sig").read()
    electors, problems, groups = load(data)
    print(f"{len(electors)} electors, {len(problems)} problems, {len(groups)} groups")
    for g in groups:
        print(g["confidence"].ljust(7), ", ".join(f"{m.eno} {m.name}" for m in g["members"]), "|", g["summary"])
