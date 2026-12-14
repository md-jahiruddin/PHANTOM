from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database.connection import Base, get_db

TEST_DB_URL = "sqlite:///./data/test_phantom.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)


def test_end_to_end_session_simulation_and_correlation():
    # 1. Create investigation session
    res = client.post(
        "/sessions",
        json={
            "name": "Pytest Validation Run",
            "location_label": "Unit Test Chamber",
            "operator_label": "Tester",
            "mode": "simulation",
        },
    )
    assert res.status_code == 200
    session_id = res.json()["id"]

    # 2. Reject non-finite EMF reading (FR-06)
    bad_res = client.post(
        "/emf/readings",
        json={
            "session_id": session_id,
            "sensor_id": "emf-test",
            "measurement_type": "magnetic_flux_density",
            "value": "not-a-number",
            "unit": "uT",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "source_mode": "simulation",
        },
    )
    assert bad_res.status_code == 422

    # 3. Run deterministic Appendix A demo simulation
    sim_res = client.post(
        f"/sessions/{session_id}/simulate",
        json={"scenario": "appendix_a_demo", "duration_seconds": 30, "seed": 42},
    )
    assert sim_res.status_code == 200
    sim_data = sim_res.json()
    assert sim_data["ingested"]["emf_readings"] == 30
    assert sim_data["ingested"]["pir_triggers"] == 1
    assert sim_data["candidate_flags_created"] >= 2
    assert sim_data["correlation_groups_created"] >= 1

    # 4. Export Markdown report and verify disclaimer & mode watermark
    rep_res = client.get(f"/sessions/{session_id}/report")
    assert rep_res.status_code == 200
    report_md = rep_res.json()["content"]
    assert "SIMULATION" in report_md
    assert "does not establish a paranormal cause" in report_md


def test_pir_debounce():
    res = client.post("/sessions", json={"name": "PIR Debounce Test", "mode": "simulation"})
    sid = res.json()["id"]
    t0 = datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)

    r1 = client.post(
        "/pir/events",
        json={"session_id": sid, "sensor_id": "pir-1", "state": 1, "timestamp_utc": t0.isoformat()},
    )
    assert r1.json()["is_debounced_duplicate"] is False

    # Second trigger 500ms later should be flagged as debounced duplicate while preserving raw record
    r2 = client.post(
        "/pir/events",
        json={
            "session_id": sid,
            "sensor_id": "pir-1",
            "state": 1,
            "timestamp_utc": (t0 + timedelta(milliseconds=500)).isoformat(),
        },
    )
    assert r2.json()["is_debounced_duplicate"] is True
