from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.db_models import Investigation, Reading
from app.schemas.payloads import EMFReadingIn
from app.services.ingestion import ingest_emf

router = APIRouter(prefix="/emf", tags=["EMF"])


@router.post("/readings")
def post_emf_reading(payload: EMFReadingIn, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == payload.session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    rec = ingest_emf(db, payload)
    return {"id": rec.id, "status": "ingested", "parameter": "emf", "value": rec.value, "unit": rec.unit}


@router.get("/readings/{session_id}")
def get_emf_readings(session_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(Reading)
        .filter(Reading.session_id == session_id, Reading.parameter == "emf")
        .order_by(Reading.timestamp_utc.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "sensor_id": r.sensor_id,
            "measurement_type": r.measurement_type,
            "axis": r.axis,
            "value": r.value,
            "unit": r.unit,
            "source_mode": r.source_mode,
            "quality_status": r.quality_status,
            "timestamp_utc": r.timestamp_utc,
        }
        for r in rows
    ]
