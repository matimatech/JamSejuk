-- Singular dbt test (Matriks Bagian 5.3 DATA_ENGINEERING_SPEC.md):
-- Memvalidasi jumlah baris eksak, keunikan kunci komposit, jumlah bobot = 1.0, dan batas rentang nilai fisik.

WITH checks AS (
    -- 1. dim_cities wajib tepat 9 baris
    SELECT 'dim_cities_count_not_9' AS failed_check
    WHERE (SELECT COUNT(*) FROM {{ ref('dim_cities') }}) != 9

    UNION ALL
    -- 2. dim_activities wajib tepat 3 baris dan jumlah bobot = 1.0
    SELECT 'dim_activities_count_not_3' AS failed_check
    WHERE (SELECT COUNT(*) FROM {{ ref('dim_activities') }}) != 3

    UNION ALL
    SELECT 'dim_activities_weights_not_1' AS failed_check
    FROM {{ ref('dim_activities') }}
    WHERE ABS((w_air + w_temp + w_rain + w_uv + w_wind) - 1.0) >= 0.0001

    UNION ALL
    -- 3. fact_city_hourly_env keunikan komposit & rentang fisik
    SELECT 'fact_env_duplicate_pk' AS failed_check
    FROM (
        SELECT city_slug, hour_slot_utc
        FROM {{ ref('fact_city_hourly_env') }}
        GROUP BY city_slug, hour_slot_utc
        HAVING COUNT(*) > 1
    )

    UNION ALL
    SELECT 'fact_env_out_of_range' AS failed_check
    FROM {{ ref('fact_city_hourly_env') }}
    WHERE pm25_ugm3 < 0
       OR us_aqi NOT BETWEEN 0 AND 500
       OR rain_prob_pct NOT BETWEEN 0 AND 100
       OR apparent_temp_c NOT BETWEEN 0.0 AND 60.0

    UNION ALL
    -- 4. gold_cities wajib tepat 9 baris
    SELECT 'gold_cities_count_not_9' AS failed_check
    WHERE (SELECT COUNT(*) FROM {{ ref('gold_cities') }}) != 9

    UNION ALL
    -- 5. gold_hourly_scores keunikan komposit, skor 0..100, panjang label & kalimat alasan
    SELECT 'gold_hourly_duplicate_pk' AS failed_check
    FROM (
        SELECT city_slug, activity, hour_slot_utc
        FROM {{ ref('gold_hourly_scores') }}
        GROUP BY city_slug, activity, hour_slot_utc
        HAVING COUNT(*) > 1
    )

    UNION ALL
    SELECT 'gold_hourly_invalid_bounds' AS failed_check
    FROM {{ ref('gold_hourly_scores') }}
    WHERE comfort_score NOT BETWEEN 0 AND 100
       OR LENGTH(hour_local_label) != 5
       OR LENGTH(hour_reason_text) NOT BETWEEN 10 AND 180

    UNION ALL
    -- 6. gold_daily_decisions wajib tepat 54 baris & kunci komposit unik
    SELECT 'gold_decisions_count_not_54' AS failed_check
    WHERE (SELECT COUNT(*) FROM {{ ref('gold_daily_decisions') }}) != 54

    UNION ALL
    SELECT 'gold_decisions_duplicate_pk' AS failed_check
    FROM (
        SELECT city_slug, activity, horizon_mode
        FROM {{ ref('gold_daily_decisions') }}
        GROUP BY city_slug, activity, horizon_mode
        HAVING COUNT(*) > 1
    )
)
SELECT * FROM checks
