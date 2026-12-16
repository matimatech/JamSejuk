{{ config(materialized='table') }}
{% set raw_now = var('pipeline_now_utc', '') %}
{% set ref_now_sql = "CAST('" ~ raw_now ~ "' AS TIMESTAMPTZ)" if raw_now != '' else "CURRENT_TIMESTAMP" %}

WITH env_cross_activities AS (
    SELECT
        e.city_slug,
        a.activity,
        a.w_air,
        a.w_temp,
        a.w_rain,
        a.w_uv,
        a.w_wind,
        e.hour_slot_utc,
        e.hour_local_label,
        e.local_date,
        e.local_hour_int AS local_hour,
        e.is_active_window,
        e.data_source_type,
        e.apparent_temp_c,
        e.temp_c,
        e.us_aqi,
        e.pm25_ugm3,
        e.rain_prob_pct,
        e.precip_mm,
        e.uv_index,
        e.wind_kmh,
        CAST(e.apparent_temp_c AS DOUBLE) AS app_temp_d,
        CAST(e.us_aqi AS DOUBLE) AS us_aqi_d,
        CAST(e.pm25_ugm3 AS DOUBLE) AS pm25_d,
        CAST(e.rain_prob_pct AS DOUBLE) AS rain_prob_d,
        CAST(e.precip_mm AS DOUBLE) AS precip_d,
        CAST(e.uv_index AS DOUBLE) AS uv_d,
        CAST(e.wind_kmh AS DOUBLE) AS wind_d,
        CAST(e.apparent_temp_3h_ago AS DOUBLE) AS temp_lag3_d,
        CAST(e.pm25_3h_ago AS DOUBLE) AS pm25_lag3_d
    FROM {{ ref('fact_city_hourly_env') }} AS e
    CROSS JOIN {{ ref('dim_activities') }} AS a
    WHERE e.hour_slot_utc BETWEEN {{ ref_now_sql }} - INTERVAL '24 hours'
                              AND {{ ref_now_sql }} + INTERVAL '48 hours'
),
scored_base AS (
    SELECT
        *,
        CASE
            WHEN local_hour BETWEEN 5 AND 10  THEN 'pagi'
            WHEN local_hour BETWEEN 11 AND 14 THEN 'siang'
            WHEN local_hour BETWEEN 15 AND 18 THEN 'sore'
            ELSE 'malam'
        END AS time_tag,
        (
            pm25_lag3_d IS NOT NULL
            AND pm25_lag3_d >= 15.0
            AND ((pm25_lag3_d - pm25_d) / pm25_lag3_d) >= 0.15
        ) AS air_improving_3h,
        (
            temp_lag3_d IS NOT NULL
            AND temp_lag3_d >= 28.0
            AND ((temp_lag3_d - app_temp_d) / temp_lag3_d) >= 0.15
        ) AS temp_cooling_3h,

        -- 1. Sub-skor Kualitas Udara (2 desimal, FLOOR(x*100 + 0.5)/100)
        FLOOR((
            CASE
                WHEN us_aqi_d <= 50.0  THEN 100.0
                WHEN us_aqi_d <= 100.0 THEN 100.0 - 0.8 * (us_aqi_d - 50.0)
                WHEN us_aqi_d <= 150.0 THEN 60.0 - 0.7 * (us_aqi_d - 100.0)
                WHEN us_aqi_d <  200.0 THEN 25.0 - 0.5 * (us_aqi_d - 150.0)
                ELSE 0.0
            END
        ) * 100.0 + 0.5) / 100.0 AS s_air,

        -- 2. Sub-skor Suhu Terasa
        FLOOR((
            CASE
                WHEN app_temp_d BETWEEN 22.0 AND 27.0 THEN 100.0
                WHEN app_temp_d > 27.0 AND app_temp_d < 38.0 THEN 100.0 * (38.0 - app_temp_d) / 11.0
                WHEN app_temp_d >= 38.0 THEN 0.0
                WHEN app_temp_d >= 14.0 AND app_temp_d < 22.0 THEN 100.0 - 5.0 * (22.0 - app_temp_d)
                ELSE GREATEST(0.0, 60.0 - 7.5 * (14.0 - app_temp_d))
            END
        ) * 100.0 + 0.5) / 100.0 AS s_temp,

        -- 3. Sub-skor Peluang & Curah Hujan
        FLOOR((
            CASE
                WHEN precip_d > 2.0 OR rain_prob_d >= 85.0 THEN 0.0
                WHEN rain_prob_d <= 15.0 THEN 100.0
                ELSE 100.0 * (85.0 - rain_prob_d) / 70.0
            END
        ) * 100.0 + 0.5) / 100.0 AS s_rain,

        -- 4. Sub-skor Indeks UV
        FLOOR((
            CASE
                WHEN uv_d <= 2.0 THEN 100.0
                WHEN uv_d <= 5.0 THEN 100.0 - (20.0 / 3.0) * (uv_d - 2.0)
                WHEN uv_d <= 7.0 THEN 80.0 - 15.0 * (uv_d - 5.0)
                WHEN uv_d <= 8.0 THEN 50.0 - 25.0 * (uv_d - 7.0)
                WHEN uv_d < 11.0 THEN 25.0 * (11.0 - uv_d) / 3.0
                ELSE 0.0
            END
        ) * 100.0 + 0.5) / 100.0 AS s_uv,

        -- 5. Sub-skor Kecepatan Angin
        FLOOR((
            CASE
                WHEN wind_d < 5.0   THEN GREATEST(0.0, 85.0 + 3.0 * wind_d)
                WHEN wind_d <= 18.0 THEN 100.0
                WHEN wind_d < 40.0  THEN 100.0 * (40.0 - wind_d) / 22.0
                ELSE 0.0
            END
        ) * 100.0 + 0.5) / 100.0 AS s_wind,

        -- Pemicu Safety Cap
        (activity IN ('olahraga_lari', 'santai_keluarga') AND us_aqi >= 155) AS aqi_cap,
        (rain_prob_pct >= 70 OR precip_d > 2.0) AS rain_cap,
        (activity = 'komuter_motor' AND wind_d >= 35.0) AS wind_cap
    FROM env_cross_activities
),
scored_with_totals AS (
    SELECT
        *,
        FLOOR((w_air * s_air + w_temp * s_temp + w_rain * s_rain + w_uv * s_uv + w_wind * s_wind) * 100.0 + 0.5) / 100.0 AS base_score,
        (aqi_cap OR rain_cap OR wind_cap) AS is_safety_capped,
        CASE
            WHEN aqi_cap AND rain_cap  THEN 'aqi_and_rain'
            WHEN aqi_cap               THEN 'aqi_unhealthy'
            WHEN rain_cap AND wind_cap THEN 'rain_and_wind'
            WHEN rain_cap              THEN 'rain_high'
            WHEN wind_cap              THEN 'wind_strong'
            ELSE NULL
        END AS safety_cap_reason,
        CAST(FLOOR(LEAST(
            FLOOR((w_air * s_air + w_temp * s_temp + w_rain * s_rain + w_uv * s_uv + w_wind * s_wind) * 100.0 + 0.5) / 100.0,
            CASE
                WHEN aqi_cap              THEN 30.0
                WHEN rain_cap OR wind_cap THEN 35.0
                ELSE 100.0
            END
        ) + 0.5) AS SMALLINT) AS comfort_score
    FROM scored_base
),
factors_unpivoted AS (
    SELECT
        city_slug, activity, hour_slot_utc,
        1 AS factor_order, 'air' AS factor_code,
        s_air AS sub_score, w_air AS weight, aqi_cap AS is_cap_trigger,
        ROUND(w_air * s_air, 6) AS pos_contrib,
        ROUND(w_air * (100.0 - s_air), 6) AS neg_penalty,
        CASE WHEN air_improving_3h THEN 'polusi ' || time_tag || ' menurun' ELSE 'udara ' || time_tag || ' bersih' END AS pos_phrase,
        'udara agak berkabut polusi' AS caution_phrase,
        'polusi udara pekat' AS blocker_phrase
    FROM scored_with_totals
    UNION ALL
    SELECT
        city_slug, activity, hour_slot_utc,
        2 AS factor_order, 'temp' AS factor_code,
        s_temp AS sub_score, w_temp AS weight, FALSE AS is_cap_trigger,
        ROUND(w_temp * s_temp, 6) AS pos_contrib,
        ROUND(w_temp * (100.0 - s_temp), 6) AS neg_penalty,
        CASE WHEN temp_cooling_3h THEN 'suhu mulai teduh' ELSE 'suhu terasa sejuk' END AS pos_phrase,
        'udara terasa agak gerah' AS caution_phrase,
        'suhu terasa menyengat' AS blocker_phrase
    FROM scored_with_totals
    UNION ALL
    SELECT
        city_slug, activity, hour_slot_utc,
        3 AS factor_order, 'rain' AS factor_code,
        s_rain AS sub_score, w_rain AS weight, rain_cap AS is_cap_trigger,
        ROUND(w_rain * s_rain, 6) AS pos_contrib,
        ROUND(w_rain * (100.0 - s_rain), 6) AS neg_penalty,
        'cuaca cerah minim hujan' AS pos_phrase,
        'ada potensi gerimis' AS caution_phrase,
        'peluang hujan tinggi' AS blocker_phrase
    FROM scored_with_totals
    UNION ALL
    SELECT
        city_slug, activity, hour_slot_utc,
        4 AS factor_order, 'uv' AS factor_code,
        s_uv AS sub_score, w_uv AS weight, FALSE AS is_cap_trigger,
        ROUND(w_uv * s_uv, 6) AS pos_contrib,
        ROUND(w_uv * (100.0 - s_uv), 6) AS neg_penalty,
        'sinar UV masih ramah' AS pos_phrase,
        'terik UV mulai naik' AS caution_phrase,
        'paparan UV sangat terik' AS blocker_phrase
    FROM scored_with_totals
    UNION ALL
    SELECT
        city_slug, activity, hour_slot_utc,
        5 AS factor_order, 'wind' AS factor_code,
        s_wind AS sub_score, w_wind AS weight, wind_cap AS is_cap_trigger,
        ROUND(w_wind * s_wind, 6) AS pos_contrib,
        ROUND(w_wind * (100.0 - s_wind), 6) AS neg_penalty,
        'angin bertiup nyaman' AS pos_phrase,
        'angin cukup kencang' AS caution_phrase,
        'angin jalanan kencang' AS blocker_phrase
    FROM scored_with_totals
),
-- Cabang 1 (Hindari): kandidat pemicu cap atau sub_score < 55
blocker_eligible AS (
    SELECT
        *,
        COUNT(CASE WHEN is_cap_trigger OR sub_score < 55.0 THEN 1 END)
            OVER (PARTITION BY city_slug, activity, hour_slot_utc) AS eligible_blocker_cnt
    FROM factors_unpivoted
),
blocker_ranked AS (
    SELECT
        city_slug, activity, hour_slot_utc, blocker_phrase,
        ROW_NUMBER() OVER (
            PARTITION BY city_slug, activity, hour_slot_utc
            ORDER BY
                (CASE WHEN is_cap_trigger THEN 1 ELSE 0 END) DESC,
                neg_penalty DESC,
                factor_order ASC
        ) AS rn_blocker
    FROM blocker_eligible
    WHERE (eligible_blocker_cnt > 0 AND (is_cap_trigger OR sub_score < 55.0))
       OR (eligible_blocker_cnt = 0)
),
blocker_top2 AS (
    SELECT
        city_slug, activity, hour_slot_utc,
        MAX(CASE WHEN rn_blocker = 1 THEN blocker_phrase END) AS b1,
        MAX(CASE WHEN rn_blocker = 2 AND cnt >= 2 THEN blocker_phrase END) AS b2
    FROM (
        SELECT
            *,
            COUNT(*) OVER (PARTITION BY city_slug, activity, hour_slot_utc) AS cnt
        FROM blocker_ranked
    ) AS br
    GROUP BY city_slug, activity, hour_slot_utc
),
-- Cabang 2 (Ideal): sub_score >= 75 urut pos_contrib DESC
ideal_ranked AS (
    SELECT
        city_slug, activity, hour_slot_utc, pos_phrase,
        ROW_NUMBER() OVER (
            PARTITION BY city_slug, activity, hour_slot_utc
            ORDER BY pos_contrib DESC, factor_order ASC
        ) AS rn_ideal
    FROM factors_unpivoted
    WHERE sub_score >= 75.0
),
ideal_top2 AS (
    SELECT
        city_slug, activity, hour_slot_utc,
        MAX(CASE WHEN rn_ideal = 1 THEN pos_phrase END) AS p1,
        MAX(CASE WHEN rn_ideal = 2 THEN pos_phrase END) AS p2
    FROM ideal_ranked
    GROUP BY city_slug, activity, hour_slot_utc
),
-- Cabang 3 (Kompromi): 1 positif terbaik & 1 waspada terberat (f != p_best)
comp_pos_best AS (
    SELECT
        city_slug, activity, hour_slot_utc, factor_code AS best_pos_code, pos_phrase AS p_best
    FROM factors_unpivoted
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY city_slug, activity, hour_slot_utc
        ORDER BY
            (CASE WHEN sub_score >= 75.0 THEN 1 ELSE 0 END) DESC,
            pos_contrib DESC,
            factor_order ASC
    ) = 1
),
comp_caution_worst AS (
    SELECT
        f.city_slug, f.activity, f.hour_slot_utc, f.caution_phrase AS c_worst
    FROM factors_unpivoted AS f
    INNER JOIN comp_pos_best AS pb
        ON f.city_slug = pb.city_slug
       AND f.activity = pb.activity
       AND f.hour_slot_utc = pb.hour_slot_utc
       AND f.factor_code != pb.best_pos_code
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY f.city_slug, f.activity, f.hour_slot_utc
        ORDER BY
            (CASE WHEN f.sub_score < 75.0 THEN 1 ELSE 0 END) DESC,
            (CASE WHEN f.sub_score < 75.0 THEN f.neg_penalty ELSE -f.sub_score END) DESC,
            f.factor_order ASC
    ) = 1
)
SELECT
    s.city_slug,
    s.activity,
    s.hour_slot_utc,
    s.hour_local_label,
    s.local_date,
    s.is_active_window,
    s.comfort_score,
    s.is_safety_capped,
    s.safety_cap_reason,
    s.data_source_type,
    s.apparent_temp_c,
    s.temp_c,
    s.us_aqi,
    s.pm25_ugm3,
    s.rain_prob_pct,
    s.precip_mm,
    s.uv_index,
    s.wind_kmh,
    CAST(
        CASE
            WHEN s.is_safety_capped OR s.comfort_score < 50 THEN
                CASE
                    WHEN bt.b2 IS NOT NULL AND bt.eligible_more
                        THEN 'Hindari dulu: ' || bt.b1 || ' & ' || bt.b2 || '.'
                    ELSE 'Hindari dulu: ' || bt.b1 || '.'
                END
            WHEN s.comfort_score >= 75 THEN
                CASE
                    WHEN it.p2 IS NOT NULL
                        THEN UPPER(LEFT(it.p1, 1)) || SUBSTRING(it.p1, 2) || ' & ' || it.p2 || '.'
                    ELSE UPPER(LEFT(it.p1, 1)) || SUBSTRING(it.p1, 2) || '.'
                END
            ELSE
                UPPER(LEFT(cp.p_best, 1)) || SUBSTRING(cp.p_best, 2) || ', namun ' || cc.c_worst || '.'
        END
        AS VARCHAR(180)
    ) AS hour_reason_text,
    {{ ref_now_sql }} AS updated_at_utc
FROM scored_with_totals AS s
LEFT JOIN (
    SELECT
        bt_raw.city_slug,
        bt_raw.activity,
        bt_raw.hour_slot_utc,
        bt_raw.b1,
        bt_raw.b2,
        (be_cnt.cnt > 0) AS eligible_more
    FROM blocker_top2 AS bt_raw
    LEFT JOIN (
        SELECT city_slug, activity, hour_slot_utc, MAX(eligible_blocker_cnt) AS cnt
        FROM blocker_eligible
        GROUP BY city_slug, activity, hour_slot_utc
    ) AS be_cnt
        ON bt_raw.city_slug = be_cnt.city_slug
       AND bt_raw.activity = be_cnt.activity
       AND bt_raw.hour_slot_utc = be_cnt.hour_slot_utc
) AS bt
    ON s.city_slug = bt.city_slug AND s.activity = bt.activity AND s.hour_slot_utc = bt.hour_slot_utc
LEFT JOIN ideal_top2 AS it
    ON s.city_slug = it.city_slug AND s.activity = it.activity AND s.hour_slot_utc = it.hour_slot_utc
LEFT JOIN comp_pos_best AS cp
    ON s.city_slug = cp.city_slug AND s.activity = cp.activity AND s.hour_slot_utc = cp.hour_slot_utc
LEFT JOIN comp_caution_worst AS cc
    ON s.city_slug = cc.city_slug AND s.activity = cc.activity AND s.hour_slot_utc = cc.hour_slot_utc
ORDER BY s.city_slug ASC, s.activity ASC, s.hour_slot_utc ASC
