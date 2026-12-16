{{ config(materialized='view') }}

WITH raw_sensors AS (
    SELECT
        CAST(city_slug AS VARCHAR) AS city_slug,
        CAST(location_id AS BIGINT) AS location_id,
        CAST(sensor_id AS BIGINT) AS sensor_id,
        CAST(station_name AS VARCHAR) AS station_name,
        CAST(provider_name AS VARCHAR) AS provider_name,
        CAST(station_lat AS DOUBLE) AS station_lat,
        CAST(station_lon AS DOUBLE) AS station_lon,
        CAST(distance_m AS DOUBLE) AS distance_m,
        CAST(hour_slot_utc AS TIMESTAMPTZ) AS hour_slot_utc,
        CAST(measured_at_utc AS TIMESTAMPTZ) AS measured_at_utc,
        CAST(raw_pm25_ugm3 AS DOUBLE) AS raw_pm25_ugm3,
        CAST(ingested_at_utc AS TIMESTAMPTZ) AS ingested_at_utc
    FROM read_parquet(
        '{{ var("bronze_base_path", "../data/bronze") }}/openaq_sensors/**/*.parquet',
        hive_partitioning=true,
        union_by_name=true
    )
)
SELECT
    city_slug,
    location_id,
    sensor_id,
    station_name,
    provider_name,
    station_lat,
    station_lon,
    distance_m,
    hour_slot_utc,
    measured_at_utc,
    raw_pm25_ugm3,
    ingested_at_utc
FROM raw_sensors
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY city_slug, sensor_id, hour_slot_utc
    ORDER BY ingested_at_utc DESC
) = 1
