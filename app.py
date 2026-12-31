import os
from datetime import datetime
from html import escape
import altair as alt
import pandas as pd
import streamlit as st
from droneguard.agent import answer, records, summary
from droneguard.rules import Config, get_alerts, run_alerts
from droneguard.store import add_frame, connect, load_file, search

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # environment variables still work without python-dotenv

CSS = """<style>
.block-container{max-width:1200px;padding-top:3.5rem}
h1,h2,h3{letter-spacing:-.01em;font-weight:600!important}
h2{font-size:1.25rem!important} h3{font-size:1rem!important}
section[data-testid="stSidebar"]{border-right:1px solid #2A303A}
@media(min-width:768px){section[data-testid="stSidebar"]{width:220px!important;min-width:220px!important}}
.head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;
  border-bottom:1px solid #2A303A;padding-bottom:12px}
.brand{font-weight:600;font-size:15px}.mode{font-size:12px;color:#9AA5B4;border:1px solid #3A4453;
  border-radius:4px;padding:3px 8px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));
  border:1px solid #2A303A;border-radius:6px}
.stats div{padding:12px 16px;font-size:12px;color:#9AA5B4}
.stats b{display:block;font-size:24px;font-weight:600;color:#D9DEE5;font-variant-numeric:tabular-nums}
.row{border-bottom:1px solid #2A303A;border-left:2px solid #3A4453;padding:10px 12px;font-size:14px;
  overflow-wrap:anywhere}
.row small{display:block;color:#8C97A6;font-size:12px}
.HIGH{border-left-color:#E5534B}.HIGH strong{color:#E5534B}
.MEDIUM{border-left-color:#D29922}.MEDIUM strong{color:#D29922}
</style>"""

st.set_page_config(page_title="DroneGuard AI", layout="wide")
db = connect(os.environ.get("DRONEGUARD_DB", "droneguard.db"))
if not search(db):
    load_file(db, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "frames.json"))
run_alerts(db)
frames, alerts = records(db), get_alerts(db)

PAGES = {"Overview": "Overview", "Observations": "Observations",
         "Add observation": "Add Observation", "Alerts": "Alerts",
         "Summary and questions": "Summary and Questions", "About": "About / Data Sources"}
st.sidebar.markdown("**DroneGuard AI**")
page = st.sidebar.radio("Navigation", list(PAGES), format_func=PAGES.get, label_visibility="collapsed")
with st.sidebar.expander("Data management"):
    st.caption("Reset permanently deletes added observations and restores the samples.")
    sure = st.checkbox("I understand")
    if st.button("Reset sample data", disabled=not sure):
        with db:
            for name in ("objects", "frames", "alerts"):
                db.execute(f"DELETE FROM {name}")
        st.session_state.clear()
        st.rerun()

st.html(CSS)
st.html('<div class="head"><span class="brand">DroneGuard Security Operations</span>'
        '<span class="mode">SIMULATION MODE · no live drone or camera</span></div>')
st.header(PAGES[page])

def clock(value):
    return value.replace("T", " ")[:16]

def evidence(rows):
    if not rows:
        st.caption("No matching observations.")
        return
    st.dataframe(pd.DataFrame([{
        "Frame": r["frame_id"], "Time": clock(r["timestamp"]), "Location": r["zone"],
        "Objects": ", ".join(r["objects"]) or "none recognised",
        "Simulated description": r["description"],
        "Battery %": r["battery_pct"], "Altitude m": r["altitude_m"]} for r in rows]),
        hide_index=True, width="stretch")

def show_alerts(items, detail=False):
    if not items:
        st.caption("No alerts recorded.")
    for a in reversed(items):
        ids = ", ".join(map(str, a["frame_ids"]))
        text = a["description"].replace("[SIMULATED DATA] ", "")
        st.html(f'<div class="row {escape(a["severity"])}"><strong>{escape(a["severity"])}</strong> · '
                f'{escape(a["type"].replace("_", " ").capitalize())}<br>{escape(text)}'
                f'<small>{clock(a["timestamp"])} · Frames {ids} · {escape(a["source"])} data · '
                f'{escape(a["alert_id"])}</small><small>Action: {escape(a["recommendation"])}</small></div>')
        if detail:
            with st.expander(f"Evidence for {a['alert_id']}"):
                evidence([f for f in frames if f["frame_id"] in a["frame_ids"]])

def battery_chart():
    data = pd.DataFrame([{"Time": pd.to_datetime(f["timestamp"]), "Battery %": f["battery_pct"],
                          "Frame": f["frame_id"]} for f in frames if f["battery_pct"] is not None])
    if data.empty:
        return
    st.subheader("Simulated battery level")
    line = alt.Chart(data).mark_line(point=True, color="#6C8EBF").encode(
        x="Time:T", y=alt.Y("Battery %:Q", scale=alt.Scale(domain=[0, 100])),
        tooltip=["Frame", "Time", "Battery %"])
    limit = alt.Chart(pd.DataFrame({"y": [Config().battery_min_pct]})).mark_rule(
        color="#D29922", strokeDash=[4, 4]).encode(y="y:Q")
    st.altair_chart((line + limit).properties(height=200), width="stretch")
    st.caption(f"Dashed line: {Config().battery_min_pct:g}% alert threshold.")

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

if page == "Overview":
    counts = [("Observations", len(frames)), ("Alerts", len(alerts))] + [
        (s.title() + " severity", sum(a["severity"] == s for a in alerts))
        for s in ("HIGH", "MEDIUM", "LOW")]
    st.html('<div class="stats">' + "".join(f"<div>{n}<b>{v}</b></div>" for n, v in counts) + "</div>")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Observation timeline")
        for f in reversed(frames[-6:]):
            flags = [a["severity"] for a in alerts if f["frame_id"] in a["frame_ids"]]
            level = "HIGH" if "HIGH" in flags else "MEDIUM" if "MEDIUM" in flags else ""
            st.html(f'<div class="row {level}"><small>{clock(f["timestamp"])} · Frame {f["frame_id"]} · '
                    f'{escape(f["zone"])}{" · " + level + " alert evidence" if level else ""}</small>'
                    f'{escape(f["description"])}</div>')
    with right:
        st.subheader("Recent alerts")
        show_alerts(alerts[-3:])
    battery_chart()
elif page == "Observations":
    c = st.columns(3)
    label = c[0].selectbox("Object", ["any", "truck", "car", "person"])
    zone = c[1].selectbox("Location", ["any"] + sorted({f["zone"] for f in frames}))
    colour = c[2].selectbox("Colour", ["any", "blue", "red", "white", "black"])
    c = st.columns(2)
    start = c[0].text_input("From", placeholder="YYYY-MM-DD HH:MM")
    end = c[1].text_input("To", placeholder="YYYY-MM-DD HH:MM")
    pick = lambda v: None if v == "any" else v
    try:
        start, end = [datetime.fromisoformat(t).isoformat() if t else None for t in (start, end)]
        ids = {r["frame_id"] for r in search(db, pick(label), pick(colour), start, end, pick(zone))}
        st.caption(f"{len(ids)} of {len(frames)} observations")
        evidence([f for f in frames if f["frame_id"] in ids])
    except ValueError:
        st.error("Enter times like 2026-01-15 23:58.")
elif page == "Add observation":
    st.caption("Entries are stored as simulated observations.")
    with st.form("add"):
        c = st.columns(2)
        when = c[0].text_input("Timestamp (YYYY-MM-DD HH:MM)", "2026-01-15 15:00")
        zone = c[1].selectbox("Location", ["main_gate", "garage", "backyard", "perimeter"])
        text = st.text_area("Frame description", "Blue Ford F150 pickup entering through the main gate.")
        c = st.columns(2)
        battery = c[0].number_input("Battery % (empty if missing)", 0.0, 100.0, value=None)
        altitude = c[1].number_input("Altitude m (empty if missing)", 0.0, 500.0, value=None)
        submitted = st.form_submit_button("Add observation", type="primary")
    if submitted:
        try:
            stamp = datetime.strptime(when.strip(), "%Y-%m-%d %H:%M").isoformat()
            if not text.strip():
                raise ValueError
            frame_id = max(f["frame_id"] for f in frames) + 1
            add_frame(db, {"frame_id": frame_id, "timestamp": stamp, "zone": zone,
                           "description": text.strip(), "battery_pct": battery, "altitude_m": altitude})
            new = run_alerts(db)
            st.session_state.flash = f"Added frame {frame_id}. New alerts: {len(new)}."
            st.rerun()
        except ValueError:
            st.error("Enter a description and a time like 2026-01-15 15:00.")
elif page == "Alerts":
    st.caption("Rule-based alerts. Matches do not confirm identity; verify before acting.")
    show_alerts(alerts, detail=True)
elif page == "Summary and questions":
    live = bool(os.environ.get("GROQ_API_KEY", "").strip())
    st.markdown(f"**Active mode: {'Groq LLM' if live else 'Local fallback'}**")
    st.caption("Relevant simulated records are sent to Groq when you press a button. "
               "Verify answers against the observations." if live else
               "Set GROQ_API_KEY and restart the app to use Groq.")
    if st.button("Summarise the video"):
        text, mode = summary(db)
        st.text(text)
        st.caption(f"Response from {mode}")
    with st.form("ask", border=False):
        question = st.text_input("Ask DroneGuard", placeholder="What vehicles were observed?")
        asked = st.form_submit_button("Ask")
    if asked and question.strip():
        text, mode = answer(db, question)
        st.text(text)
        st.caption(f"Response from {mode}")
else:
    st.markdown("""
- **Video:** text descriptions standing in for frames. No camera is connected and no computer vision runs.
- **Telemetry:** simulated battery and altitude values. No drone is connected.
- **Objects and alerts:** keyword matching and fixed rules. Identity is never confirmed.
- **Summary and answers:** Groq when configured, otherwise local templates and keyword lookup.
""")
