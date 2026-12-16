import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.responses import JSONResponse

from app.schemas.contracts import (
    ActivityMode,
    ApiErrorDetail,
    ApiErrorEnvelope,
    CacheWarmResponse,
    CitiesListResponse,
    FeedbackCreateRequest,
    FeedbackCreateResponse,
    HealthResponse,
    RecommendationResponse,
    ShareMetaResponse,
)
from app.services.recommendation_service import (
    CityNotFoundError,
    RecommendationService,
)

router = APIRouter(prefix="/api/v1")


def get_service(request: Request) -> RecommendationService:
    return request.app.state.recommendation_service


def get_now_utc(request: Request) -> datetime:
    clock = getattr(request.app.state, "clock_fn", None)
    if callable(clock):
        return clock()
    return datetime.now(timezone.utc)


@router.get(
    "/cities",
    response_model=CitiesListResponse,
    summary="Daftar 9 kota aktif V1 beserta zona waktu dan status sensor",
)
async def list_cities(
    response: Response,
    service: RecommendationService = Depends(get_service),
) -> CitiesListResponse:
    response.headers["Cache-Control"] = (
        "public, s-maxage=1800, stale-while-revalidate=3600"
    )
    return await service.get_cities_list()


@router.get(
    "/cities/{city_slug}/recommendations",
    response_model=RecommendationResponse,
    responses={404: {"model": ApiErrorEnvelope}, 422: {"model": ApiErrorEnvelope}},
    summary="Rekomendasi jendela jam terbaik per kota dan mode aktivitas",
)
async def get_city_recommendations(
    city_slug: str,
    response: Response,
    activity: ActivityMode = Query(default=ActivityMode.olahraga_lari),
    service: RecommendationService = Depends(get_service),
    now_utc: datetime = Depends(get_now_utc),
) -> RecommendationResponse:
    response.headers["Cache-Control"] = (
        "public, s-maxage=900, stale-while-revalidate=2700"
    )
    return await service.get_recommendation(
        city_slug=city_slug.lower().strip(),
        activity=activity,
        now_utc=now_utc,
    )


@router.get(
    "/cities/{city_slug}/share-meta",
    response_model=ShareMetaResponse,
    responses={404: {"model": ApiErrorEnvelope}, 422: {"model": ApiErrorEnvelope}},
    summary="Metadata SEO halaman kota, parameter kartu OG, dan teks berbagi WhatsApp",
)
async def get_city_share_meta(
    city_slug: str,
    response: Response,
    activity: ActivityMode = Query(default=ActivityMode.olahraga_lari),
    service: RecommendationService = Depends(get_service),
    now_utc: datetime = Depends(get_now_utc),
) -> ShareMetaResponse:
    response.headers["Cache-Control"] = (
        "public, s-maxage=900, stale-while-revalidate=2700"
    )
    return await service.get_share_meta(
        city_slug=city_slug.lower().strip(),
        activity=activity,
        now_utc=now_utc,
    )


@router.post(
    "/feedback",
    response_model=FeedbackCreateResponse,
    responses={
        200: {"model": FeedbackCreateResponse},
        201: {"model": FeedbackCreateResponse},
        404: {"model": ApiErrorEnvelope},
        429: {"model": ApiErrorEnvelope},
    },
    summary="Rekam umpan balik kenyamanan 1-klik secara anonim dan idempotent",
)
async def create_feedback(
    payload: FeedbackCreateRequest,
    request: Request,
    service: RecommendationService = Depends(get_service),
) -> JSONResponse:
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else "unknown")
    )

    limiter = request.app.state.feedback_rate_limiter
    if not limiter.allow(client_ip):
        err = ApiErrorEnvelope(
            error=ApiErrorDetail(
                code="RATE_LIMIT_EXCEEDED",
                message="Terlalu banyak kiriman dalam satu menit. Tunggu sebentar sebelum mengirim penilaian lagi.",
            )
        )
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content=err.model_dump(),
        )

    slug = payload.city_slug.lower().strip()
    city = await service.repo.get_city(slug)
    if city is None:
        raise CityNotFoundError(slug)

    recorded, feedback_id = await service.repo.insert_feedback(
        {
            "city_slug": slug,
            "activity": payload.activity.value,
            "hour_slot_utc": payload.hour_slot_utc,
            "is_comfortable": payload.is_comfortable,
            "displayed_score": payload.displayed_score,
            "data_source_type": payload.data_source_type.value,
            "anon_client_id": payload.anon_client_id.strip(),
        }
    )

    if recorded:
        resp_body = FeedbackCreateResponse(
            recorded=True,
            duplicate_ignored=False,
            feedback_id=feedback_id,
            message="Terima kasih, penilaian kenyamananmu sudah tercatat.",
        )
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content=resp_body.model_dump(),
        )

    resp_body = FeedbackCreateResponse(
        recorded=False,
        duplicate_ignored=True,
        feedback_id=None,
        message="Penilaianmu untuk jam ini sudah tercatat sebelumnya.",
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=resp_body.model_dump(),
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Pemeriksaan kesehatan server, koneksi database, dan usia pipa data",
)
async def health_check(
    response: Response,
    service: RecommendationService = Depends(get_service),
    now_utc: datetime = Depends(get_now_utc),
) -> HealthResponse:
    response.headers["Cache-Control"] = "public, max-age=60"
    db_ok, age_min = await service.repo.health_check(now_utc)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        storage_backend=service.repo.backend_name,
        db_connected=db_ok,
        cache_entries=service.cache.size,
        pipeline_age_minutes=age_min,
    )


@router.post(
    "/internal/cache/warm",
    response_model=CacheWarmResponse,
    responses={401: {"model": ApiErrorEnvelope}},
    summary="Bersihkan dan hangatkan ulang TTLCache RAM setelah sinkronisasi pipa per jam",
)
async def warm_internal_cache(
    request: Request,
    x_jamsejuk_token: str | None = Header(default=None, alias="X-JamSejuk-Token"),
    service: RecommendationService = Depends(get_service),
) -> JSONResponse | CacheWarmResponse:
    expected_token = request.app.state.settings.jamsejuk_cache_token
    if not x_jamsejuk_token or not secrets.compare_digest(
        x_jamsejuk_token, expected_token
    ):
        err = ApiErrorEnvelope(
            error=ApiErrorDetail(
                code="UNAUTHORIZED_CACHE_TOKEN",
                message="Token internal penghangat cache tidak sah.",
            )
        )
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=err.model_dump(),
        )

    cleared, warmed = await service.warm_all_caches()
    return CacheWarmResponse(
        cleared_entries=cleared,
        warmed_entries=warmed,
        status="warmed",
    )
