from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.db_models import Investigation, Reading
from app.schemas.payloads import TemperatureReadingIn
from app.services.ingestion import ingest_temperature

router = APIRouter(prefix="/temperature", tags=["Temperature"])


@router.post("/readings")
def post_temperature_reading(payload: TemperatureReadingIn, db: Session = Depends(get_db)):
    sess = db.query(Investigation).filter(Investigation.id == payload.session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    rec = ingest_temperature(db, payload)
    return {"id": rec.id, "status": "ingested", "parameter": "temperature", "value": rec.value, "unit": rec.unit}


@router.get("/readings/{session_id}")
def get_temperature_readings(session_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(Reading)
        .filter(Reading.session_id == session_id, Reading.parameter == "temperature")
        .order_by(Reading.timestamp_utc.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "sensor_id": r.sensor_id,
            "measurement_type": r.measurement_type,
            "value": r.value,
            "unit": r.unit,
            "source_mode": r.source_mode,
            "quality_status": r.quality_status,
            "timestamp_utc": r.timestamp_utc,
        }
        for r in rows
    ]
