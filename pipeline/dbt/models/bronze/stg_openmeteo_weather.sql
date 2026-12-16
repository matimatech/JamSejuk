{{ config(materialized='view') }}

WITH raw_weather AS (
    SELECT
        CAST(city_slug AS VARCHAR) AS city_slug,
        CAST(hour_slot_utc AS TIMESTAMPTZ) AS hour_slot_utc,
        CAST(temp_c AS DOUBLE) AS temp_c,
        CAST(apparent_temp_c AS DOUBLE) AS apparent_temp_c,
        CAST(rain_prob_pct AS SMALLINT) AS rain_prob_pct,
        COALESCE(CAST(precip_mm AS DOUBLE), 0.0) AS precip_mm,
        CAST(uv_index AS DOUBLE) AS uv_index,
        CAST(wind_kmh AS DOUBLE) AS wind_kmh,
        CAST(ingested_at_utc AS TIMESTAMPTZ) AS ingested_at_utc
    FROM read_parquet(
        '{{ var("bronze_base_path", "../data/bronze") }}/openmeteo_weather/**/*.parquet',
        hive_partitioning=true,
        union_by_name=true
    )
)
SELECT
    city_slug,
    hour_slot_utc,
    temp_c,
    apparent_temp_c,
    rain_prob_pct,
    precip_mm,
    uv_index,
    wind_kmh,
    ingested_at_utc
FROM raw_weather
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY city_slug, hour_slot_utc
    ORDER BY ingested_at_utc DESC
) = 1
