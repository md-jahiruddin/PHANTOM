from typing import Dict, Any
from app.sensors.base import BaseSensorAdapter


class EMFAdapter(BaseSensorAdapter):
    def __init__(self, sensor_id: str = "emf-01", model: str = "Sim-3Axis-Magnetometer", unit: str = "uT"):
        super().__init__(sensor_id, model, unit)

    def normalize(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        val = float(raw_data["value"])
        unit = raw_data.get("unit", self.unit)
        # Convert mT to uT if needed while keeping raw payload untouched
        if unit == "mT":
            val = val * 1000.0
            unit = "uT"
        return {
            "sensor_id": raw_data.get("sensor_id", self.sensor_id),
            "parameter": "emf",
            "measurement_type": raw_data.get("measurement_type", "magnetic_flux_density"),
            "axis": raw_data.get("axis", "magnitude"),
            "value": round(val, 4),
            "unit": unit,
        }
