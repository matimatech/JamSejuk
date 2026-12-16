-- Singular dbt test (EC-01):
-- Memastikan baris no_ideal_window selalu memiliki best_windows_json = [] dan least_risk_window_json IS NOT NULL,
-- serta baris ideal/compromise selalu memiliki 1..2 best_windows dan least_risk_window_json IS NULL.

SELECT
    city_slug,
    activity,
    horizon_mode,
    decision_status,
    best_windows_json,
    least_risk_window_json
FROM {{ ref('gold_daily_decisions') }}
WHERE
    (
        decision_status = 'no_ideal_window'
        AND (
            json_array_length(best_windows_json) != 0
            OR least_risk_window_json IS NULL
        )
    )
    OR (
        decision_status IN ('ideal', 'compromise')
        AND (
            json_array_length(best_windows_json) NOT BETWEEN 1 AND 2
            OR least_risk_window_json IS NOT NULL
        )
    )
