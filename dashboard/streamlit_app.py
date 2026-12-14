import requests
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import os
import sys
import threading
import time
import uvicorn

# Ensure the project root is in sys.path so `app.main` imports cleanly on Streamlit Cloud
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

def _start_embedded_backend():
    from app.main import app as fastapi_app
    uvicorn.run(fastapi_app, host="127.0.0.1", port=8000, log_level="warning")

# If the backend isn't already running locally, launch it in a background thread
try:
    import requests as _req
    _req.get("http://127.0.0.1:8000/health", timeout=0.5)
except Exception:
    thread = threading.Thread(target=_start_embedded_backend, daemon=True)
    thread.start()
    time.sleep(1.5)

API_BASE = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="PHANTOM V1.0 — Environmental Analysis Console",
    page_icon="📡",
    layout="wide",
)

st.title("PHANTOM V1.0 — Environmental Monitoring & Analysis Console")
st.caption(
    "Paranormal and Environmental Analysis Toolkit for Monitoring and Observation | "
    "Scientific Discipline Mode: Logs observations, baselines & temporal proximity without causal/paranormal claims."
)

# Check API health
try:
    health = requests.get(f"{API_BASE}/health", timeout=2).json()
    st.sidebar.success(f"Backend API: Connected ({health['version']})")
except Exception:
    st.error("Cannot reach FastAPI backend at http://127.0.0.1:8000. Start it with: `uvicorn app.main:app --reload`")
    st.stop()

# Sidebar: Session Management
st.sidebar.header("1. Investigation Session")
with st.sidebar.expander("Create New Session", expanded=False):
    new_name = st.text_input("Session Title", value="Room 204 Baseline & Demo")
    new_loc = st.text_input("Location Label", value="Lab Block B - Room 204")
    new_op = st.text_input("Operator", value="Md. Jahiruddin")
    new_ctx = st.text_area("Environmental Context", value="Windows closed, ceiling fan off, standard wall wiring.")
    if st.button("Start Simulation Session"):
        res = requests.post(
            f"{API_BASE}/sessions",
            json={
                "name": new_name,
                "location_label": new_loc,
                "operator_label": new_op,
                "mode": "simulation",
                "environment_context": new_ctx,
            },
        )
        if res.ok:
            st.sidebar.success("Session created!")
            st.rerun()

sessions = requests.get(f"{API_BASE}/sessions").json()
if not sessions:
    st.info("No sessions found. Create a new simulation session from the left sidebar to begin.")
    st.stop()

session_map = {f"{s['name']} [{s['mode'].upper()}] ({s['id']})": s for s in sessions}
selected_label = st.sidebar.selectbox("Active Investigation Session", list(session_map.keys()))
active_session = session_map[selected_label]
sid = active_session["id"]

# Sidebar: Simulation Runner
st.sidebar.header("2. Simulation Generator")
scenario = st.sidebar.selectbox(
    "Scenario Preset",
    ["appendix_a_demo", "baseline_quiet", "emf_appliance_spike", "draft_temp_drop"],
)
sim_duration = st.sidebar.slider("Duration (seconds)", min_value=20, max_value=180, value=60, step=10)
sim_seed = st.sidebar.number_input("Deterministic Seed", min_value=1, max_value=9999, value=42)
if st.sidebar.button("Run Simulation Stream"):
    with st.spinner("Generating synthetic EMF, Temperature & PIR streams..."):
        sim_res = requests.post(
            f"{API_BASE}/sessions/{sid}/simulate",
            json={"scenario": scenario, "duration_seconds": sim_duration, "seed": sim_seed},
        )
        if sim_res.ok:
            data = sim_res.json()
            st.sidebar.success(
                f"Ingested {data['ingested']['emf_readings']} EMF, "
                f"{data['ingested']['temperature_readings']} Temp, "
                f"{data['ingested']['pir_triggers']} PIR events."
            )
            st.rerun()

# Sidebar: Analysis Rule Config
st.sidebar.header("3. Analysis Rule Settings")
emf_thresh = st.sidebar.number_input("EMF Delta Threshold (±uT)", value=4.0, step=0.5)
temp_thresh = st.sidebar.number_input("Temp Delta Threshold (±degC)", value=0.35, step=0.05)
persist_n = st.sidebar.number_input("Persistence (samples)", min_value=1, max_value=10, value=2)
corr_win = st.sidebar.number_input("Correlation Window (sec)", min_value=1, max_value=120, value=10)
if st.sidebar.button("Apply Rules & Re-Analyse"):
    requests.put(
        f"{API_BASE}/sessions/{sid}/config",
        json={
            "emf_delta_threshold": emf_thresh,
            "temp_delta_threshold": temp_thresh,
            "persistence_samples": persist_n,
            "correlation_window_sec": corr_win,
            "pir_debounce_ms": 2000,
        },
    )
    st.rerun()

# Fetch Session Telemetry
emf_data = requests.get(f"{API_BASE}/emf/readings/{sid}").json()
temp_data = requests.get(f"{API_BASE}/temperature/readings/{sid}").json()
pir_data = requests.get(f"{API_BASE}/pir/events/{sid}").json()
baselines = requests.get(f"{API_BASE}/sessions/{sid}/baselines").json()
anomalies = requests.get(f"{API_BASE}/events/anomalies/{sid}").json()
correlations = requests.get(f"{API_BASE}/events/correlations/{sid}").json()

# Source Mode Banner
if active_session["mode"] == "simulation":
    st.warning("SOURCE MODE: SIMULATION — Synthetic data stream active for testing and development.")

# Top KPI Row
k1, k2, k3, k4, k5 = st.columns(5)
latest_emf = f"{emf_data[-1]['value']} {emf_data[-1]['unit']}" if emf_data else "No data"
latest_temp = f"{temp_data[-1]['value']} {temp_data[-1]['unit']}" if temp_data else "No data"
pir_triggers_count = sum(1 for p in pir_data if p["state"] == 1 and not p["is_debounced_duplicate"])

k1.metric("Latest EMF (Mag)", latest_emf)
k2.metric("Latest Ambient Temp", latest_temp)
k3.metric("PIR Triggers (Valid)", pir_triggers_count)
k4.metric("Candidate Flags", len(anomalies))
k5.metric("Correlation Clusters", len(correlations))

tab_overview, tab_timeline, tab_review, tab_report = st.tabs(
    ["Telemetry & Baselines", "Unified Event Timeline", "Candidate Review & Notes", "Session Report Export"]
)

with tab_overview:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("EMF Magnetic Flux Density (uT)")
        if emf_data:
            df_emf = pd.DataFrame(emf_data)
            fig_emf = go.Figure()
            fig_emf.add_trace(go.Scatter(x=df_emf["timestamp_utc"], y=df_emf["value"], mode="lines+markers", name="EMF (uT)"))
            if baselines["emf"]["mean"] is not None:
                b_mean = baselines["emf"]["mean"]
                fig_emf.add_hline(y=b_mean, line_dash="dash", line_color="green", annotation_text=f"Baseline Mean ({b_mean} uT)")
                fig_emf.add_hline(y=b_mean + emf_thresh, line_dash="dot", line_color="orange", annotation_text="+Threshold")
            fig_emf.update_layout(height=340, margin=dict(l=20, r=20, t=30, b=20))
            st.plotly_chart(fig_emf, use_container_width=True)
            st.json(baselines["emf"])
        else:
            st.info("No EMF readings recorded yet.")

    with c2:
        st.subheader("Ambient Temperature (degC)")
        if temp_data:
            df_temp = pd.DataFrame(temp_data)
            fig_temp = go.Figure()
            fig_temp.add_trace(go.Scatter(x=df_temp["timestamp_utc"], y=df_temp["value"], mode="lines+markers", name="Temp (degC)", line=dict(color="#d97706")))
            if baselines["ambient_temperature"]["mean"] is not None:
                t_mean = baselines["ambient_temperature"]["mean"]
                fig_temp.add_hline(y=t_mean, line_dash="dash", line_color="green", annotation_text=f"Baseline Mean ({t_mean} degC)")
                fig_temp.add_hline(y=t_mean - temp_thresh, line_dash="dot", line_color="orange", annotation_text="-Threshold")
            fig_temp.update_layout(height=340, margin=dict(l=20, r=20, t=30, b=20))
            st.plotly_chart(fig_temp, use_container_width=True)
            st.json(baselines["ambient_temperature"])
        else:
            st.info("No temperature readings recorded yet.")

    st.subheader("PIR Motion Event Log")
    if pir_data:
        st.dataframe(pd.DataFrame(pir_data), use_container_width=True)
    else:
        st.info("No PIR motion events recorded in this session.")

with tab_timeline:
    st.subheader("Temporal Correlation Groups")
    if correlations:
        for corr in correlations:
            st.info(
                f"**Cluster `{corr['id']}`** | Window: {corr['window_seconds']}s | Span: {corr['span_seconds']}s | "
                f"Streams: `{corr['parameters_involved']}`\n\n{corr['description']}"
            )
    else:
        st.write("No multi-parameter temporal clusters detected within the configured time window.")

    st.subheader("Chronological Candidate Events")
    if anomalies:
        st.dataframe(
            pd.DataFrame(anomalies)[
                ["id", "parameter", "rule_id", "severity", "start_time", "end_time", "deviation_value", "unit", "review_status"]
            ],
            use_container_width=True,
        )
    else:
        st.write("No candidate anomalies flagged.")

with tab_review:
    st.subheader("Inspect & Annotate Candidate Flags")
    if not anomalies:
        st.write("Nothing to review yet. Run a simulation scenario first.")
    else:
        for a in anomalies:
            with st.expander(f"[{a['severity']}] {a['parameter'].upper()} — {a['rule_id']} ({a['review_status']})", expanded=True):
                st.write(f"**Explanation:** {a['explanation']}")
                st.write(f"**Window:** `{a['start_time']}` to `{a['end_time']}` | **Samples:** {a['sample_count']}")
                if a["annotations"]:
                    for ann in a["annotations"]:
                        st.caption(f"Note by {ann['author_label']} [{ann['classification']}]: {ann['note']}")
                with st.form(key=f"form_{a['id']}"):
                    author = st.text_input("Reviewer", value="Md. Jahiruddin", key=f"auth_{a['id']}")
                    classification = st.selectbox(
                        "Review Classification",
                        ["Candidate Kept", "Ordinary Cause", "Dismissed", "Unreviewed"],
                        key=f"cls_{a['id']}",
                    )
                    note_txt = st.text_input("Context / Confounder Note (e.g., fridge compressor cycled on)", key=f"note_{a['id']}")
                    if st.form_submit_button("Save Review Note"):
                        if note_txt.strip():
                            requests.post(
                                f"{API_BASE}/events/anomalies/{a['id']}/annotate",
                                json={"author_label": author, "note": note_txt, "classification": classification},
                            )
                            st.success("Annotation saved.")
                            st.rerun()

with tab_report:
    st.subheader("Reproducible Session Report")
    rep = requests.get(f"{API_BASE}/sessions/{sid}/report").json()
    st.download_button(
        label="Download Markdown Report (.md)",
        data=rep["content"],
        file_name=f"PHANTOM_Report_{sid}.md",
        mime="text/markdown",
    )
    st.markdown(rep["content"])
