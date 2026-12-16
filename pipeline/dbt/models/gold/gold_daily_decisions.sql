{{ config(materialized='table') }}
{% set raw_now = var('pipeline_now_utc', '') %}
{% set ref_now_sql = "CAST('" ~ raw_now ~ "' AS TIMESTAMPTZ)" if raw_now != '' else "CURRENT_TIMESTAMP" %}

WITH horizon_modes AS (
    SELECT 'hari_ini' AS horizon_mode
    UNION ALL
    SELECT 'besok' AS horizon_mode
),
city_activity_horizons AS (
    SELECT
        c.city_slug,
        c.timezone,
        c.active_source AS data_source_type,
        (c.active_source = 'estimasi_model') AS fallback_active,
        CASE
            WHEN c.active_source = 'sensor_fisik'
                THEN 'Sensor Fisik Darat (OpenAQ) + Cuaca Open-Meteo'
            ELSE 'Estimasi Model Area (Sensor Fisik Lokal Sedang Tidak Aktif)'
        END AS badge_text,
        a.activity,
        hm.horizon_mode,
        CASE
            WHEN hm.horizon_mode = 'hari_ini'
                THEN CAST(timezone(c.timezone, {{ ref_now_sql }}) AS DATE)
            ELSE CAST(timezone(c.timezone, {{ ref_now_sql }}) AS DATE) + INTERVAL '1 day'
        END::DATE AS target_date_local,
        CASE
            WHEN hm.horizon_mode = 'hari_ini'
                THEN GREATEST(5, LEAST(CAST(EXTRACT(HOUR FROM timezone(c.timezone, {{ ref_now_sql }})) AS INTEGER), 19))
            ELSE 5
        END AS min_eval_hour
    FROM {{ ref('gold_cities') }} AS c
    CROSS JOIN {{ ref('dim_activities') }} AS a
    CROSS JOIN horizon_modes AS hm
),
horizon_hours AS (
    SELECT
        cah.city_slug,
        cah.activity,
        cah.horizon_mode,
        cah.target_date_local,
        h.hour_slot_utc,
        h.hour_local_label,
        CAST(SUBSTRING(h.hour_local_label, 1, 2) AS INTEGER) AS local_hour,
        h.comfort_score,
        h.is_safety_capped,
        h.apparent_temp_c,
        h.us_aqi,
        h.pm25_ugm3,
        h.rain_prob_pct,
        h.uv_index,
        h.wind_kmh,
        h.hour_reason_text
    FROM city_activity_horizons AS cah
    INNER JOIN {{ ref('gold_hourly_scores') }} AS h
        ON cah.city_slug = h.city_slug
       AND cah.activity = h.activity
       AND cah.target_date_local = h.local_date
    WHERE h.is_active_window = TRUE
      AND CAST(SUBSTRING(h.hour_local_label, 1, 2) AS INTEGER) >= cah.min_eval_hour
),
candidate_windows AS (
    SELECT
        h1.city_slug,
        h1.activity,
        h1.horizon_mode,
        h1.local_hour AS start_hour,
        h1.hour_local_label AS start_local,
        LPAD(CAST(h1.local_hour + 2 AS VARCHAR), 2, '0') || ':00' AS end_local,
        STRFTIME(timezone('UTC', h1.hour_slot_utc), '%Y-%m-%dT%H:%M:%SZ') AS hour_slot_utc_iso,
        CAST(FLOOR((CAST(h1.comfort_score AS DOUBLE) + CAST(h2.comfort_score AS DOUBLE)) / 2.0 + 0.5) AS SMALLINT) AS window_score,
        (h1.is_safety_capped OR h2.is_safety_capped) AS window_is_capped,
        FLOOR(((CAST(h1.apparent_temp_c AS DOUBLE) + CAST(h2.apparent_temp_c AS DOUBLE)) / 2.0) * 10.0 + 0.5) / 10.0 AS m_apparent_temp_c,
        CAST(FLOOR((CAST(h1.us_aqi AS DOUBLE) + CAST(h2.us_aqi AS DOUBLE)) / 2.0 + 0.5) AS INTEGER) AS m_us_aqi,
        FLOOR(((CAST(h1.pm25_ugm3 AS DOUBLE) + CAST(h2.pm25_ugm3 AS DOUBLE)) / 2.0) * 100.0 + 0.5) / 100.0 AS m_pm25_ugm3,
        CAST(GREATEST(h1.rain_prob_pct, h2.rain_prob_pct) AS INTEGER) AS m_rain_prob_pct,
        FLOOR(((CAST(h1.uv_index AS DOUBLE) + CAST(h2.uv_index AS DOUBLE)) / 2.0) * 10.0 + 0.5) / 10.0 AS m_uv_index,
        FLOOR(((CAST(h1.wind_kmh AS DOUBLE) + CAST(h2.wind_kmh AS DOUBLE)) / 2.0) * 10.0 + 0.5) / 10.0 AS m_wind_kmh,
        CASE
            WHEN h2.comfort_score > h1.comfort_score THEN h2.hour_reason_text
            ELSE h1.hour_reason_text
        END AS reason_text,
        'Celah paling minim risiko bila terpaksa keluar, tetap waspada ' ||
        CASE
            WHEN h1.hour_reason_text LIKE 'Hindari dulu: %' AND h2.hour_reason_text LIKE 'Hindari dulu: %' THEN
                CASE
                    WHEN h2.comfort_score > h1.comfort_score THEN SUBSTRING(h2.hour_reason_text, 15)
                    ELSE SUBSTRING(h1.hour_reason_text, 15)
                END
            WHEN h1.hour_reason_text LIKE 'Hindari dulu: %' THEN SUBSTRING(h1.hour_reason_text, 15)
            WHEN h2.hour_reason_text LIKE 'Hindari dulu: %' THEN SUBSTRING(h2.hour_reason_text, 15)
            ELSE LOWER(LEFT(h1.hour_reason_text, 1)) || SUBSTRING(h1.hour_reason_text, 2)
        END AS least_risk_reason_text
    FROM horizon_hours AS h1
    INNER JOIN horizon_hours AS h2
        ON h1.city_slug = h2.city_slug
       AND h1.activity = h2.activity
       AND h1.horizon_mode = h2.horizon_mode
       AND h2.local_hour = h1.local_hour + 1
       AND h2.hour_slot_utc = h1.hour_slot_utc + INTERVAL '1 hour'
    WHERE h1.local_hour BETWEEN 5 AND 19
),
eligible_windows AS (
    SELECT *
    FROM candidate_windows
    WHERE window_score >= 50 AND window_is_capped = FALSE
),
rank1_window AS (
    SELECT *
    FROM eligible_windows
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY city_slug, activity, horizon_mode
        ORDER BY window_score DESC, m_rain_prob_pct ASC, m_us_aqi ASC, start_local ASC
    ) = 1
),
rank2_window AS (
    SELECT e.*
    FROM eligible_windows AS e
    INNER JOIN rank1_window AS r1
        ON e.city_slug = r1.city_slug
       AND e.activity = r1.activity
       AND e.horizon_mode = r1.horizon_mode
       AND ABS(e.start_hour - r1.start_hour) >= 2
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY e.city_slug, e.activity, e.horizon_mode
        ORDER BY e.window_score DESC, e.m_rain_prob_pct ASC, e.m_us_aqi ASC, e.start_local ASC
    ) = 1
),
least_risk_candidate AS (
    SELECT *
    FROM candidate_windows
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY city_slug, activity, horizon_mode
        ORDER BY window_is_capped ASC, window_score DESC, m_rain_prob_pct ASC, m_us_aqi ASC, start_local ASC
    ) = 1
),
bad_hours AS (
    SELECT
        *,
        local_hour - CAST(ROW_NUMBER() OVER (
            PARTITION BY city_slug, activity, horizon_mode
            ORDER BY local_hour ASC
        ) AS INTEGER) AS island_grp
    FROM horizon_hours
    WHERE comfort_score < 45 OR is_safety_capped = TRUE
),
avoid_islands AS (
    SELECT
        city_slug,
        activity,
        horizon_mode,
        island_grp,
        LPAD(CAST(MIN(local_hour) AS VARCHAR), 2, '0') || ':00' AS start_local,
        LPAD(CAST(MAX(local_hour) + 1 AS VARCHAR), 2, '0') || ':00' AS end_local,
        CAST(MIN(comfort_score) AS INTEGER) AS worst_score,
        (MAX(local_hour) - MIN(local_hour) + 1) AS duration_hours,
        ARG_MIN(hour_reason_text, comfort_score * 100 + local_hour) AS reason_text
    FROM bad_hours
    GROUP BY city_slug, activity, horizon_mode, island_grp
),
top_avoid_blocks AS (
    SELECT
        city_slug,
        activity,
        horizon_mode,
        start_local,
        end_local,
        worst_score,
        reason_text,
        ROW_NUMBER() OVER (
            PARTITION BY city_slug, activity, horizon_mode
            ORDER BY worst_score ASC, duration_hours DESC, start_local ASC
        ) AS rn
    FROM avoid_islands
    QUALIFY rn <= 2
),
avoid_json_agg AS (
    SELECT
        city_slug,
        activity,
        horizon_mode,
        to_json(LIST(
            struct_pack(
                start_local := start_local,
                end_local := end_local,
                worst_score := worst_score,
                reason_text := reason_text
            )
            ORDER BY rn ASC
        )) AS avoid_windows_json
    FROM top_avoid_blocks
    GROUP BY city_slug, activity, horizon_mode
)
SELECT
    cah.city_slug,
    cah.activity,
    cah.horizon_mode,
    cah.target_date_local,
    CASE
        WHEN r1.start_local IS NULL THEN 'no_ideal_window'
        WHEN r1.window_score >= 75  THEN 'ideal'
        ELSE 'compromise'
    END AS decision_status,
    cah.data_source_type,
    cah.fallback_active,
    cah.badge_text,
    CASE
        WHEN r1.start_local IS NULL THEN CAST('[]' AS JSON)
        WHEN r2.start_local IS NOT NULL THEN to_json([
            struct_pack(
                rank := 1,
                start_local := r1.start_local,
                end_local := r1.end_local,
                hour_slot_utc := r1.hour_slot_utc_iso,
                comfort_score := CAST(r1.window_score AS INTEGER),
                reason_text := r1.reason_text,
                metrics := struct_pack(
                    apparent_temp_c := r1.m_apparent_temp_c,
                    us_aqi := r1.m_us_aqi,
                    pm25_ugm3 := r1.m_pm25_ugm3,
                    rain_prob_pct := r1.m_rain_prob_pct,
                    uv_index := r1.m_uv_index,
                    wind_kmh := r1.m_wind_kmh
                )
            ),
            struct_pack(
                rank := 2,
                start_local := r2.start_local,
                end_local := r2.end_local,
                hour_slot_utc := r2.hour_slot_utc_iso,
                comfort_score := CAST(r2.window_score AS INTEGER),
                reason_text := r2.reason_text,
                metrics := struct_pack(
                    apparent_temp_c := r2.m_apparent_temp_c,
                    us_aqi := r2.m_us_aqi,
                    pm25_ugm3 := r2.m_pm25_ugm3,
                    rain_prob_pct := r2.m_rain_prob_pct,
                    uv_index := r2.m_uv_index,
                    wind_kmh := r2.m_wind_kmh
                )
            )
        ])
        ELSE to_json([
            struct_pack(
                rank := 1,
                start_local := r1.start_local,
                end_local := r1.end_local,
                hour_slot_utc := r1.hour_slot_utc_iso,
                comfort_score := CAST(r1.window_score AS INTEGER),
                reason_text := r1.reason_text,
                metrics := struct_pack(
                    apparent_temp_c := r1.m_apparent_temp_c,
                    us_aqi := r1.m_us_aqi,
                    pm25_ugm3 := r1.m_pm25_ugm3,
                    rain_prob_pct := r1.m_rain_prob_pct,
                    uv_index := r1.m_uv_index,
                    wind_kmh := r1.m_wind_kmh
                )
            )
        ])
    END AS best_windows_json,
    CASE
        WHEN r1.start_local IS NULL AND lr.start_local IS NOT NULL THEN to_json(
            struct_pack(
                start_local := lr.start_local,
                end_local := lr.end_local,
                hour_slot_utc := lr.hour_slot_utc_iso,
                comfort_score := CAST(lr.window_score AS INTEGER),
                is_safety_capped := lr.window_is_capped,
                reason_text := lr.least_risk_reason_text,
                metrics := struct_pack(
                    apparent_temp_c := lr.m_apparent_temp_c,
                    us_aqi := lr.m_us_aqi,
                    pm25_ugm3 := lr.m_pm25_ugm3,
                    rain_prob_pct := lr.m_rain_prob_pct,
                    uv_index := lr.m_uv_index,
                    wind_kmh := lr.m_wind_kmh
                )
            )
        )
        ELSE CAST(NULL AS JSON)
    END AS least_risk_window_json,
    COALESCE(av.avoid_windows_json, CAST('[]' AS JSON)) AS avoid_windows_json,
    {{ ref_now_sql }} AS pipeline_updated_at_utc
FROM city_activity_horizons AS cah
LEFT JOIN rank1_window AS r1
    ON cah.city_slug = r1.city_slug
   AND cah.activity = r1.activity
   AND cah.horizon_mode = r1.horizon_mode
LEFT JOIN rank2_window AS r2
    ON cah.city_slug = r2.city_slug
   AND cah.activity = r2.activity
   AND cah.horizon_mode = r2.horizon_mode
LEFT JOIN least_risk_candidate AS lr
    ON cah.city_slug = lr.city_slug
   AND cah.activity = lr.activity
   AND cah.horizon_mode = lr.horizon_mode
LEFT JOIN avoid_json_agg AS av
    ON cah.city_slug = av.city_slug
   AND cah.activity = av.activity
   AND cah.horizon_mode = av.horizon_mode
ORDER BY cah.city_slug ASC, cah.activity ASC, cah.horizon_mode ASC
