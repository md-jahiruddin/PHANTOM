from typing import List
from sqlalchemy.orm import Session
from app.models.db_models import AnomalyEvent, CorrelationGroup
from app.services.anomaly_engine import get_or_create_config
from app.core.timestamps import to_utc


def compute_temporal_correlations(db: Session, session_id: str) -> List[CorrelationGroup]:
    cfg = get_or_create_config(db, session_id)
    window_sec = cfg.correlation_window_sec

    db.query(CorrelationGroup).filter(CorrelationGroup.session_id == session_id).delete()
    db.commit()

    events = (
        db.query(AnomalyEvent)
        .filter(AnomalyEvent.session_id == session_id)
        .order_by(AnomalyEvent.start_time.asc())
        .all()
    )
    if len(events) < 2:
        return []

    groups: List[CorrelationGroup] = []
    used_indices = set()

    for i in range(len(events)):
        if i in used_indices:
            continue
        anchor = events[i]
        anchor_ts = to_utc(anchor.start_time)
        cluster = [anchor]
        cluster_indices = [i]

        for j in range(i + 1, len(events)):
            candidate = events[j]
            cand_ts = to_utc(candidate.start_time)
            diff = (cand_ts - anchor_ts).total_seconds()
            if diff <= window_sec:
                cluster.append(candidate)
                cluster_indices.append(j)
            else:
                break

        distinct_params = sorted(list({e.parameter for e in cluster}))
        # Group when at least 2 distinct sensor streams occur within the window
        if len(distinct_params) >= 2:
            for idx in cluster_indices:
                used_indices.add(idx)

            start_t = to_utc(cluster[0].start_time)
            end_t = to_utc(cluster[-1].end_time)
            span = round((to_utc(cluster[-1].start_time) - start_t).total_seconds(), 2)

            offsets = [
                f"{e.parameter.upper()} (+{round((to_utc(e.start_time) - start_t).total_seconds(), 2)}s)"
                for e in cluster
            ]
            desc = (
                f"Temporal proximity cluster across {', '.join(distinct_params)} within {window_sec}s window: "
                + " -> ".join(offsets)
                + ". Temporal proximity only; inspect environmental confounders."
            )

            grp = CorrelationGroup(
                session_id=session_id,
                window_seconds=window_sec,
                start_time=start_t,
                end_time=end_t,
                span_seconds=span,
                parameters_involved=",".join(distinct_params),
                event_ids=[e.id for e in cluster],
                description=desc,
                review_status="Unreviewed",
            )
            groups.append(grp)

    for g in groups:
        db.add(g)
    db.commit()
    for g in groups:
        db.refresh(g)

    return groups
