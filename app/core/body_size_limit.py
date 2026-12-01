from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import get_settings


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects requests whose declared Content-Length exceeds the configured cap, before
    the body is read into memory. A client that lies about Content-Length (or streams via
    chunked transfer-encoding, which omits it) isn't caught here - this is a cheap guard
    against accidental or lazy oversized payloads, not a substitute for a WAF/proxy-level
    limit in front of the service.
    """

    async def dispatch(self, request: Request, call_next):
        max_bytes = get_settings().max_request_body_bytes
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError:
                declared_size = None
            if declared_size is not None and declared_size > max_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": (
                            f"Request body too large ({declared_size} bytes); the limit is "
                            f"{max_bytes} bytes ({max_bytes // (1024 * 1024)}MB)."
                        )
                    },
                )
        return await call_next(request)
