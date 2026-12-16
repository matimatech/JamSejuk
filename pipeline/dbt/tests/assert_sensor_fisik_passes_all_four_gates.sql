-- Singular dbt test (NFR-04 & EC-02):
-- Memastikan klaim sensor_fisik di gold_cities dan dim_sensors hanya terjadi jika keempat gerbang mutu lulus.

WITH healthy_per_city AS (
    SELECT
        city_slug,
        COUNT(*) AS healthy_cnt
    FROM {{ ref('dim_sensors') }}
    WHERE is_healthy_sensor = TRUE
    GROUP BY city_slug
),
city_violations AS (
    SELECT
        g.city_slug,
        'city_source_mismatch' AS violation_type
    FROM {{ ref('gold_cities') }} AS g
    LEFT JOIN healthy_per_city AS h
        ON g.city_slug = h.city_slug
    WHERE
        (g.active_source = 'sensor_fisik' AND COALESCE(h.healthy_cnt, 0) = 0)
        OR (g.active_source = 'estimasi_model' AND g.active_station_count != 0)
        OR (g.active_station_count != COALESCE(h.healthy_cnt, 0))
),
sensor_gate_violations AS (
    SELECT
        city_slug,
        'sensor_gate_inconsistent' AS violation_type
    FROM {{ ref('dim_sensors') }}
    WHERE
        is_healthy_sensor = TRUE
        AND NOT (
            pass_gate_freshness
            AND pass_gate_range
            AND pass_gate_unfrozen
            AND pass_gate_radius
        )
)
SELECT * FROM city_violations
UNION ALL
SELECT * FROM sensor_gate_violations
