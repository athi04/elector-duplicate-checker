# Elector Duplicate Checker (prototype)

A working prototype of the review screens from my Idox QA Engineer pre interview test. It reads an electoral register export, finds possible duplicate electors with simple rules, and lets staff review each group. Nothing is ever deleted: decisions are logged and can be exported.

**Try it online:** https://elector-duplicate-checker.streamlit.app

(If it has been asleep, click the wake up button and give it about 30 seconds.)

## Run it locally

```
git clone https://github.com/athi04/elector-duplicate-checker.git
cd elector-duplicate-checker
python -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

It opens in your browser and loads `sample_electors.csv`, the sample file from the brief, by default. You can upload another export from the sidebar. The file is read exactly as exported (title line, # comments and blank lines are skipped). An empty file, a file with no rows, or a missing or reordered header gives a clear message instead of an error.

## Screens

- **Summary**: electors read, groups at each confidence level, rows with data problems
- **Review duplicates**: groups sorted by confidence, with filters, search and progress
- **Compare group**: records side by side, differences in bold and yellow, missing values in red, "Not this person" to take one record out, and a decision (same person, different people, investigate later)
- **Data problems**: rows with values that look wrong, reported and never guessed
- **Decision log**: every decision with its time and note, exportable as CSV

## Check it against my test data

```
python build_test_data.py
python check_test_data.py
```

`build_test_data.py` writes `idox_test_data.csv` (the 100 sample rows, unchanged, with a comment on each case, plus 31 added X rows) and `idox_expected_results.csv`. The expected results were written with Claude from the rules in my write up and checked by me case by case. They are not taken from the program. `check_test_data.py` runs the prototype on the test file and marks each of the 38 expected results PASS or FAIL.

## Files

- `matching.py` reads the file and finds possible duplicates using simple rules
- `app.py` the Streamlit screens
- `build_test_data.py` writes the test data file and expected results
- `check_test_data.py` runs the prototype against them
- `idox_test_data.csv`, `idox_expected_results.csv` the files it writes
- `sample_electors.csv` the sample file from the brief
- `.streamlit/config.toml` uses the light theme, to match the mockups

## Limits

This is a prototype of the interface, not a production matcher. It compares every pair of records, which is fine for 100 rows but would need blocking (only comparing records that share a surname, date of birth or email) to handle a full register.
