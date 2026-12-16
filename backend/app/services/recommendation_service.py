from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.cache import InMemoryApiCache
from app.repository import ServingRepository, parse_utc_datetime
from app.schemas.contracts import (
    ACTIVITY_DISPLAY_LABELS,
    ActivityMode,
    AvoidWindowItem,
    BestWindowItem,
    CitiesListResponse,
    CityListItem,
    CitySummary,
    DataSourceInfo,
    DataSourceType,
    DecisionStatus,
    FreshnessInfo,
    FreshnessStatus,
    HorizonInfo,
    HorizonMode,
    HourlyStripItem,
    LeastRiskWindowItem,
    RecommendationResponse,
    SeoMetadataPayload,
    ShareCardPayload,
    ShareMetaResponse,
)


class CityNotFoundError(Exception):
    def __init__(self, city_slug: str) -> None:
        super().__init__(f"Kota '{city_slug}' belum tersedia di cakupan JamSejuk V1.")
        self.city_slug = city_slug


class DecisionDataUnavailableError(Exception):
    def __init__(self, city_slug: str, activity: str) -> None:
        super().__init__(
            f"Data jadwal untuk kota '{city_slug}' ({activity}) belum tersedia. Jalankan sinkronisasi pipa data terlebih dahulu."
        )


def compute_freshness(
    pipeline_updated_at_utc: str,
    city_timezone: str,
    tz_label: str,
    now_utc: datetime,
) -> FreshnessInfo:
    updated_utc_dt = parse_utc_datetime(pipeline_updated_at_utc)
    tz = ZoneInfo(city_timezone)
    updated_local_dt = updated_utc_dt.astimezone(tz)
    age_minutes = max(0, int((now_utc - updated_utc_dt).total_seconds() // 60))

    if age_minutes < 120:
        status = FreshnessStatus.fresh
    elif age_minutes <= 360:
        status = FreshnessStatus.stale_warning
    else:
        status = FreshnessStatus.stale_critical

    return FreshnessInfo(
        updated_at_utc=updated_utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        updated_at_local=updated_local_dt.isoformat(timespec="seconds"),
        updated_time_short=f"{updated_local_dt.strftime('%H:%M')} {tz_label}",
        age_minutes=age_minutes,
        status=status,
    )


def select_horizon_mode(city_timezone: str, now_utc: datetime) -> HorizonMode:
    local_now = now_utc.astimezone(ZoneInfo(city_timezone))
    if local_now.hour >= 21:
        return HorizonMode.besok
    return HorizonMode.hari_ini


class RecommendationService:
    def __init__(
        self,
        repo: ServingRepository,
        cache: InMemoryApiCache,
        public_site_url: str = "https://jamsejuk.id",
    ) -> None:
        self.repo = repo
        self.cache = cache
        self.public_site_url = public_site_url.rstrip("/")

    async def get_cities_list(self) -> CitiesListResponse:
        cache_key = "cities:all"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        rows = await self.repo.list_cities()
        latest_utc = (
            max((r["updated_at_utc"] for r in rows), default=None)
            or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        default_slug = "jakarta"
        if rows and not any(r["slug"] == "jakarta" for r in rows):
            default_slug = rows[0]["slug"]

        resp = CitiesListResponse(
            updated_at_utc=latest_utc,
            default_city_slug=default_slug,
            cities=[
                CityListItem(
                    slug=r["slug"],
                    name=r["name"],
                    province=r["province"],
                    timezone=r["timezone"],
                    tz_label=r["tz_label"],
                    active_source=r["active_source"],
                    active_station_count=r["active_station_count"],
                )
                for r in rows
            ],
        )
        self.cache.set(cache_key, resp)
        return resp

    async def get_recommendation(
        self,
        city_slug: str,
        activity: ActivityMode,
        now_utc: datetime | None = None,
    ) -> RecommendationResponse:
        effective_now = now_utc or datetime.now(timezone.utc)
        city = await self.repo.get_city(city_slug)
        if city is None:
            raise CityNotFoundError(city_slug)

        desired_horizon = select_horizon_mode(city["timezone"], effective_now)
        cache_key = f"rec:{city_slug}:{activity.value}:{desired_horizon.value}"

        # Read cached raw DB bundle (decision + hourly strip), then compute live age_minutes
        raw_bundle = self.cache.get(cache_key)
        if raw_bundle is None:
            decision = await self.repo.get_daily_decision(
                city_slug, activity.value, desired_horizon.value
            )
            if decision is None:
                # Graceful fallback if only the other horizon row exists in DB
                alt_horizon = (
                    HorizonMode.hari_ini
                    if desired_horizon == HorizonMode.besok
                    else HorizonMode.besok
                )
                decision = await self.repo.get_daily_decision(
                    city_slug, activity.value, alt_horizon.value
                )
                if decision is None:
                    raise DecisionDataUnavailableError(city_slug, activity.value)
                desired_horizon = alt_horizon

            hourly_rows = await self.repo.get_hourly_strip(
                city_slug, activity.value, decision["target_date_local"]
            )
            raw_bundle = (city, decision, hourly_rows, desired_horizon)
            self.cache.set(cache_key, raw_bundle)

        city_data, decision_data, hourly_data, resolved_horizon = raw_bundle

        freshness = compute_freshness(
            pipeline_updated_at_utc=decision_data["pipeline_updated_at_utc"],
            city_timezone=city_data["timezone"],
            tz_label=city_data["tz_label"],
            now_utc=effective_now,
        )

        decision_status = DecisionStatus(decision_data["decision_status"])
        best_windows = (
            []
            if decision_status == DecisionStatus.no_ideal_window
            else [BestWindowItem(**w) for w in decision_data["best_windows"]]
        )
        least_risk = (
            LeastRiskWindowItem(**decision_data["least_risk_window"])
            if decision_data["least_risk_window"] is not None
            else None
        )
        avoid_windows = [AvoidWindowItem(**w) for w in decision_data["avoid_windows"]]
        hourly_strip = [HourlyStripItem(**h) for h in hourly_data]

        horizon_label = (
            "Rekomendasi Besok"
            if resolved_horizon == HorizonMode.besok
            else "Hari Ini"
        )

        return RecommendationResponse(
            city=CitySummary(
                slug=city_data["slug"],
                name=city_data["name"],
                province=city_data["province"],
                timezone=city_data["timezone"],
                tz_label=city_data["tz_label"],
            ),
            activity=activity,
            horizon=HorizonInfo(
                mode=resolved_horizon,
                label=horizon_label,
                target_date_local=decision_data["target_date_local"],
            ),
            freshness=freshness,
            data_source=DataSourceInfo(
                type=DataSourceType(decision_data["data_source_type"]),
                fallback_active=bool(decision_data["fallback_active"]),
                badge_text=decision_data["badge_text"],
            ),
            decision_status=decision_status,
            best_windows=best_windows,
            least_risk_window=least_risk,
            avoid_windows=avoid_windows,
            hourly_strip=hourly_strip,
        )

    async def get_share_meta(
        self,
        city_slug: str,
        activity: ActivityMode,
        now_utc: datetime | None = None,
    ) -> ShareMetaResponse:
        rec = await self.get_recommendation(city_slug, activity, now_utc=now_utc)
        tz_label = rec.city.tz_label
        city_name = rec.city.name
        act_label = ACTIVITY_DISPLAY_LABELS[activity]
        day_phrase = "Besok" if rec.horizon.mode == HorizonMode.besok else "Hari Ini"

        updated_local_dt = datetime.fromisoformat(rec.freshness.updated_at_local)
        slot_version = updated_local_dt.strftime("%Y%m%d%H")
        og_image_path = (
            f"/api/og?city={city_slug}&activity={activity.value}&slot={slot_version}"
        )
        canonical_path = f"/kota/{city_slug}"
        share_url = f"{self.public_site_url}{canonical_path}"

        avoid_summary: str | None = None
        if rec.avoid_windows:
            first_avoid = rec.avoid_windows[0]
            avoid_summary = (
                f"{first_avoid.start_local} - {first_avoid.end_local} {tz_label.value}"
            )

        source_short = (
            "Sensor Fisik Darat"
            if rec.data_source.type == DataSourceType.sensor_fisik
            else "Estimasi Model Area"
        )

        if rec.decision_status == DecisionStatus.no_ideal_window:
            lr = rec.least_risk_window
            headline_window = (
                f"{lr.start_local} - {lr.end_local} {tz_label.value}"
                if lr is not None
                else f"Dalam Ruang ({tz_label.value})"
            )
            headline_score = lr.comfort_score if lr is not None else 0
            headline_reason = (
                lr.reason_text
                if lr is not None
                else "Cuaca atau kualitas udara kurang bersahabat seharian."
            )
            seo_title = (
                f"JamSejuk {city_name} {day_phrase}: Cuaca & Udara Kurang Ideal di Luar"
            )
            seo_desc = (
                f"Belum ada jendela jam ideal untuk {act_label.lower()} di {city_name} {day_phrase.lower()}. "
                f"Jam paling minim risiko: {headline_window}. Cek jadwal tanpa login."
            )
            wa_lines = [
                f"JamSejuk {city_name} {day_phrase} (Mode: {act_label})",
                "- Status: Belum ada jam ideal di luar ruang",
                f"- Jam paling minim risiko: {headline_window} (Skor {headline_score}/100)",
                f"- Catatan: {headline_reason}",
                f"Cek jadwal kotamu (tanpa login): {share_url}",
            ]
        else:
            top = rec.best_windows[0]
            headline_window = (
                f"{top.start_local} - {top.end_local} {tz_label.value}"
            )
            headline_score = top.comfort_score
            headline_reason = top.reason_text
            window_dot = headline_window.replace(":", ".")
            seo_title = (
                f"JamSejuk {city_name} {day_phrase}: Jam Terbaik {act_label} {window_dot}"
            )
            avoid_clause = (
                f" Hindari pukul {avoid_summary.replace(':', '.')}."
                if avoid_summary
                else ""
            )
            seo_desc = (
                f"Skor kenyamanan {headline_score}/100 ({headline_reason})."
                f"{avoid_clause} Cek jadwal nyaman keluar rumah tanpa login."
            )
            label_prefix = (
                "Jam paling nyaman"
                if rec.decision_status == DecisionStatus.ideal
                else "Opsi cukup nyaman"
            )
            wa_lines = [
                f"JamSejuk {city_name} {day_phrase} (Mode: {act_label})",
                f"- {label_prefix}: {headline_window} (Skor {headline_score}/100)",
                f"- Alasan: {headline_reason}",
            ]
            if len(rec.best_windows) > 1:
                alt = rec.best_windows[1]
                wa_lines.append(
                    f"- Alternatif: {alt.start_local} - {alt.end_local} {tz_label.value} (Skor {alt.comfort_score}/100)"
                )
            if avoid_summary:
                wa_lines.append(f"- Sebaiknya hindari: {avoid_summary}")
            wa_lines.append(f"Cek jadwal kotamu (tanpa login): {share_url}")

        return ShareMetaResponse(
            city_slug=city_slug,
            city_name=city_name,
            tz_label=tz_label,
            activity=activity,
            activity_label=act_label,
            horizon_mode=rec.horizon.mode,
            horizon_label=rec.horizon.label,
            decision_status=rec.decision_status,
            slot_version=slot_version,
            seo=SeoMetadataPayload(
                title=seo_title,
                description=seo_desc,
                canonical_path=canonical_path,
            ),
            share_card=ShareCardPayload(
                og_image_path=og_image_path,
                headline_window=headline_window,
                headline_score=headline_score,
                headline_reason=headline_reason,
                avoid_summary=avoid_summary,
                source_badge=source_short,
                whatsapp_text="\n".join(wa_lines),
            ),
        )

    async def warm_all_caches(self) -> tuple[int, int]:
        cleared = self.cache.clear()
        cities_resp = await self.get_cities_list()
        warmed = 1
        now_utc = datetime.now(timezone.utc)
        for city in cities_resp.cities:
            for mode in ActivityMode:
                try:
                    await self.get_recommendation(city.slug, mode, now_utc=now_utc)
                    warmed += 1
                except DecisionDataUnavailableError:
                    continue
        return cleared, warmed
