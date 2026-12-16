{{ config(materialized='table') }}
{% set raw_now = var('pipeline_now_utc', '') %}
{% set ref_now_sql = "CAST('" ~ raw_now ~ "' AS TIMESTAMPTZ)" if raw_now != '' else "CURRENT_TIMESTAMP" %}

WITH sensor_window AS (
    SELECT
        s.city_slug,
        s.location_id,
        s.sensor_id,
        s.station_name,
        s.provider_name,
        s.station_lat,
        s.station_lon,
        -- Jarak Haversine (km) terhadap titik pusat kota di dim_cities
        2.0 * 6371.0 * ASIN(SQRT(
            LEAST(1.0, GREATEST(0.0,
                POWER(SIN(RADIANS(s.station_lat - c.latitude) / 2.0), 2) +
                COS(RADIANS(c.latitude)) * COS(RADIANS(s.station_lat)) *
                POWER(SIN(RADIANS(s.station_lon - c.longitude) / 2.0), 2)
            ))
        )) AS distance_km,
        s.hour_slot_utc,
        s.measured_at_utc,
        s.raw_pm25_ugm3,
        CAST(COUNT(s.raw_pm25_ugm3) OVER w6 AS INTEGER) AS rolling_6h_obs_count,
        STDDEV_SAMP(s.raw_pm25_ugm3) OVER w6 AS rolling_6h_stddev,
        ROW_NUMBER() OVER (
            PARTITION BY s.city_slug, s.sensor_id
            ORDER BY s.measured_at_utc DESC, s.hour_slot_utc DESC
        ) AS rn_latest
    FROM {{ ref('stg_openaq_sensors') }} AS s
    INNER JOIN {{ ref('dim_cities') }} AS c
        ON s.city_slug = c.city_slug
    WHERE s.hour_slot_utc >= {{ ref_now_sql }} - INTERVAL '6 hours'
    WINDOW w6 AS (
        PARTITION BY s.city_slug, s.sensor_id
        ORDER BY s.hour_slot_utc
        RANGE BETWEEN INTERVAL '5 hours' PRECEDING AND CURRENT ROW
    )
)
SELECT
    city_slug,
    location_id,
    sensor_id,
    station_name,
    provider_name,
    FLOOR(distance_km * 100.0 + 0.5) / 100.0 AS distance_km,
    measured_at_utc AS latest_measured_at_utc,
    raw_pm25_ugm3 AS latest_pm25_ugm3,
    rolling_6h_obs_count,
    COALESCE(rolling_6h_stddev, 0.0) AS rolling_6h_stddev,

    -- GERBANG 1: Kesegaran bacaan <= 3 jam dari waktu jalannya pipa
    (measured_at_utc >= {{ ref_now_sql }} - INTERVAL '3 hours') AS pass_gate_freshness,

    -- GERBANG 2: Rentang fisik PM2.5 masuk akal (0.5 s.d. 900.0 ug/m3)
    (raw_pm25_ugm3 IS NOT NULL AND raw_pm25_ugm3 BETWEEN 0.5 AND 900.0) AS pass_gate_range,

    -- GERBANG 3: Anti-Frozen Sensor (minimal 2 bacaan dalam 6 jam dengan simpangan baku > 0)
    (rolling_6h_obs_count >= 2 AND COALESCE(rolling_6h_stddev, 0.0) > 0.0) AS pass_gate_unfrozen,

    -- GERBANG 4: Radius stasiun <= 25.0 km dari pusat kota
    (distance_km <= 25.0) AS pass_gate_radius,

    -- KEPUTUSAN GABUNGAN 4 GERBANG
    (
        (measured_at_utc >= {{ ref_now_sql }} - INTERVAL '3 hours')
        AND (raw_pm25_ugm3 IS NOT NULL AND raw_pm25_ugm3 BETWEEN 0.5 AND 900.0)
        AND (rolling_6h_obs_count >= 2 AND COALESCE(rolling_6h_stddev, 0.0) > 0.0)
        AND (distance_km <= 25.0)
    ) AS is_healthy_sensor
FROM sensor_window
WHERE rn_latest = 1
