from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.db_models import Investigation, AnalysisConfig
from app.schemas.payloads import SessionCreate, SessionOut, AnalysisConfigUpdate, SimulationRunRequest
from app.services.simulator import run_simulation_scenario
from app.services.anomaly_engine import evaluate_session_anomalies, get_or_create_config
from app.services.correlation import compute_temporal_correlations
from app.services.baseline import compute_parameter_baseline
from app.services.reporting import generate_markdown_report
from app.core.timestamps import utc_now

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.post("", response_model=SessionOut)
def create_session(payload: SessionCreate, db: Session = Depends(get_db)):
    sess = Investigation(
        name=payload.name,
        location_label=payload.location_label,
        operator_label=payload.operator_label,
        mode=payload.mode,
        notes=payload.notes,
        environment_context=payload.environment_context,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)

    cfg = AnalysisConfig(session_id=sess.id)
    db.add(cfg)
    db.commit()
    return sess


@router.get("", response_model=list[SessionOut])
def list_sessions(db: Session = Depends(get_db)):
    return db.query(Investigation).order_by(Investigation.started_at.desc()).all()


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: str, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return sess


@router.post("/{session_id}/close", response_model=SessionOut)
def close_session(session_id: str, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess.status = "closed"
    sess.ended_at = utc_now()
    db.commit()
    db.refresh(sess)
    return sess


@router.get("/{session_id}/baselines")
def get_session_baselines(session_id: str, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session_id,
        "emf": compute_parameter_baseline(db, session_id, "emf", "magnetic_flux_density"),
        "ambient_temperature": compute_parameter_baseline(db, session_id, "temperature", "ambient_temperature"),
        "surface_temperature": compute_parameter_baseline(db, session_id, "temperature", "surface_temperature"),
    }


@router.put("/{session_id}/config")
def update_analysis_config(session_id: str, payload: AnalysisConfigUpdate, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    cfg = get_or_create_config(db, session_id)
    cfg.emf_delta_threshold = payload.emf_delta_threshold
    cfg.temp_delta_threshold = payload.temp_delta_threshold
    cfg.persistence_samples = payload.persistence_samples
    cfg.correlation_window_sec = payload.correlation_window_sec
    cfg.pir_debounce_ms = payload.pir_debounce_ms
    db.commit()

    flags = evaluate_session_anomalies(db, session_id)
    corrs = compute_temporal_correlations(db, session_id)
    return {
        "message": "Configuration updated and session re-analysed.",
        "candidate_flags": len(flags),
        "correlation_groups": len(corrs),
    }


@router.post("/{session_id}/simulate")
def simulate_into_session(session_id: str, payload: SimulationRunRequest, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    if sess.mode != "simulation":
        raise HTTPException(status_code=400, detail="Cannot inject simulated data into a hardware-mode session.")
    return run_simulation_scenario(
        db=db,
        session_id=session_id,
        scenario=payload.scenario,
        duration_seconds=payload.duration_seconds,
        seed=payload.seed,
    )


@router.post("/{session_id}/analyze")
def trigger_analysis(session_id: str, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    flags = evaluate_session_anomalies(db, session_id)
    corrs = compute_temporal_correlations(db, session_id)
    return {
        "session_id": session_id,
        "candidate_flags": len(flags),
        "correlation_groups": len(corrs),
    }


@router.get("/{session_id}/report")
def export_session_report(session_id: str, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    md_text = generate_markdown_report(db, session_id)
    return {"session_id": session_id, "format": "markdown", "content": md_text}
