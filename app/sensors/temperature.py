from typing import Dict, Any
from app.sensors.base import BaseSensorAdapter


class TemperatureAdapter(BaseSensorAdapter):
    def __init__(self, sensor_id: str = "temp-01", model: str = "Sim-Ambient-Thermistor", unit: str = "degC"):
        super().__init__(sensor_id, model, unit)

    def normalize(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        val = float(raw_data["value"])
        unit = raw_data.get("unit", self.unit)
        # Normalize Fahrenheit to Celsius per Section 5.2
        if unit == "degF":
            val = (val - 32.0) * (5.0 / 9.0)
            unit = "degC"
        return {
            "sensor_id": raw_data.get("sensor_id", self.sensor_id),
            "parameter": "temperature",
            "measurement_type": raw_data.get("measurement_type", "ambient_temperature"),
            "axis": None,
            "value": round(val, 4),
            "unit": unit,
        }
