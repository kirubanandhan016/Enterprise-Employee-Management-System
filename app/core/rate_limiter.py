"""Redis client management and rate limiting helpers."""

import time
from collections import defaultdict

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_redis_client: Redis | None = None


def get_redis_client() -> Redis:
    """Return a shared async Redis client instance."""
    global _redis_client
    if _redis_client is None:
        _redis_client = Redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


def set_redis_client(client: Redis | None) -> None:
    """Override the shared Redis client (used in tests)."""
    global _redis_client
    _redis_client = client


class RateLimiter:
    """Sliding/fixed window rate limiter backed by Redis with in-memory fallback."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._memory_buckets: dict[str, list[float]] = defaultdict(list)

    async def is_allowed(self, key: str) -> tuple[bool, int, int]:
        """Check whether a request is allowed.

        Returns (allowed, remaining, reset_seconds).
        """
        redis_key = f"ratelimit:{key}"
        try:
            client = get_redis_client()
            current = await client.incr(redis_key)
            if current == 1:
                await client.expire(redis_key, self.window_seconds)
            ttl = await client.ttl(redis_key)
            reset = ttl if ttl and ttl > 0 else self.window_seconds
            remaining = max(0, self.max_requests - int(current))
            return int(current) <= self.max_requests, remaining, reset
        except (RedisError, OSError):
            # Fall back to process-local tracking if Redis is temporarily unreachable
            now = time.monotonic()
            cutoff = now - self.window_seconds
            timestamps = [ts for ts in self._memory_buckets[key] if ts > cutoff]
            timestamps.append(now)
            self._memory_buckets[key] = timestamps
            remaining = max(0, self.max_requests - len(timestamps))
            return len(timestamps) <= self.max_requests, remaining, self.window_seconds
