from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.db_models import AnomalyEvent, CorrelationGroup, Annotation
from app.schemas.payloads import AnnotationCreate

router = APIRouter(prefix="/events", tags=["Anomalies & Correlations"])


@router.get("/anomalies/{session_id}")
def list_anomalies(session_id: str, db: Session = Depends(get_db)):
    flags = (
        db.query(AnomalyEvent)
        .filter(AnomalyEvent.session_id == session_id)
        .order_by(AnomalyEvent.start_time.asc())
        .all()
    )
    result = []
    for f in flags:
        result.append({
            "id": f.id,
            "parameter": f.parameter,
            "measurement_type": f.measurement_type,
            "start_time": f.start_time,
            "end_time": f.end_time,
            "rule_id": f.rule_id,
            "severity": f.severity,
            "baseline_value": f.baseline_value,
            "observed_value": f.observed_value,
            "deviation_value": f.deviation_value,
            "unit": f.unit,
            "sample_count": f.sample_count,
            "explanation": f.explanation,
            "review_status": f.review_status,
            "annotations": [
                {
                    "id": a.id,
                    "author_label": a.author_label,
                    "note": a.note,
                    "classification": a.classification,
                    "created_at": a.created_at,
                }
                for a in f.annotations
            ],
        })
    return result


@router.post("/anomalies/{event_id}/annotate")
def annotate_anomaly(event_id: str, payload: AnnotationCreate, db: Session = Depends(get_db)):
    flag = db.query(AnomalyEvent).filter(AnomalyEvent.id == event_id).first()
    if not flag:
        raise HTTPException(status_code=404, detail="Anomaly event not found")
    note = Annotation(
        event_id=event_id,
        author_label=payload.author_label,
        note=payload.note,
        classification=payload.classification,
    )
    flag.review_status = payload.classification
    db.add(note)
    db.commit()
    db.refresh(note)
    return {"id": note.id, "event_id": event_id, "review_status": flag.review_status}


@router.get("/correlations/{session_id}")
def list_correlations(session_id: str, db: Session = Depends(get_db)):
    groups = (
        db.query(CorrelationGroup)
        .filter(CorrelationGroup.session_id == session_id)
        .order_by(CorrelationGroup.start_time.asc())
        .all()
    )
    return [
        {
            "id": g.id,
            "window_seconds": g.window_seconds,
            "start_time": g.start_time,
            "end_time": g.end_time,
            "span_seconds": g.span_seconds,
            "parameters_involved": g.parameters_involved,
            "event_ids": g.event_ids,
            "description": g.description,
            "review_status": g.review_status,
        }
        for g in groups
    ]
