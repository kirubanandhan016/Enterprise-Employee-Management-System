"""Rate limiting middleware using Redis-backed window tracking."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.rate_limiter import RateLimiter

EXEMPT_PATHS = {"/docs", "/redoc", "/openapi.json", "/api/v1/health", "/api/v1/health/live"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforces per-client IP rate limits when RATE_LIMIT_ENABLED is true."""

    def __init__(self, app, max_requests: int | None = None, window_seconds: int | None = None):
        super().__init__(app)
        self.limiter = RateLimiter(
            max_requests=max_requests or settings.RATE_LIMIT_REQUESTS,
            window_seconds=window_seconds or settings.RATE_LIMIT_WINDOW_SECONDS,
        )

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not settings.RATE_LIMIT_ENABLED or request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        allowed, remaining, reset_seconds = await self.limiter.is_allowed(client_ip)

        if not allowed:
            request_id = getattr(request.state, "request_id", None)
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please retry later.",
                    "error_code": "RATE_LIMIT_EXCEEDED",
                    "request_id": request_id,
                },
                headers={
                    "Retry-After": str(reset_seconds),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
