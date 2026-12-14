import uuid
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from app.database.connection import Base
from app.core.timestamps import utc_now


def gen_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(String, primary_key=True, default=lambda: gen_id("sess"))
    name = Column(String, nullable=False)
    location_label = Column(String, nullable=False, default="Unspecified Room")
    operator_label = Column(String, nullable=False, default="Operator")
    mode = Column(String, nullable=False, default="simulation")  # simulation | hardware
    status = Column(String, nullable=False, default="active")    # active | closed
    started_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, default="")
    environment_context = Column(Text, default="")

    readings = relationship("Reading", back_populates="session", cascade="all, delete-orphan")
    motion_events = relationship("MotionEvent", back_populates="session", cascade="all, delete-orphan")
    anomaly_events = relationship("AnomalyEvent", back_populates="session", cascade="all, delete-orphan")
    correlations = relationship("CorrelationGroup", back_populates="session", cascade="all, delete-orphan")
    analysis_configs = relationship("AnalysisConfig", back_populates="session", cascade="all, delete-orphan")


class Sensor(Base):
    __tablename__ = "sensors"

    id = Column(String, primary_key=True)
    device_id = Column(String, nullable=False)
    parameter = Column(String, nullable=False)         # emf | temperature | pir
    model = Column(String, nullable=False)
    measurement_type = Column(String, nullable=False)  # magnetic_flux_density | ambient_temperature | surface_temperature | motion_trigger
    unit = Column(String, nullable=False)
    calibration_info = Column(Text, default="Simulated / Uncalibrated prototype")
    placement = Column(String, default="Center tripod")


class Reading(Base):
    __tablename__ = "readings"

    id = Column(String, primary_key=True, default=lambda: gen_id("rdg"))
    session_id = Column(String, ForeignKey("investigations.id"), nullable=False, index=True)
    sensor_id = Column(String, nullable=False)
    parameter = Column(String, nullable=False)         # emf | temperature
    measurement_type = Column(String, nullable=False)
    axis = Column(String, nullable=True)
    value = Column(Float, nullable=False)
    unit = Column(String, nullable=False)
    source_mode = Column(String, nullable=False, default="simulation")
    quality_status = Column(String, nullable=False, default="valid")  # valid | warning | invalid | stale
    timestamp_utc = Column(DateTime(timezone=True), nullable=False, index=True)
    received_at_utc = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    raw_payload = Column(JSON, nullable=True)

    session = relationship("Investigation", back_populates="readings")


class MotionEvent(Base):
    __tablename__ = "motion_events"

    id = Column(String, primary_key=True, default=lambda: gen_id("pir"))
    session_id = Column(String, ForeignKey("investigations.id"), nullable=False, index=True)
    sensor_id = Column(String, nullable=False)
    state = Column(Integer, nullable=False)            # 0 or 1
    event_type = Column(String, nullable=False, default="motion_triggered")
    hold_time_ms = Column(Integer, default=2000)
    is_debounced_duplicate = Column(Integer, default=0)
    source_mode = Column(String, nullable=False, default="simulation")
    quality_status = Column(String, nullable=False, default="valid")
    started_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    received_at_utc = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    raw_payload = Column(JSON, nullable=True)

    session = relationship("Investigation", back_populates="motion_events")


class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id = Column(String, primary_key=True, default=lambda: gen_id("anom"))
    session_id = Column(String, ForeignKey("investigations.id"), nullable=False, index=True)
    parameter = Column(String, nullable=False)         # emf | temperature | pir
    measurement_type = Column(String, nullable=False)
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    rule_id = Column(String, nullable=False)
    severity = Column(String, nullable=False, default="Review")  # Informational | Review | Priority Review
    baseline_value = Column(Float, nullable=True)
    observed_value = Column(Float, nullable=True)
    deviation_value = Column(Float, nullable=True)
    unit = Column(String, nullable=True)
    sample_count = Column(Integer, default=1)
    explanation = Column(Text, nullable=False)
    review_status = Column(String, nullable=False, default="Unreviewed")  # Unreviewed | Ordinary Cause | Candidate Kept | Dismissed

    session = relationship("Investigation", back_populates="anomaly_events")
    annotations = relationship("Annotation", back_populates="event", cascade="all, delete-orphan")


class CorrelationGroup(Base):
    __tablename__ = "correlations"

    id = Column(String, primary_key=True, default=lambda: gen_id("corr"))
    session_id = Column(String, ForeignKey("investigations.id"), nullable=False, index=True)
    window_seconds = Column(Integer, nullable=False)
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    span_seconds = Column(Float, nullable=False)
    parameters_involved = Column(String, nullable=False)
    event_ids = Column(JSON, nullable=False)
    description = Column(Text, nullable=False)
    review_status = Column(String, nullable=False, default="Unreviewed")

    session = relationship("Investigation", back_populates="correlations")


class AnalysisConfig(Base):
    __tablename__ = "analysis_configs"

    id = Column(String, primary_key=True, default=lambda: gen_id("cfg"))
    session_id = Column(String, ForeignKey("investigations.id"), nullable=False, index=True)
    emf_delta_threshold = Column(Float, default=4.0)
    temp_delta_threshold = Column(Float, default=0.35)
    persistence_samples = Column(Integer, default=2)
    correlation_window_sec = Column(Integer, default=10)
    pir_debounce_ms = Column(Integer, default=2000)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    session = relationship("Investigation", back_populates="analysis_configs")


class Annotation(Base):
    __tablename__ = "annotations"

    id = Column(String, primary_key=True, default=lambda: gen_id("note"))
    event_id = Column(String, ForeignKey("anomaly_events.id"), nullable=False, index=True)
    author_label = Column(String, nullable=False, default="Reviewer")
    note = Column(Text, nullable=False)
    classification = Column(String, nullable=False, default="Under Review")
    created_at = Column(DateTime(timezone=True), default=utc_now)

    event = relationship("AnomalyEvent", back_populates="annotations")
