from typing import Dict, Any
from app.sensors.base import BaseSensorAdapter


class PIRAdapter(BaseSensorAdapter):
    def __init__(self, sensor_id: str = "pir-01", model: str = "Sim-HC-SR501-PIR", unit: str = "state"):
        super().__init__(sensor_id, model, unit)

    def normalize(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        state = int(raw_data["state"])
        if state not in (0, 1):
            raise ValueError("PIR state must be binary (0 or 1).")
        return {
            "sensor_id": raw_data.get("sensor_id", self.sensor_id),
            "parameter": "pir",
            "event_type": raw_data.get("event_type", "motion_triggered" if state == 1 else "motion_cleared"),
            "state": state,
            "hold_time_ms": int(raw_data.get("hold_time_ms", 2000)),
        }
