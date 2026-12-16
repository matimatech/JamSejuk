from contextlib import asynccontextmanager
from typing import AsyncIterator, Callable
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import router as v1_router
from app.cache import InMemoryApiCache
from app.config import Settings, get_settings
from app.rate_limit import SlidingWindowRateLimiter
from app.repository import ServingRepository, build_repository
from app.schemas.contracts import ApiErrorDetail, ApiErrorEnvelope
from app.services.recommendation_service import (
    CityNotFoundError,
    DecisionDataUnavailableError,
    RecommendationService,
)


def create_app(
    settings: Settings | None = None,
    repo_override: ServingRepository | None = None,
    clock_fn: Callable[[], datetime] | None = None,
) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if repo_override is not None:
            repo = repo_override
            await repo.connect()
        else:
            repo = await build_repository(
                database_url=cfg.database_url,
                local_sqlite_fallback_path=cfg.local_sqlite_fallback_path,
                env_mode=cfg.jamsejuk_env,
            )

        cache = InMemoryApiCache(
            maxsize=128, ttl_seconds=cfg.jamsejuk_cache_ttl_seconds
        )
        application.state.settings = cfg
        application.state.repo = repo
        application.state.cache = cache
        application.state.clock_fn = clock_fn
        application.state.feedback_rate_limiter = SlidingWindowRateLimiter(
            max_requests=cfg.feedback_rate_limit_per_min,
            window_seconds=60.0,
        )
        application.state.recommendation_service = RecommendationService(
            repo=repo,
            cache=cache,
            public_site_url=cfg.public_site_url,
        )
        try:
            yield
        finally:
            await repo.close()

    application = FastAPI(
        title="JamSejuk REST API",
        description=(
            "Layanan OLTP pembaca skor kenyamanan aktivitas luar ruang untuk kota-kota di Indonesia "
            "(tanpa login, cache 3 lapis, dan umpan balik 1-klik idempotent)."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.exception_handler(CityNotFoundError)
    async def handle_city_not_found(
        _request: Request, exc: CityNotFoundError
    ) -> JSONResponse:
        body = ApiErrorEnvelope(
            error=ApiErrorDetail(code="CITY_NOT_FOUND", message=str(exc))
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND, content=body.model_dump()
        )

    @application.exception_handler(DecisionDataUnavailableError)
    async def handle_data_unavailable(
        _request: Request, exc: DecisionDataUnavailableError
    ) -> JSONResponse:
        body = ApiErrorEnvelope(
            error=ApiErrorDetail(code="DECISION_DATA_UNAVAILABLE", message=str(exc))
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump()
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first_err = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first_err.get("loc", []))
        msg = first_err.get("msg", "Parameter permintaan tidak sah.")
        body = ApiErrorEnvelope(
            error=ApiErrorDetail(
                code="INVALID_REQUEST_PARAMETER",
                message=f"Parameter tidak sah pada '{loc}': {msg}",
            )
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=body.model_dump(),
        )

    @application.exception_handler(HTTPException)
    async def handle_http_exception(
        _request: Request, exc: HTTPException
    ) -> JSONResponse:
        body = ApiErrorEnvelope(
            error=ApiErrorDetail(
                code=f"HTTP_{exc.status_code}",
                message=str(exc.detail),
            )
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    application.include_router(v1_router)
    return application


app = create_app()
