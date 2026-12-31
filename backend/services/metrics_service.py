from schemas.metrics import MetricResponse, MetricsEnvelope
from services.realtime_service import metrics_history


class MetricsService:
    @staticmethod
    def get_metrics() -> MetricsEnvelope:
        return MetricsEnvelope(points=[MetricResponse(**item) for item in list(metrics_history)])
