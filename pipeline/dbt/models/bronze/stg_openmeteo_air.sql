{{ config(materialized='view') }}

WITH raw_air AS (
    SELECT
        CAST(city_slug AS VARCHAR) AS city_slug,
        CAST(hour_slot_utc AS TIMESTAMPTZ) AS hour_slot_utc,
        CAST(model_pm25_ugm3 AS DOUBLE) AS model_pm25_ugm3,
        CAST(model_pm10_ugm3 AS DOUBLE) AS model_pm10_ugm3,
        CAST(model_us_aqi AS SMALLINT) AS model_us_aqi,
        CAST(ingested_at_utc AS TIMESTAMPTZ) AS ingested_at_utc
    FROM read_parquet(
        '{{ var("bronze_base_path", "../data/bronze") }}/openmeteo_air/**/*.parquet',
        hive_partitioning=true,
        union_by_name=true
    )
)
SELECT
    city_slug,
    hour_slot_utc,
    model_pm25_ugm3,
    model_pm10_ugm3,
    model_us_aqi,
    ingested_at_utc
FROM raw_air
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY city_slug, hour_slot_utc
    ORDER BY ingested_at_utc DESC
) = 1
