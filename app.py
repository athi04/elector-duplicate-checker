"""
Elector Duplicate Checker: a working prototype of the review screens.

Run with:  streamlit run app.py

It loads the sample file from the Idox brief (or a file you upload),
finds possible duplicates with the rules in matching.py, and lets you
review each group. Nothing is ever deleted: decisions are logged and
can be exported.
"""

import re
from datetime import datetime
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from matching import load, normalise_name, HIGH, MEDIUM, LOW, RANK

st.set_page_config(page_title="Elector Duplicate Checker", layout="wide")

COLOURS = {HIGH: ("#FDE2E1", "#A4161A"), MEDIUM: ("#FFF1CC", "#8A5A00"), LOW: ("#E3E8EF", "#3D4A5C")}
PAGES = ["Summary", "Review duplicates", "Compare group", "Data problems", "Decision log"]


def pill(level, text=None):
    bg, fg = COLOURS[level]
    return (f"<span style='background:{bg};color:{fg};padding:2px 10px;border-radius:12px;"
            f"font-size:13px;font-weight:600'>{escape(text or level)}</span>")


# ---------------------------------------------------------------- data

@st.cache_data
def run_matching(text):
    return load(text)


st.sidebar.title("Elector Duplicate Checker")
upload = st.sidebar.file_uploader("Elector export (CSV)", type=["csv", "txt"])
if upload:
    raw = upload.getvalue()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Files saved from Excel on Windows are often not UTF 8. Read them
        # anyway instead of crashing, and say so.
        text = raw.decode("cp1252", errors="replace")
        st.sidebar.warning("This file is not UTF 8. It was read as a Windows file, so check accented names.")
    file_name = upload.name
else:
    # Look next to app.py, so it works whichever folder it is started from
    text = (Path(__file__).parent / "sample_electors.csv").read_text(encoding="utf-8-sig")
    file_name = "sample from the Idox brief"

electors, problems, groups = run_matching(text)
by_id = {g["id"]: g for g in groups}

ss = st.session_state
# A different file means different groups, so start a fresh decision log.
# Otherwise decisions for group 1 of the old file would show on group 1 of the new one.
if ss.get("file_text") != text:
    ss.file_text = text
    ss.decisions = {}
    ss.not_this = {}
    ss.current = groups[0]["id"] if groups else None
ss.setdefault("decisions", {})   # group id -> decision record
ss.setdefault("not_this", {})    # group id -> ENOs staff took out with "Not this person"
ss.setdefault("current", groups[0]["id"] if groups else None)
ss.setdefault("page", "Summary")


def go(page, group_id=None):
    if group_id is not None:
        ss.current = group_id
    ss.page = page


# Page tabs along the top, as in the Figma mockup
st.radio("Go to", PAGES, key="page", horizontal=True, label_visibility="collapsed")
st.sidebar.caption(f"File: {file_name}")
st.sidebar.caption("Prototype for the Idox QA test. Nothing is changed or deleted.")

status_of = lambda g: ss.decisions.get(g["id"], {}).get("decision", "To review")
reviewed = sum(1 for g in groups if status_of(g) != "To review")


# ---------------------------------------------------------------- summary

def page_summary():
    # Problems with the whole file (line 0), such as an empty file or a bad header
    for p in problems:
        if p[0] == 0:
            st.error(p[2])
    lines = len(text.splitlines())
    st.title(f"File checked: {file_name}")
    st.caption(f"{len(electors)} electors read from {lines} lines. "
               "Title line, comments and blank lines skipped. Nothing has been changed or deleted.")

    counts = {lvl: sum(1 for g in groups if g["confidence"] == lvl) for lvl in (HIGH, MEDIUM, LOW)}
    c = st.columns(4)
    c[0].metric("Possible duplicate groups", len(groups))
    c[1].metric("High: very likely the same person", counts[HIGH])
    c[2].metric("Medium: check carefully", counts[MEDIUM])
    c[3].metric("Low: weak match", counts[LOW])

    left, right = st.columns([2, 1])
    with left:
        st.subheader("Your progress")
        st.progress(reviewed / len(groups) if groups else 0.0)
        st.write(f"{reviewed} of {len(groups)} groups reviewed. Start with High: "
                 "these are the most likely duplicates and the quickest to confirm.")
        st.button("Start reviewing", type="primary", on_click=go, args=("Review duplicates",))
    with right:
        # Count by line number, not ENO, so two rows sharing an ENO count as two
        st.subheader(f"{len({p[0] for p in problems if p[0]})} rows have data problems")
        # Drop the quoted value and line number so problems of the same kind are counted together
        kinds = pd.Series([re.sub(r" '.*?'| on line \d+", "", p[2]) for p in problems]).value_counts()
        st.dataframe(kinds.rename("Rows").rename_axis("Problem"), width='stretch')
        st.caption("These rows were still checked for duplicates where possible.")


# ---------------------------------------------------------------- review list

def page_review():
    st.title("Review duplicates")
    st.progress(reviewed / len(groups) if groups else 0.0, text=f"{reviewed} of {len(groups)} groups reviewed")

    f1, f2, f3 = st.columns([2, 2, 2])
    status = f1.selectbox("Status", ["To review", "Same person", "Different people", "Investigate later", "All"])
    levels = f2.multiselect("Confidence", [HIGH, MEDIUM, LOW], default=[HIGH, MEDIUM, LOW])
    search = f3.text_input("Search name or elector number").strip().lower()

    shown = [g for g in groups
             if g["confidence"] in levels
             and (status == "All" or status_of(g) == status)
             and (not search or any(search in m.eno.lower() or search in m.name.lower() for m in g["members"]))]

    if not shown:
        st.info("No groups match these filters.")
        return

    head = st.columns([1.3, 3, 5, 1.4, 1])
    for col, label in zip(head, ["Confidence", "Records in group", "Why they were matched", "Status", "Action"]):
        col.markdown(f"**{label}**")
    for g in shown:
        row = st.columns([1.3, 3, 5, 1.4, 1])
        row[0].markdown(pill(g["confidence"]), unsafe_allow_html=True)
        row[1].markdown("<br>".join(f"<b>{escape(m.name)}</b> {escape(m.eno)}" for m in g["members"]), unsafe_allow_html=True)
        row[2].write(g["summary"])
        row[3].write(status_of(g))
        row[4].button("Open", key=f"open{g['id']}", on_click=go, args=("Compare group", g["id"]))
    st.caption("Sorted by confidence, then surname.")


# ---------------------------------------------------------------- compare

def cell(value, others, label):
    """Show a value, yellow and bold if it differs from the other records, red if missing."""
    if not value:
        return "<i style='color:#A4161A'>missing</i>"
    norm = lambda v: " ".join(normalise_name(v)) if label == "Name" else v.lower()
    differs = any(o and norm(o) != norm(value) for o in others)
    shown = escape(value)
    # Dark text set on purpose: in dark mode the default white text is unreadable on yellow
    return f"<span style='background:#FFE8A3;color:#1F2328;padding:0 4px;border-radius:3px'><b>{shown}</b></span>" if differs else shown


def page_compare():
    g = by_id.get(ss.current)
    if not g:
        st.info("Open a group from the review list.")
        return
    # Records taken out with "Not this person" are not shown or compared
    taken_out = ss.not_this.get(g["id"], [])
    members = [m for m in g["members"] if m.eno not in taken_out]
    links = [link for link in g["links"] if link[0].eno not in taken_out and link[1].eno not in taken_out]
    # Confidence comes from the links that are left, so taking out the
    # strongest record can lower it (High to Low for the Paul Kennedy group)
    confidence = max((link[2] for link in links), key=RANK.get, default=g["confidence"])
    position = [x["id"] for x in groups].index(g["id"]) + 1

    top = st.columns([4, 1])
    top[0].caption(f"Group {position} of {len(groups)}")
    top[1].markdown(pill(confidence, f"{confidence} confidence"), unsafe_allow_html=True)
    st.title("Is this the same person?")
    st.caption('Differences are highlighted in yellow and shown in bold. Missing values say "missing" in red.')

    fields = [("Elector number", lambda m: m.eno), ("Name", lambda m: m.name),
              ("Date of birth", lambda m: m.dob_text), ("Email", lambda m: m.email)]
    html = "<table style='width:100%;border-collapse:collapse;font-size:15px'><tr><th style='text-align:left;padding:8px'>Field</th>"
    html += "".join(f"<th style='text-align:left;padding:8px'>Record {i}</th>" for i in range(1, len(members) + 1))
    html += "</tr>"
    for label, get in fields:
        values = [get(m) for m in members]
        html += f"<tr style='border-top:1px solid #ECEFF3'><td style='padding:8px;color:#5A6475'>{label}</td>"
        for i, v in enumerate(values):
            others = values[:i] + values[i + 1:]
            content = f"<b>{escape(v)}</b>" if label == "Elector number" else cell(v, others, label)
            html += f"<td style='padding:8px'>{content}</td>"
        html += "</tr>"
    st.markdown(html + "</table>", unsafe_allow_html=True)

    # One "Not this person" link under each record. It never deletes anything:
    # it takes the record out of this group and is saved to the decision log.
    def not_this_person(eno):
        ss.not_this.setdefault(g["id"], []).append(eno)

    if len(members) > 2:
        links_row = st.columns(len(members) + 1)
        for col, m in zip(links_row[1:], members):
            col.button("Not this person", key=f"split{g['id']}{m.eno}", type="tertiary",
                       on_click=not_this_person, args=(m.eno,))
    if taken_out:
        st.caption(f"Taken out of this group (Not this person): {', '.join(taken_out)}")
        st.button("Undo", key=f"undo{g['id']}", on_click=lambda: ss.not_this.pop(g["id"], None))

    st.subheader("Why they were matched")
    for a, b, level, reasons in links:
        st.markdown(f"{pill(level)} &nbsp; **{escape(a.eno)}** and **{escape(b.eno)}**: {escape('; '.join(reasons))}",
                    unsafe_allow_html=True)

    existing = ss.decisions.get(g["id"], {})
    options = [f"{m.eno} {m.name}" for m in members]
    most_complete = max(range(len(members)), key=lambda i: sum(bool(x) for x in (members[i].dob, members[i].email)))
    keep = st.radio("If they are the same person, which record should be kept?", options,
                    index=options.index(existing["keep"]) if existing.get("keep") in options else most_complete,
                    horizontal=True, key=f"keep{g['id']}")
    note = st.text_area("Notes (saved to decision log)", value=existing.get("note", ""),
                        placeholder="e.g. Checked council tax record, same address", key=f"note{g['id']}")

    def decide(decision):
        # Read the note and record from session state, not the variables above.
        # The variables hold the values from before the click, so a note typed
        # just before pressing a button would otherwise be lost.
        keep_now = ss.get(f"keep{g['id']}", keep)
        note_now = ss.get(f"note{g['id']}", note)
        ss.decisions[g["id"]] = {
            "decision": decision, "keep": keep_now if decision == "Same person" else "",
            "note": note_now, "time": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "records": ", ".join(m.eno for m in members), "confidence": confidence,
            "not_this": ", ".join(taken_out),
        }
        remaining = [x for x in groups if status_of(x) == "To review" and x["id"] != g["id"]]
        if remaining:
            ss.current = remaining[0]["id"]

    b = st.columns([2.8, 1.4, 1.9, 2.4])
    b[0].button("Same person", on_click=decide, args=("Same person",))
    b[1].button("Different people", on_click=decide, args=("Different people",))
    b[2].button("Not sure, investigate later", on_click=decide, args=("Investigate later",))
    b[3].caption("Nothing is removed here. Decisions are logged and exported for staff to action.")
    if existing:
        st.success(f"Current decision: {existing['decision']} ({existing['time']})")


# ---------------------------------------------------------------- problems and log

def page_problems():
    st.title("Data problems")
    st.caption("Rows that could not be read, or values that look wrong. Values are reported, never guessed.")
    df = pd.DataFrame(problems, columns=["Line", "ENO", "Problem"])
    st.dataframe(df, width='stretch', hide_index=True)


def page_log():
    st.title("Decision log")
    if not ss.decisions:
        st.info("No decisions yet.")
        return
    df = pd.DataFrame([{"Group": gid, **d} for gid, d in ss.decisions.items()])
    df = df[["Group", "records", "confidence", "decision", "keep", "not_this", "note", "time"]]
    df.columns = ["Group", "Records", "Confidence", "Decision", "Record kept", "Not this person", "Note", "Time"]
    st.dataframe(df, width='stretch', hide_index=True)
    st.download_button("Export decisions (CSV)", df.to_csv(index=False), "decisions.csv", "text/csv")


{"Summary": page_summary, "Review duplicates": page_review, "Compare group": page_compare,
 "Data problems": page_problems, "Decision log": page_log}[ss.page]()
