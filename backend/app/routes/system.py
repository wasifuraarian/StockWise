"""System routes: API root and health check."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.controllers.health_controller import HealthController

router = APIRouter(tags=["System"])


@router.get("")
def api_root():
    return {"name": "StockWise API", "docs": "/docs", "health": "/api/health"}


@router.get("/health")
def health():
    if not HealthController().check():
        return JSONResponse(status_code=503, content={"status": "down"})
    return {"status": "ok"}
