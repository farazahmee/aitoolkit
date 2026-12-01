"""Shared in-memory rate limiting (slowapi), keyed per-API-key (falling back to client IP
when auth is disabled). Protects the Gemini-backed generate endpoints from being hammered
by a single caller - each call is slow and costs real money.

Caveat, documented for whoever deploys this: this is in-process memory, so limits reset on
restart and are NOT shared across multiple container instances/tasks. Fine for a single ECS
task; if you scale to multiple tasks, each enforces its own independent limit unless you
swap the storage backend for something shared (e.g. Redis, which `limits`/`slowapi` support
natively).
"""

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import get_settings

_settings = get_settings()

# Practically-unlimited ceiling used when rate limiting is turned off via config, so routes
# can keep an unconditional @limiter.limit(...) decorator rather than branching per-request.
_UNLIMITED = "1000000/minute"


def _rate_limit_key(request: Request) -> str:
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return f"key:{api_key}"
    return f"ip:{get_remote_address(request)}"


def _limit(value: str) -> str:
    return value if _settings.rate_limit_enabled else _UNLIMITED


DEFAULT_LIMIT = _limit(_settings.rate_limit_default)
QUIZ_GENERATE_LIMIT = _limit(_settings.quiz_rate_limit_generate)
POSTER_GENERATE_LIMIT = _limit(_settings.poster_rate_limit_generate)
EMAIL_GENERATE_LIMIT = _limit(_settings.email_rate_limit_generate)

limiter = Limiter(key_func=_rate_limit_key, default_limits=[DEFAULT_LIMIT])
