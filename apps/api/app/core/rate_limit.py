from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import get_settings
from app.core.logging import logger

settings = get_settings()

# Redis-backed rate limiting with an in-memory fallback, so a Redis outage cannot break the API.
# Short socket timeouts matter because slowapi talks to Redis synchronously.
try:
    limiter = Limiter(
        key_func=get_remote_address,
        storage_uri=settings.resolved_redis_url,
        storage_options={"socket_connect_timeout": 2, "socket_timeout": 2},
        strategy="fixed-window",
        in_memory_fallback_enabled=True,
    )
except Exception as e:
    logger.warning(f"Invalid rate limit storage ({type(e).__name__}). Using in-memory limits.")
    limiter = Limiter(key_func=get_remote_address)


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    # Same error envelope as every other API error, so the client can show the message
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "RATE_LIMITED",
                "message": f"Too many requests (limit: {exc.detail}). Please wait a moment and try again.",
            }
        },
    )


def setup_rate_limiting(app: FastAPI):
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
