# PHANTOM V1.0 — Paranormal and Environmental Analysis Toolkit for Monitoring and Observation

**Status:** Software-First Prototype (V1.0)  
**Core Principle:** PHANTOM records, validates, and analyses environmental observations (EMF, Temperature, PIR Motion) and flags temporal correlations for human review. It does not assert causal or paranormal claims.

## Architecture
- **Backend API (`app/`):** FastAPI + Pydantic validation + SQLite (SQLAlchemy) persistence + rule-based baseline/anomaly engine + temporal correlation engine + deterministic simulation generator.
- **Frontend Dashboard (`dashboard/`):** Streamlit + Plotly investigator interface with live monitoring, baseline summaries, candidate-anomaly inspection, timeline correlation, review annotations, and reproducible report export.

## Quickstart (Windows / Linux / macOS)

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux/macOS:
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the FastAPI Backend (Terminal 1):**
   ```bash
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   API docs available at: `http://127.0.0.1:8000/docs`

4. **Run the Streamlit Dashboard (Terminal 2):**
   ```bash
   streamlit run dashboard/streamlit_app.py
   ```
   Dashboard available at: `http://localhost:8501`

5. **Run Automated Tests:**
   ```bash
   pytest -v
   ```
