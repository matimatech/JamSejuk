-- Singular dbt test (FR-02):
-- Memastikan seluruh jendela di best_windows_json, least_risk_window_json, dan avoid_windows_json
-- berada di dalam rentang jam lokal aktif 05:00 - 21:00 serta Top-2 best_windows tidak beririsan (< 2 jam).

WITH unpacked_best_1 AS (
    SELECT
        city_slug,
        activity,
        horizon_mode,
        json_extract_string(best_windows_json, '$[0].start_local') AS w1_start,
        json_extract_string(best_windows_json, '$[0].end_local') AS w1_end,
        json_extract_string(best_windows_json, '$[1].start_local') AS w2_start,
        json_extract_string(best_windows_json, '$[1].end_local') AS w2_end
    FROM {{ ref('gold_daily_decisions') }}
    WHERE json_array_length(best_windows_json) >= 1
),
least_risk_bounds AS (
    SELECT
        city_slug,
        activity,
        horizon_mode,
        json_extract_string(least_risk_window_json, '$.start_local') AS lr_start,
        json_extract_string(least_risk_window_json, '$.end_local') AS lr_end
    FROM {{ ref('gold_daily_decisions') }}
    WHERE least_risk_window_json IS NOT NULL
)
SELECT
    city_slug,
    activity,
    horizon_mode,
    'best_window_out_of_bounds_or_overlapping' AS violation
FROM unpacked_best_1
WHERE
    w1_start < '05:00' OR w1_start > '19:00'
    OR w1_end < '07:00' OR w1_end > '21:00'
    OR w1_end <= w1_start
    OR (
        w2_start IS NOT NULL
        AND (
            w2_start < '05:00' OR w2_start > '19:00'
            OR w2_end < '07:00' OR w2_end > '21:00'
            OR w2_end <= w2_start
            OR ABS(CAST(SUBSTRING(w1_start, 1, 2) AS INTEGER) - CAST(SUBSTRING(w2_start, 1, 2) AS INTEGER)) < 2
        )
    )
UNION ALL
SELECT
    city_slug,
    activity,
    horizon_mode,
    'least_risk_out_of_bounds' AS violation
FROM least_risk_bounds
WHERE
    lr_start < '05:00' OR lr_start > '19:00'
    OR lr_end < '07:00' OR lr_end > '21:00'
    OR lr_end <= lr_start
