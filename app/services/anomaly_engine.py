from typing import List
from sqlalchemy.orm import Session
from app.models.db_models import Reading, MotionEvent, AnomalyEvent, AnalysisConfig
from app.services.baseline import compute_parameter_baseline
from app.core.timestamps import to_utc


def get_or_create_config(db: Session, session_id: str) -> AnalysisConfig:
    cfg = db.query(AnalysisConfig).filter(AnalysisConfig.session_id == session_id).first()
    if not cfg:
        cfg = AnalysisConfig(session_id=session_id)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def evaluate_session_anomalies(db: Session, session_id: str) -> List[AnomalyEvent]:
    cfg = get_or_create_config(db, session_id)

    # Clear prior derived flags so rules can be deterministically re-run (Section 9.1)
    db.query(AnomalyEvent).filter(AnomalyEvent.session_id == session_id).delete()
    db.commit()

    created_flags: List[AnomalyEvent] = []

    # 1. Evaluate continuous streams (EMF & Temperature)
    stream_specs = [
        ("emf", "magnetic_flux_density", cfg.emf_delta_threshold, "RULE-EMF-DELTA-01"),
        ("temperature", "ambient_temperature", cfg.temp_delta_threshold, "RULE-TEMP-DELTA-01"),
        ("temperature", "surface_temperature", cfg.temp_delta_threshold, "RULE-SURF-TEMP-DELTA-01"),
    ]

    for param, m_type, threshold, rule_id in stream_specs:
        baseline = compute_parameter_baseline(db, session_id, param, m_type)
        if baseline["valid_sample_count"] < 3 or baseline["mean"] is None:
            continue

        mean_val = baseline["mean"]
        readings = (
            db.query(Reading)
            .filter(
                Reading.session_id == session_id,
                Reading.parameter == param,
                Reading.measurement_type == m_type,
                Reading.quality_status == "valid",
            )
            .order_by(Reading.timestamp_utc.asc())
            .all()
        )

        streak: List[Reading] = []
        for r in readings:
            delta = r.value - mean_val
            if abs(delta) >= threshold:
                streak.append(r)
            else:
                if len(streak) >= cfg.persistence_samples:
                    created_flags.append(_build_continuous_flag(session_id, param, m_type, mean_val, threshold, rule_id, streak))
                streak = []

        if len(streak) >= cfg.persistence_samples:
            created_flags.append(_build_continuous_flag(session_id, param, m_type, mean_val, threshold, rule_id, streak))

    # 2. Evaluate discrete PIR motion events (non-debounced triggers)
    pir_triggers = (
        db.query(MotionEvent)
        .filter(
            MotionEvent.session_id == session_id,
            MotionEvent.state == 1,
            MotionEvent.quality_status == "valid",
            MotionEvent.is_debounced_duplicate == 0,
        )
        .order_by(MotionEvent.started_at.asc())
        .all()
    )

    for trig in pir_triggers:
        ts = to_utc(trig.started_at)
        flag = AnomalyEvent(
            session_id=session_id,
            parameter="pir",
            measurement_type="motion_trigger",
            start_time=ts,
            end_time=ts,
            rule_id="RULE-PIR-TRIGGER-01",
            severity="Informational",
            baseline_value=0.0,
            observed_value=1.0,
            deviation_value=1.0,
            unit="state",
            sample_count=1,
            explanation=(
                f"Discrete PIR infrared change detected on sensor '{trig.sensor_id}' "
                f"(hold_time={trig.hold_time_ms}ms). Indicates infrared change across sensing zones, not object identity."
            ),
            review_status="Unreviewed",
        )
        created_flags.append(flag)

    for f in created_flags:
        db.add(f)
    db.commit()
    for f in created_flags:
        db.refresh(f)

    return created_flags


def _build_continuous_flag(
    session_id: str,
    param: str,
    m_type: str,
    baseline_mean: float,
    threshold: float,
    rule_id: str,
    streak: List[Reading],
) -> AnomalyEvent:
    peak_reading = max(streak, key=lambda x: abs(x.value - baseline_mean))
    dev = round(peak_reading.value - baseline_mean, 4)
    ratio = abs(dev) / threshold if threshold > 0 else 1.0

    if ratio >= 2.0 and len(streak) >= 3:
        severity = "Priority Review"
    elif ratio >= 1.3 or len(streak) >= 2:
        severity = "Review"
    else:
        severity = "Informational"

    direction = "above" if dev > 0 else "below"
    explanation = (
        f"{m_type} persisted {direction} session baseline ({baseline_mean} {peak_reading.unit}) "
        f"for {len(streak)} consecutive valid samples. Peak={peak_reading.value} {peak_reading.unit} "
        f"(delta={dev:+} {peak_reading.unit}, configured threshold=±{threshold} {peak_reading.unit})."
    )

    return AnomalyEvent(
        session_id=session_id,
        parameter=param,
        measurement_type=m_type,
        start_time=to_utc(streak[0].timestamp_utc),
        end_time=to_utc(streak[-1].timestamp_utc),
        rule_id=rule_id,
        severity=severity,
        baseline_value=baseline_mean,
        observed_value=peak_reading.value,
        deviation_value=dev,
        unit=peak_reading.unit,
        sample_count=len(streak),
        explanation=explanation,
        review_status="Unreviewed",
    )
