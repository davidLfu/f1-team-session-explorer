"""Private local explorer for F1 and NFL. Run with streamlit run projects/app.py."""

import json
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "f1"))
from analysis import current_run, connect, report

st.set_page_config(page_title="David Fu | F1 Team & Session Explorer", layout="wide")
st.title("F1 Team & Session Explorer")
st.caption("David Fu · Python + SQL · historical, reproducible analysis")


def table(rows, filename):
    if not rows:
        st.info("No records match these filters. Try a different selection.")
        return
    frame = pd.DataFrame(rows)
    st.dataframe(frame, hide_index=True)
    st.download_button(
        "Download this result as CSV",
        frame.to_csv(index=False),
        filename,
        "text/csv",
        key=filename,
    )


output = HERE / "f1/output/explorer"
if not (output / "current.json").exists():
    st.info("Build the F1 dataset first: python projects/f1/tool.py build")
    st.stop()
run = current_run(output)
database = run / "warehouse.sqlite"
quality = json.loads((run / "quality_report.json").read_text())
with closing(connect(database)) as conn:
    sessions = [
        dict(r) for r in conn.execute("SELECT * FROM sessions ORDER BY date_start")
    ]
labels = {
    r[
        "session_key"
    ]: f"{r['circuit_short_name']} · {r['session_name']} · {r['date_start'][:10]}"
    for r in sessions
}
session = st.sidebar.selectbox("Session", list(labels), format_func=labels.get)
with closing(connect(database)) as conn:
    teams = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT team_name FROM session_drivers WHERE session_key=? ORDER BY team_name",
            (session,),
        )
    ]
choice = st.sidebar.selectbox("Team", ["All teams"] + teams)
team = None if choice == "All teams" else choice
view = st.sidebar.selectbox(
    "Breakdown", ["Team pace", "Drivers", "Teammates", "Stints", "Individual laps"]
)
st.subheader(labels[session])
st.warning(
    "Descriptive comparisons only: compound matching does not control for fuel, traffic, tyre age, weather, or run plan."
)
st.caption(
    f"Pace reports use laps within {quality['pace_ratio']} × each driver's session/compound best. Stint and individual-lap reports retain all accepted laps. This is a heuristic, not official classification."
)
name = {
    "Team pace": "teams",
    "Drivers": "drivers",
    "Teammates": "teammates",
    "Stints": "stints",
    "Individual laps": "laps",
}[view]
rows = report(database, name, session, team)
if name == "laps" and rows:
    names = sorted({r["full_name"] for r in rows})
    driver = st.selectbox("Driver", names)
    rows = [r for r in rows if r["full_name"] == driver]
    chart = pd.DataFrame(rows).sort_values("lap_number")
    st.line_chart(chart, x="lap_number", y="lap_duration")
elif name == "teams" and rows:
    compound = st.selectbox("Compound", sorted({r["compound"] for r in rows}))
    rows = [r for r in rows if r["compound"] == compound]
    st.bar_chart(pd.DataFrame(rows), x="team_name", y="mean_seconds")
    st.caption(
        "Lap-weighted mean seconds; unequal run plans and samples remain visible in the table."
    )
table(rows, f"f1_{session}_{name}.csv")
with st.expander("Quality and provenance"):
    st.json(quality)
    st.caption(
        "Raw snapshot hashes are checked before building. Unknown/ambiguous stint joins are retained and counted; compound reports exclude them. Source: OpenF1 (unofficial)."
    )
