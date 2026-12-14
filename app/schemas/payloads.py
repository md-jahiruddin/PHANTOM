import math
from datetime import datetime
from typing import Optional, Literal, List, Dict, Any
from pydantic import BaseModel, Field, field_validator


class SessionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    location_label: str = Field(default="Test Room A", max_length=120)
    operator_label: str = Field(default="Md. Jahiruddin", max_length=80)
    mode: Literal["simulation", "hardware"] = "simulation"
    notes: str = ""
    environment_context: str = "Standard indoor wiring; windows closed; no active HVAC."


class SessionOut(BaseModel):
    id: str
    name: str
    location_label: str
    operator_label: str
    mode: str
    status: str
    started_at: datetime
    ended_at: Optional[datetime]
    notes: str
    environment_context: str

    class Config:
        from_attributes = True


class ContinuousReadingIn(BaseModel):
    session_id: str
    sensor_id: str
    measurement_type: str
    value: float
    unit: str
    axis: Optional[str] = None
    timestamp_utc: datetime
    source_mode: Literal["simulation", "hardware"] = "simulation"
    quality_status: Literal["valid", "warning", "invalid", "stale"] = "valid"

    @field_validator("value")
    @classmethod
    def check_finite_value(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Reading value must be a finite number (not NaN or Inf).")
        return v


class EMFReadingIn(ContinuousReadingIn):
    measurement_type: Literal[
        "magnetic_flux_density",
        "ac_magnetic_field",
        "electric_field",
        "rf_field",
    ] = "magnetic_flux_density"
    unit: Literal["uT", "mT", "mG", "V/m", "W/m2"] = "uT"


class TemperatureReadingIn(ContinuousReadingIn):
    measurement_type: Literal["ambient_temperature", "surface_temperature"] = "ambient_temperature"
    unit: Literal["degC", "degF"] = "degC"


class PIRMotionIn(BaseModel):
    session_id: str
    sensor_id: str
    event_type: Literal["motion_triggered", "motion_cleared", "heartbeat"] = "motion_triggered"
    state: Literal[0, 1]
    hold_time_ms: int = Field(default=2000, ge=0)
    timestamp_utc: datetime
    source_mode: Literal["simulation", "hardware"] = "simulation"
    quality_status: Literal["valid", "warning", "invalid", "stale"] = "valid"


class AnalysisConfigUpdate(BaseModel):
    emf_delta_threshold: float = Field(default=4.0, gt=0)
    temp_delta_threshold: float = Field(default=0.35, gt=0)
    persistence_samples: int = Field(default=2, ge=1, le=20)
    correlation_window_sec: int = Field(default=10, ge=1, le=300)
    pir_debounce_ms: int = Field(default=2000, ge=0, le=60000)


class AnnotationCreate(BaseModel):
    author_label: str = Field(default="Reviewer", max_length=80)
    note: str = Field(..., min_length=1)
    classification: Literal["Unreviewed", "Ordinary Cause", "Candidate Kept", "Dismissed"] = "Candidate Kept"


class SimulationRunRequest(BaseModel):
    scenario: Literal["baseline_quiet", "appendix_a_demo", "emf_appliance_spike", "draft_temp_drop"] = "appendix_a_demo"
    duration_seconds: int = Field(default=60, ge=10, le=600)
    seed: int = Field(default=42)
