"""Health and readiness check endpoints."""

from fastapi import APIRouter, Depends
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limiter import get_redis_client
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", summary="Liveness probe")
async def liveness() -> dict[str, str]:
    """Lightweight liveness endpoint for container orchestrators and load balancers."""
    return {"status": "alive"}


@router.get("", summary="Readiness and dependency health check")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    """Verify database and Redis connectivity."""
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    redis_status = "ok"
    try:
        client = get_redis_client()
        await client.ping()
    except (RedisError, OSError):
        redis_status = "unavailable"

    overall = "healthy" if db_status == "ok" else "unhealthy"
    return {
        "status": overall,
        "database": db_status,
        "redis": redis_status,
    }
