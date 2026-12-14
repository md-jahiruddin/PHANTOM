from abc import ABC, abstractmethod
from typing import Dict, Any


class BaseSensorAdapter(ABC):
    def __init__(self, sensor_id: str, model: str, unit: str):
        self.sensor_id = sensor_id
        self.model = model
        self.unit = unit

    @abstractmethod
    def normalize(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        pass
