from fastapi import APIRouter, Depends, Request

from core.dependencies import get_current_user
from core.rate_limiter import limiter
from models.user import User
from schemas.metrics import MetricsEnvelope
from services.metrics_service import MetricsService

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("", response_model=MetricsEnvelope)
@limiter.limit("60/minute")
def get_metrics(request: Request, _: User = Depends(get_current_user)):
    return MetricsService.get_metrics()
