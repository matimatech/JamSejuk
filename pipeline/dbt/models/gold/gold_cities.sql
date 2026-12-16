{{ config(materialized='table') }}
{% set raw_now = var('pipeline_now_utc', '') %}
{% set ref_now_sql = "CAST('" ~ raw_now ~ "' AS TIMESTAMPTZ)" if raw_now != '' else "CURRENT_TIMESTAMP" %}

WITH healthy_counts AS (
    SELECT
        city_slug,
        CAST(COUNT(*) AS INTEGER) AS healthy_station_count
    FROM {{ ref('dim_sensors') }}
    WHERE is_healthy_sensor = TRUE
    GROUP BY city_slug
)
SELECT
    c.city_slug,
    c.city_name,
    c.province,
    c.latitude,
    c.longitude,
    c.timezone,
    c.tz_label,
    CASE
        WHEN COALESCE(h.healthy_station_count, 0) >= 1 THEN 'sensor_fisik'
        ELSE 'estimasi_model'
    END AS active_source,
    COALESCE(h.healthy_station_count, 0) AS active_station_count,
    CASE
        WHEN COALESCE(h.healthy_station_count, 0) >= 1
            THEN 'Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo'
        ELSE 'Estimasi Model Area (Open-Meteo)'
    END AS provider_summary,
    c.display_order,
    {{ ref_now_sql }} AS updated_at_utc
FROM {{ ref('dim_cities') }} AS c
LEFT JOIN healthy_counts AS h
    ON c.city_slug = h.city_slug
ORDER BY c.display_order ASC
