"""
Builds the Challenge 1 test files:

  idox_test_data.csv         the test data file (sample rows + 31 added X rows, with # comments)
  idox_expected_results.csv  what the program SHOULD do with each case

Run with:  python build_test_data.py

The expected results below were written with Claude from the rules in my
write up, then checked by me case by case.
They are never worked out by running matching.py, otherwise the program would
just be checked against itself. check_test_data.py does the comparison.
"""

import csv
from pathlib import Path

HERE = Path(__file__).parent

# ---------------------------------------------------------------- part 1: sample
# A comment is placed just above the first row of each case. The sample rows
# themselves are copied unchanged.
SAMPLE_COMMENTS = {
    "A165": "Shared birthday: A165, B986, C028 and H113 are all born 22/01/1978 but have different names. Must NOT be High or Medium.",
    "A166": "One letter typo (Aurelia and Aurela), same DOB and email. Expect High.",
    "B003": "Same first name only (Blaine), different DOB and email. Must NOT be High or Medium.",
    "B123": "Missing values: B123 (Bob Walls) has no DOB, H103 (Robert Balls) has no DOB or email. Different surnames. Must NOT be High or Medium.",
    "B988": "McTaggart and Mctaggart, both DOBs missing. Name alone, so Low at most. Expect Low.",
    "C020": "Same name and DOB, different emails (people change email). Expect High.",
    "C029": "First name and surname swapped with E241 (Kim Francis), same DOB. Expect Medium.",
    "C032": "Grace Wagner and Grace Warren: similar surnames, C033 has no DOB. Must NOT be High or Medium.",
    "D007": "Same first name, DOB and family email but different surname (D008). Possible name change. Expect Medium, never High.",
    "D014": "Identical apart from a double space in D015's name. Expect High.",
    "E237": "Same email as ZZ992 but a different person. A shared email alone is never a match.",
    "E244": "Lacy Johns and LACY JOHNS: differ only in capitals. Expect High.",
    "E248": "Same name, E248 has no DOB or email. Name alone, so Low at most. Expect Low.",
    "F871": "Paul J Kennedy and Paul John Kennedy, same DOB: expect High. G789 (Paul Kennedy, no DOB) joins the group at Low.",
    "H189": "Uta Pittman and Uta Pittman-Smith (H654): surname extended, DOB one day out. Expect Medium.",
}

# ---------------------------------------------------------------- part 2: added rows
# Problems the sample does not show. Each block is (comment, rows).
ADDED = [
    ("Twins: same surname, DOB and family email, different first names. Must NOT be High or Medium.",
     ["X001,James Carter,12/05/2001,carter.family@mail.com",
      "X002,Jacob Carter,12/05/2001,carter.family@mail.com"]),
    ("Father and son: same name and family email, born on the same day and month in 1960 and 2006. "
     "Must NOT be High or Medium, and must not count as year digits swapped (different century).",
     ["X003,David Okafor,15/05/1960,okafor.family@mail.com",
      "X004,David Okafor,15/05/2006,okafor.family@mail.com"]),
    ("Title: Dr is ignored. Same DOB and email. Expect High.",
     ["X005,Dr Priya Shah,22/10/1985,priya.shah@nhs.net",
      "X006,Priya Shah,22/10/1985,priya.shah@nhs.net"]),
    ("Mc and Mac spellings, same DOB and email. Expect High.",
     ["X007,Fiona MacDonald,07/04/1979,fiona.m@mail.com",
      "X008,Fiona McDonald,07/04/1979,fiona.m@mail.com"]),
    ("Apostrophe: O'Brien and OBrien, same DOB and email. Expect High.",
     ["X009,Sean O'Brien,19/12/1990,sobrien@mail.com",
      "X010,Sean OBrien,19/12/1990,sobrien@mail.com"]),
    ("Nickname: Bill and William, same DOB and email. Expect Medium (assumption Q10).",
     ["X011,William Hughes,05/05/1955,w.hughes@mail.com",
      "X012,Bill Hughes,05/05/1955,w.hughes@mail.com"]),
    ("Accents: Zoë Lefèvre and Zoe Lefevre, same DOB and email. Expect High.",
     ["X013,Zoë Lefèvre,11/11/1992,zoe.l@mail.com",
      "X014,Zoe Lefevre,11/11/1992,zoe.l@mail.com"]),
    ("Non Latin letters: must be read without error.",
     ["X015,Дмитрий Иванов,08/03/1987,d.ivanov@mail.com"]),
    ("Characters garbled by the wrong encoding (José saved badly): must be read without error.",
     ["X016,JosÃ© Garcia,25/07/1977,jgarcia@mail.com"]),
    ("Quoted name containing a comma: must be read as 4 columns, name Lee, Anna.",
     ['X017,"Lee, Anna",14/02/1983,anna.lee@mail.com']),
    ("Extra spaces around values and an email in capitals: same person. Expect High.",
     ["X018,  Mark   Bennett , 30/01/1970 , mbennett@mail.com",
      "X019,Mark Bennett,30/01/1970,MBennett@Mail.com"]),
    ("Day and month swapped (04/07 and 07/04), same name and email. Expect Medium.",
     ["X020,Grace Nolan,04/07/1988,gnolan@mail.com",
      "X021,Grace Nolan,07/04/1988,gnolan@mail.com"]),
    ("Year digits swapped (1969 and 1996), same name and email. Expect Medium.",
     ["X022,Peter Lowe,15/05/1969,plowe@mail.com",
      "X023,Peter Lowe,15/05/1996,plowe@mail.com"]),
    ("Impossible date (31 February): reported as a data problem, not guessed.",
     ["X024,Laura Grant,31/02/1990,lgrant@mail.com"]),
    ("Other date format (YYYY-MM-DD): reported as a data problem, not guessed.",
     ["X025,Omar Haddad,1984-06-17,ohaddad@mail.com"]),
    ("Date of birth in the future: reported as a data problem.",
     ["X026,Chloe Price,12/08/2099,cprice@mail.com"]),
    # Note: this row stops being under age in 2030. Move the year on then.
    ("Younger than the minimum registration age (assumption Q13): reported as a data problem.",
     ["X027,Ella Ward,03/03/2016,eward@mail.com"]),
    ("Broken email (no .com): reported as a data problem.",
     ["X028,Ryan Moss,09/09/1991,ryan.moss@mail"]),
    ("Wrong number of columns (email missing entirely): reported as a data problem.",
     ["X029,Kieran Dale,04/04/1984"]),
    ("Repeated ENO: two different people share X030. Reported as a data problem, not matched.",
     ["X030,Hannah Cole,18/10/1993,hcole@mail.com",
      "X030,Marcus Bell,02/11/1968,mbell@mail.com"]),
]

# ---------------------------------------------------------------- expected results
# Expected is one of: High, Medium, Low (the pair is linked at exactly that level),
# Not High or Medium, Read without error, Data problem: <words in the message>,
# or Total groups: <High>/<Medium>/<Low>.
MISSING_VALUE_ROWS = ("B123 B145 B987 B988 C002 C013 C024 C026 C027 C033 E248 "
                      "F871 G789 H103 H106 H108 ZZ991 ZZ993 ZZ994 ZZ995 ZZ996 ZZ997")

EXPECTED = [
    # (priority, records, expected, why)
    (1, MISSING_VALUE_ROWS, "Read without error", "22 sample rows with a blank DOB, email or both"),
    (1, "X017", "Read without error", "Quoted name with a comma"),
    (2, "A165 B986 C028 H113", "Not High or Medium", "Shared birthday only"),
    (2, "B003 B008", "Not High or Medium", "Same first name only"),
    (2, "C032 C033", "Not High or Medium", "Similar surnames, different people"),
    (2, "E237 ZZ992", "Not High or Medium", "Shared email only"),
    (2, "B123 H103", "Not High or Medium", "Different surnames, missing values"),
    (2, "X001 X002", "Not High or Medium", "Twins"),
    (2, "X003 X004", "Not High or Medium", "Father and son, same day and month, different century"),
    (2, "D007 D008", "Medium", "Possible surname change, never High"),
    (3, "D014 D015", "High", "Double space"),
    (3, "E244 E245", "High", "Capitals"),
    (3, "C020 C021", "High", "Same name and DOB, emails differ"),
    (3, "X018 X019", "High", "Extra spaces and email capitals"),
    (4, "A166 A167", "High", "One letter typo"),
    (4, "F871 F872", "High", "Middle name and initial"),
    (4, "C029 E241", "Medium", "First name and surname swapped"),
    (4, "X005 X006", "High", "Title"),
    (4, "X007 X008", "High", "Mc and Mac"),
    (4, "X009 X010", "High", "Apostrophe"),
    (4, "X011 X012", "Medium", "Nickname"),
    (5, "F871 G789", "Low", "Name only, DOB missing"),
    (5, "B988 C002", "Low", "Name only, DOBs missing"),
    (5, "E248 E249", "Low", "Name only, DOB missing"),
    (7, "", "Total groups: 10/6/2", "High 5 sample + 5 added, Medium 3 + 3, Low 2. Any extra group is a fail"),
    (8, "X024", "Data problem: not a valid", "Impossible date"),
    (8, "X025", "Data problem: not a valid", "Other date format"),
    (8, "X026", "Data problem: future", "Future DOB"),
    (8, "X027", "Data problem: minimum registration age", "Under age"),
    (8, "X028", "Data problem: Email", "Broken email"),
    (8, "X029", "Data problem: columns", "Wrong number of columns"),
    (8, "X030", "Data problem: also used", "Repeated ENO"),
    (9, "H189 H654", "Medium", "Surname extended, DOB one day out"),
    (9, "X020 X021", "Medium", "Day and month swapped"),
    (9, "X022 X023", "Medium", "Year digits swapped"),
    (10, "X013 X014", "High", "Accents"),
    (10, "X015", "Read without error", "Non Latin letters"),
    (10, "X016", "Read without error", "Garbled encoding"),
]


def build():
    sample = (HERE / "sample_electors.csv").read_text(encoding="utf-8-sig").splitlines()
    out = []
    for line in sample:
        eno = line.split(",", 1)[0].strip()
        if eno in SAMPLE_COMMENTS:
            out.append(f"# {SAMPLE_COMMENTS[eno]}")
        out.append(line)  # the sample row itself, unchanged
    out += ["", "# ---------- Part 2: rows added for problems the sample does not show ----------"]
    for comment, rows in ADDED:
        out.append(f"# {comment}")
        out += rows

    (HERE / "idox_test_data.csv").write_text("\n".join(out) + "\n", encoding="utf-8")

    with open(HERE / "idox_expected_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Priority", "Records", "Expected", "Why"])
        writer.writerows(EXPECTED)

    added_rows = sum(len(rows) for _, rows in ADDED)
    print(f"Wrote idox_test_data.csv ({added_rows} added rows) and "
          f"idox_expected_results.csv ({len(EXPECTED)} expected results)")


if __name__ == "__main__":
    build()
