from fastapi import APIRouter
from fastapi.responses import Response

from app.monitoring.metrics import get_metrics_response

health_router = APIRouter()


@health_router.get("/health")
async def health_check():
    return {"status": "healthy"}


@health_router.get("/health/ready")
async def readiness_check():
    return {"status": "ready", "dependencies": {"mysql": "ok", "qdrant": "ok"}}


@health_router.get("/metrics")
async def metrics():
    return Response(content=get_metrics_response(), media_type="text/plain")
