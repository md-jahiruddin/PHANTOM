from typing import Dict, Any, List
import numpy as np
from sqlalchemy.orm import Session
from app.models.db_models import Reading


def compute_parameter_baseline(
    db: Session,
    session_id: str,
    parameter: str,
    measurement_type: str | None = None,
) -> Dict[str, Any]:
    query = db.query(Reading).filter(
        Reading.session_id == session_id,
        Reading.parameter == parameter,
        Reading.quality_status == "valid",
    )
    if measurement_type:
        query = query.filter(Reading.measurement_type == measurement_type)

    rows: List[Reading] = query.order_by(Reading.timestamp_utc.asc()).all()
    if not rows:
        return {
            "parameter": parameter,
            "measurement_type": measurement_type or "all",
            "valid_sample_count": 0,
            "mean": None,
            "median": None,
            "std_dev": None,
            "min": None,
            "max": None,
            "p95": None,
            "unit": None,
            "status": "insufficient_data",
        }

    values = np.array([r.value for r in rows], dtype=float)
    return {
        "parameter": parameter,
        "measurement_type": rows[0].measurement_type,
        "valid_sample_count": int(len(values)),
        "mean": round(float(np.mean(values)), 4),
        "median": round(float(np.median(values)), 4),
        "std_dev": round(float(np.std(values, ddof=1)) if len(values) > 1 else 0.0, 4),
        "min": round(float(np.min(values)), 4),
        "max": round(float(np.max(values)), 4),
        "p95": round(float(np.percentile(values, 95)), 4),
        "unit": rows[0].unit,
        "status": "provisional" if len(values) < 10 else "established",
    }
