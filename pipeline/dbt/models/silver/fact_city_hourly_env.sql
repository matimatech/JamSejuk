{{ config(materialized='table') }}
{% set raw_now = var('pipeline_now_utc', '') %}
{% set ref_now_sql = "CAST('" ~ raw_now ~ "' AS TIMESTAMPTZ)" if raw_now != '' else "CURRENT_TIMESTAMP" %}

WITH healthy_city_pm25 AS (
    SELECT
        city_slug,
        COUNT(*) AS healthy_station_count,
        SUM(latest_pm25_ugm3 * (1.0 / GREATEST(distance_km, 0.5)))
            / SUM(1.0 / GREATEST(distance_km, 0.5)) AS weighted_sensor_pm25
    FROM {{ ref('dim_sensors') }}
    WHERE is_healthy_sensor = TRUE
    GROUP BY city_slug
),
joined_base AS (
    SELECT
        w.city_slug,
        w.hour_slot_utc,
        timezone(c.timezone, w.hour_slot_utc) AS local_ts,
        CAST(timezone(c.timezone, w.hour_slot_utc) AS DATE) AS local_date,
        CAST(EXTRACT(HOUR FROM timezone(c.timezone, w.hour_slot_utc)) AS SMALLINT) AS local_hour_int,
        STRFTIME(timezone(c.timezone, w.hour_slot_utc), '%H:%M') AS hour_local_label,
        (EXTRACT(HOUR FROM timezone(c.timezone, w.hour_slot_utc)) BETWEEN 5 AND 20) AS is_active_window,
        CASE
            WHEN h.weighted_sensor_pm25 IS NOT NULL
                 AND w.hour_slot_utc BETWEEN date_trunc('hour', {{ ref_now_sql }}) - INTERVAL '1 hour'
                                         AND date_trunc('hour', {{ ref_now_sql }}) + INTERVAL '2 hours'
            THEN FLOOR(h.weighted_sensor_pm25 * 100.0 + 0.5) / 100.0
            ELSE NULL
        END AS sensor_pm25_ugm3,
        a.model_pm25_ugm3,
        a.model_us_aqi,
        CAST(FLOOR(w.temp_c * 10.0 + 0.5) / 10.0 AS NUMERIC(4,1)) AS temp_c,
        CAST(FLOOR(w.apparent_temp_c * 10.0 + 0.5) / 10.0 AS NUMERIC(4,1)) AS apparent_temp_c,
        CAST(w.rain_prob_pct AS SMALLINT) AS rain_prob_pct,
        CAST(FLOOR(w.precip_mm * 100.0 + 0.5) / 100.0 AS NUMERIC(5,2)) AS precip_mm,
        CAST(FLOOR(w.uv_index * 10.0 + 0.5) / 10.0 AS NUMERIC(4,1)) AS uv_index,
        CAST(FLOOR(w.wind_kmh * 10.0 + 0.5) / 10.0 AS NUMERIC(5,1)) AS wind_kmh
    FROM {{ ref('stg_openmeteo_weather') }} AS w
    INNER JOIN {{ ref('stg_openmeteo_air') }} AS a
        ON w.city_slug = a.city_slug
       AND w.hour_slot_utc = a.hour_slot_utc
    INNER JOIN {{ ref('dim_cities') }} AS c
        ON w.city_slug = c.city_slug
    LEFT JOIN healthy_city_pm25 AS h
        ON w.city_slug = h.city_slug
    WHERE w.hour_slot_utc BETWEEN {{ ref_now_sql }} - INTERVAL '30 hours'
                              AND {{ ref_now_sql }} + INTERVAL '54 hours'
),
resolved_air AS (
    SELECT
        city_slug,
        hour_slot_utc,
        local_ts,
        local_date,
        local_hour_int,
        hour_local_label,
        is_active_window,
        sensor_pm25_ugm3,
        model_pm25_ugm3,
        CAST(
            FLOOR(COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) * 100.0 + 0.5) / 100.0
            AS NUMERIC(6,2)
        ) AS pm25_ugm3,
        CASE
            WHEN sensor_pm25_ugm3 IS NOT NULL OR model_us_aqi IS NULL THEN
                CAST(FLOOR(
                    CASE
                        WHEN COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) <= 0.0   THEN 0.0
                        WHEN COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) <= 12.0  THEN (50.0 / 12.0) * COALESCE(sensor_pm25_ugm3, model_pm25_ugm3)
                        WHEN COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) <= 35.4  THEN 50.0 + ((COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) - 12.0) / 23.4) * 50.0
                        WHEN COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) <= 55.4  THEN 100.0 + ((COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) - 35.4) / 20.0) * 50.0
                        WHEN COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) <= 150.4 THEN 150.0 + ((COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) - 55.4) / 95.0) * 50.0
                        WHEN COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) <= 250.4 THEN 200.0 + ((COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) - 150.4) / 100.0) * 100.0
                        ELSE LEAST(500.0, 300.0 + ((COALESCE(sensor_pm25_ugm3, model_pm25_ugm3) - 250.4) / 250.0) * 200.0)
                    END + 0.5
                ) AS SMALLINT)
            ELSE CAST(model_us_aqi AS SMALLINT)
        END AS us_aqi,
        CASE
            WHEN sensor_pm25_ugm3 IS NOT NULL THEN 'sensor_fisik'
            ELSE 'estimasi_model'
        END AS data_source_type,
        temp_c,
        apparent_temp_c,
        rain_prob_pct,
        precip_mm,
        uv_index,
        wind_kmh
    FROM joined_base
)
SELECT
    cur.city_slug,
    cur.hour_slot_utc,
    cur.local_ts,
    cur.local_date,
    cur.local_hour_int,
    cur.hour_local_label,
    cur.is_active_window,
    cur.sensor_pm25_ugm3,
    cur.model_pm25_ugm3,
    cur.pm25_ugm3,
    cur.us_aqi,
    cur.data_source_type,
    cur.temp_c,
    cur.apparent_temp_c,
    cur.rain_prob_pct,
    cur.precip_mm,
    cur.uv_index,
    cur.wind_kmh,
    prev3.apparent_temp_c AS apparent_temp_3h_ago,
    prev3.pm25_ugm3 AS pm25_3h_ago,
    {{ ref_now_sql }} AS updated_at_utc
FROM resolved_air AS cur
LEFT JOIN resolved_air AS prev3
    ON cur.city_slug = prev3.city_slug
   AND prev3.hour_slot_utc = cur.hour_slot_utc - INTERVAL '3 hours'
ORDER BY cur.city_slug ASC, cur.hour_slot_utc ASC
