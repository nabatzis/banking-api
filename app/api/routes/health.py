"""Health check routes for monitoring."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_db
from app.core.logging import get_logger
from app.schemas.common import HealthCheck

router = APIRouter(tags=["Health"])
settings = get_settings()
logger = get_logger()


@router.get(
    "/health",
    response_model=HealthCheck,
    summary="Health check endpoint",
)
def health_check(db: Session = Depends(get_db)):
    """
    Check the health status of the API.

    Returns:
    - **status**: Overall service status (healthy/unhealthy)
    - **database**: Database connection status
    - **version**: API version
    - **environment**: Current environment
    """
    # Check database connectivity
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = "unhealthy"
        logger.error("Database health check failed", extra={"error": str(e)})

    overall_status = "healthy" if db_status == "healthy" else "unhealthy"

    return HealthCheck(
        status=overall_status,
        database=db_status,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
    )


@router.get(
    "/ready",
    summary="Readiness probe",
)
def readiness_check(db: Session = Depends(get_db)):
    """
    Kubernetes readiness probe.

    Returns 200 if the service is ready to accept traffic.
    """
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not ready",
        )


@router.get(
    "/live",
    summary="Liveness probe",
)
def liveness_check():
    """
    Kubernetes liveness probe.

    Returns 200 if the service is alive.
    """
    return {"status": "alive"}
