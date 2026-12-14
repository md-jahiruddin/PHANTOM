from sqlalchemy.orm import Session
from app.models.db_models import Investigation, Reading, MotionEvent, AnomalyEvent, CorrelationGroup
from app.services.baseline import compute_parameter_baseline
from app.services.anomaly_engine import get_or_create_config
from app.core.config import settings
from app.core.timestamps import format_iso_utc, utc_now


def generate_markdown_report(db: Session, session_id: str) -> str:
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise ValueError(f"Session {session_id} not found.")

    cfg = get_or_create_config(db, session_id)
    emf_base = compute_parameter_baseline(db, session_id, "emf", "magnetic_flux_density")
    temp_base = compute_parameter_baseline(db, session_id, "temperature", "ambient_temperature")

    total_readings = db.query(Reading).filter(Reading.session_id == session_id).count()
    invalid_readings = db.query(Reading).filter(Reading.session_id == session_id, Reading.quality_status != "valid").count()
    pir_events = db.query(MotionEvent).filter(MotionEvent.session_id == session_id).order_by(MotionEvent.started_at.asc()).all()
    anomalies = db.query(AnomalyEvent).filter(AnomalyEvent.session_id == session_id).order_by(AnomalyEvent.start_time.asc()).all()
    correlations = db.query(CorrelationGroup).filter(CorrelationGroup.session_id == session_id).order_by(CorrelationGroup.start_time.asc()).all()

    lines = [
        f"# PHANTOM V1.0 — Investigation Session Report",
        f"**Generated UTC:** {format_iso_utc(utc_now())} | **Software Version:** {settings.app_version}",
        f"**SOURCE MODE:** `{sess.mode.upper()}` {'(SYNTHETIC SIMULATION DATA — NOT FIELD EVIDENCE)' if sess.mode == 'simulation' else ''}",
        "",
        "## 1. Investigation Metadata & Environmental Context",
        f"- **Session ID:** `{sess.id}`",
        f"- **Title:** {sess.name}",
        f"- **Location Label:** {sess.location_label}",
        f"- **Operator:** {sess.operator_label}",
        f"- **Status:** {sess.status}",
        f"- **Started (UTC):** {format_iso_utc(sess.started_at)}",
        f"- **Ended (UTC):** {format_iso_utc(sess.ended_at) if sess.ended_at else 'Active / Ongoing'}",
        f"- **Environmental Context:** {sess.environment_context or 'None recorded'}",
        f"- **Operator Notes:** {sess.notes or 'None recorded'}",
        "",
        "## 2. Data Coverage & Baseline Summary",
        f"- **Total Continuous Readings:** {total_readings} (Non-valid excluded from baseline: {invalid_readings})",
        f"- **EMF Baseline ({emf_base['measurement_type']}):** Samples={emf_base['valid_sample_count']}, Mean={emf_base['mean']} {emf_base['unit'] or ''}, Median={emf_base['median']}, StdDev={emf_base['std_dev']}, Min={emf_base['min']}, Max={emf_base['max']} [{emf_base['status']}]",
        f"- **Temperature Baseline ({temp_base['measurement_type']}):** Samples={temp_base['valid_sample_count']}, Mean={temp_base['mean']} {temp_base['unit'] or ''}, Median={temp_base['median']}, StdDev={temp_base['std_dev']}, Min={temp_base['min']}, Max={temp_base['max']} [{temp_base['status']}]",
        f"- **PIR Motion Events Logged:** {len(pir_events)} total records",
        "",
        "## 3. Analysis Configuration Rules",
        f"- **EMF Deviation Threshold:** ±{cfg.emf_delta_threshold} uT from session baseline mean",
        f"- **Temperature Deviation Threshold:** ±{cfg.temp_delta_threshold} degC from session baseline mean",
        f"- **Persistence Requirement:** {cfg.persistence_samples} consecutive valid samples",
        f"- **Correlation Time Window:** {cfg.correlation_window_sec} seconds",
        f"- **PIR Debounce Window:** {cfg.pir_debounce_ms} ms",
        "",
        "## 4. Candidate Anomaly Flags (For Human Review)",
    ]

    if not anomalies:
        lines.append("_No candidate anomaly flags generated under current rule settings._")
    else:
        for a in anomalies:
            lines.append(
                f"- **[{a.severity}] `{a.id}` ({a.parameter.upper()} / {a.rule_id})** | "
                f"{format_iso_utc(a.start_time)} -> {format_iso_utc(a.end_time)} | "
                f"Status: **{a.review_status}** | {a.explanation}"
            )
            for ann in a.annotations:
                lines.append(f"  - *Reviewer Note ({ann.author_label} — {ann.classification}):* {ann.note}")

    lines.extend(["", "## 5. Temporal Correlation Groups"])
    if not correlations:
        lines.append("_No cross-parameter events occurred within the configured correlation window._")
    else:
        for c in correlations:
            lines.append(
                f"- **`{c.id}`** | {format_iso_utc(c.start_time)} -> {format_iso_utc(c.end_time)} "
                f"(Span: {c.span_seconds}s / Window: {c.window_seconds}s) | {c.description}"
            )

    lines.extend([
        "",
        "## 6. Scientific Interpretation & Limitations",
        "- PHANTOM V1.0 records environmental measurements and highlights statistical deviations and temporal proximity.",
        "- A candidate anomaly flag or temporal correlation **does not establish a paranormal cause**.",
        "- Investigators must verify ordinary confounders: electrical wiring, appliances, phones, HVAC airflow, drafts, sunlight, pets, and sensor drift.",
    ])

    return "\n".join(lines)
