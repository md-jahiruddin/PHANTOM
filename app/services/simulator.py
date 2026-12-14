import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.schemas.payloads import EMFReadingIn, TemperatureReadingIn, PIRMotionIn
from app.services.ingestion import ingest_emf, ingest_temperature, ingest_pir
from app.services.anomaly_engine import evaluate_session_anomalies, get_or_create_config
from app.services.correlation import compute_temporal_correlations


def run_simulation_scenario(
    db: Session,
    session_id: str,
    scenario: str = "appendix_a_demo",
    duration_seconds: int = 60,
    seed: int = 42,
) -> dict:
    rng = random.Random(seed)
    cfg = get_or_create_config(db, session_id)
    base_time = datetime.now(timezone.utc) - timedelta(seconds=duration_seconds)

    emf_count = 0
    temp_count = 0
    pir_count = 0

    for sec in range(0, duration_seconds):
        ts = base_time + timedelta(seconds=sec)

        # Default quiet room values
        emf_val = 45.0 + rng.uniform(-0.35, 0.35)
        temp_val = 25.1 + rng.uniform(-0.04, 0.04)
        pir_trigger = False

        if scenario == "appendix_a_demo":
            # Mirrors Appendix A sequence around midpoint of session
            mid = duration_seconds // 2
            if mid <= sec <= mid + 3:
                emf_val = 51.2 + rng.uniform(-0.2, 0.2)
            if mid + 2 <= sec <= mid + 5:
                temp_val = 24.65 + rng.uniform(-0.03, 0.03)
            if sec == mid + 3:
                pir_trigger = True

        elif scenario == "emf_appliance_spike":
            if 20 <= sec <= 26:
                emf_val = 56.5 + rng.uniform(-0.5, 0.5)

        elif scenario == "draft_temp_drop":
            if sec >= 18:
                drop = min(0.85, (sec - 18) * 0.06)
                temp_val = 25.1 - drop + rng.uniform(-0.02, 0.02)

        ingest_emf(
            db,
            EMFReadingIn(
                session_id=session_id,
                sensor_id="emf-sim-01",
                measurement_type="magnetic_flux_density",
                value=round(emf_val, 3),
                unit="uT",
                axis="magnitude",
                timestamp_utc=ts,
                source_mode="simulation",
                quality_status="valid",
            ),
        )
        emf_count += 1

        ingest_temperature(
            db,
            TemperatureReadingIn(
                session_id=session_id,
                sensor_id="temp-sim-01",
                measurement_type="ambient_temperature",
                value=round(temp_val, 3),
                unit="degC",
                timestamp_utc=ts,
                source_mode="simulation",
                quality_status="valid",
            ),
        )
        temp_count += 1

        if pir_trigger:
            ingest_pir(
                db,
                PIRMotionIn(
                    session_id=session_id,
                    sensor_id="pir-sim-01",
                    event_type="motion_triggered",
                    state=1,
                    hold_time_ms=2000,
                    timestamp_utc=ts,
                    source_mode="simulation",
                    quality_status="valid",
                ),
                debounce_ms=cfg.pir_debounce_ms,
            )
            pir_count += 1

    flags = evaluate_session_anomalies(db, session_id)
    correlations = compute_temporal_correlations(db, session_id)

    return {
        "session_id": session_id,
        "scenario": scenario,
        "source_mode": "simulation",
        "ingested": {
            "emf_readings": emf_count,
            "temperature_readings": temp_count,
            "pir_triggers": pir_count,
        },
        "candidate_flags_created": len(flags),
        "correlation_groups_created": len(correlations),
    }
