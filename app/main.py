import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi.middleware import SlowAPIMiddleware

from app.core.body_size_limit import BodySizeLimitMiddleware
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.rate_limit import limiter
from app.modules.email_template.router import router as email_template_router
from app.modules.poster.router import router as poster_router
from app.modules.quiz.router import router as quiz_router

logging.basicConfig(level=logging.INFO)

settings = get_settings()

app = FastAPI(
    title="Combined AI Features API",
    description=(
        "Single deployable FastAPI service exposing multiple AI-powered feature APIs "
        "(quiz question generation, poster/banner generation, email template generation) "
        "under one host, each namespaced under its own /api/v1/<module> prefix. "
        "Stateless: every module returns its result directly in the response; this service "
        "does not persist any data - the calling application is responsible for storage."
    ),
    version="1.0.0",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Runs before CORS/rate-limit/routing since middlewares apply in reverse-add order (last
# added = outermost = runs first) - rejects oversized bodies as early as possible.
app.add_middleware(BodySizeLimitMiddleware)

register_exception_handlers(app)

app.include_router(quiz_router)
app.include_router(poster_router)
app.include_router(email_template_router)


@app.get("/health", tags=["health"])
@limiter.exempt
async def health(request: Request):
    return {
        "status": "ok",
        "gemini_configured": bool(settings.gemini_api_key),
        "modules": ["quiz", "poster", "email-template"],
    }
