from datetime import datetime

from pydantic import BaseModel


class MetricResponse(BaseModel):
    cpu: float
    memory: float
    timestamp: datetime


class MetricsEnvelope(BaseModel):
    source: str = "docker-stats"
    points: list[MetricResponse]
