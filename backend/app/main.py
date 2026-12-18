import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import correlation_id_ctx, setup_logging
from app.database.session import engine
from app.schemas.common import HealthResponse

settings = get_settings()
setup_logging()

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.rate_limit_per_minute}/minute"],
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Modular Monolith API for LeadPilot AI with LangGraph orchestration, Google Gemini, and Supabase PostgreSQL persistence.",
        lifespan=lifespan,
        swagger_ui_parameters={
            "tryItOutEnabled": True,
            "persistAuthorization": True,
        },
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def correlation_and_security_headers(request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        token = correlation_id_ctx.set(corr_id)
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = corr_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            return response
        finally:
            correlation_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(api_router)

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check() -> HealthResponse:
        db_status = "healthy"
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            db_status = "unavailable"

        if not settings.redis_url:
            redis_status = "not_configured"
        else:
            redis_status = "healthy"
            try:
                import redis

                r = redis.from_url(settings.redis_url, socket_connect_timeout=1)
                r.ping()
            except Exception:
                redis_status = "unavailable"

        return HealthResponse(
            status="ok" if db_status == "healthy" else "degraded",
            environment=settings.app_env,
            database=db_status,
            redis=redis_status,
            ai_provider=settings.ai_provider,
            timestamp=datetime.now(timezone.utc),
        )

    return app


app = create_app()
