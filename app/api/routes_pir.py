from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.db_models import Investigation, MotionEvent
from app.schemas.payloads import PIRMotionIn
from app.services.ingestion import ingest_pir
from app.services.anomaly_engine import get_or_create_config

router = APIRouter(prefix="/pir", tags=["PIR Motion"])


@router.post("/events")
def post_pir_event(payload: PIRMotionIn, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == payload.session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    cfg = get_or_create_config(db, payload.session_id)
    rec = ingest_pir(db, payload, debounce_ms=cfg.pir_debounce_ms)
    return {
        "id": rec.id,
        "status": "ingested",
        "parameter": "pir",
        "state": rec.state,
        "is_debounced_duplicate": bool(rec.is_debounced_duplicate),
    }


@router.get("/events/{session_id}")
def get_pir_events(session_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(MotionEvent)
        .filter(MotionEvent.session_id == session_id)
        .order_by(MotionEvent.started_at.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "sensor_id": r.sensor_id,
            "event_type": r.event_type,
            "state": r.state,
            "hold_time_ms": r.hold_time_ms,
            "is_debounced_duplicate": bool(r.is_debounced_duplicate),
            "source_mode": r.source_mode,
            "quality_status": r.quality_status,
            "started_at": r.started_at,
        }
        for r in rows
    ]
