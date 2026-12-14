from sqlalchemy.orm import Session
from app.models.db_models import Reading, MotionEvent
from app.schemas.payloads import EMFReadingIn, TemperatureReadingIn, PIRMotionIn
from app.sensors.emf import EMFAdapter
from app.sensors.temperature import TemperatureAdapter
from app.sensors.pir import PIRAdapter
from app.core.timestamps import to_utc, utc_now

emf_adapter = EMFAdapter()
temp_adapter = TemperatureAdapter()
pir_adapter = PIRAdapter()


def ingest_emf(db: Session, payload: EMFReadingIn) -> Reading:
    raw = payload.model_dump(mode="json")
    norm = emf_adapter.normalize(raw)
    record = Reading(
        session_id=payload.session_id,
        sensor_id=norm["sensor_id"],
        parameter="emf",
        measurement_type=norm["measurement_type"],
        axis=norm["axis"],
        value=norm["value"],
        unit=norm["unit"],
        source_mode=payload.source_mode,
        quality_status=payload.quality_status,
        timestamp_utc=to_utc(payload.timestamp_utc),
        received_at_utc=utc_now(),
        raw_payload=raw,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def ingest_temperature(db: Session, payload: TemperatureReadingIn) -> Reading:
    raw = payload.model_dump(mode="json")
    norm = temp_adapter.normalize(raw)
    record = Reading(
        session_id=payload.session_id,
        sensor_id=norm["sensor_id"],
        parameter="temperature",
        measurement_type=norm["measurement_type"],
        axis=None,
        value=norm["value"],
        unit=norm["unit"],
        source_mode=payload.source_mode,
        quality_status=payload.quality_status,
        timestamp_utc=to_utc(payload.timestamp_utc),
        received_at_utc=utc_now(),
        raw_payload=raw,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def ingest_pir(db: Session, payload: PIRMotionIn, debounce_ms: int = 2000) -> MotionEvent:
    raw = payload.model_dump(mode="json")
    norm = pir_adapter.normalize(raw)
    ts = to_utc(payload.timestamp_utc)

    # Check debounce against previous trigger in same session without deleting raw record
    is_dup = 0
    if norm["state"] == 1:
        last_trigger = (
            db.query(MotionEvent)
            .filter(
                MotionEvent.session_id == payload.session_id,
                MotionEvent.sensor_id == norm["sensor_id"],
                MotionEvent.state == 1,
                MotionEvent.is_debounced_duplicate == 0,
            )
            .order_by(MotionEvent.started_at.desc())
            .first()
        )
        if last_trigger:
            delta_ms = abs((ts - to_utc(last_trigger.started_at)).total_seconds() * 1000.0)
            if delta_ms < debounce_ms:
                is_dup = 1

    record = MotionEvent(
        session_id=payload.session_id,
        sensor_id=norm["sensor_id"],
        state=norm["state"],
        event_type=norm["event_type"],
        hold_time_ms=norm["hold_time_ms"],
        is_debounced_duplicate=is_dup,
        source_mode=payload.source_mode,
        quality_status=payload.quality_status,
        started_at=ts,
        received_at_utc=utc_now(),
        raw_payload=raw,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
