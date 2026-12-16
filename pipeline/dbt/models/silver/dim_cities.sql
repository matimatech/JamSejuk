{{ config(materialized='table') }}

SELECT
    CAST(city_slug AS VARCHAR) AS city_slug,
    CAST(city_name AS VARCHAR) AS city_name,
    CAST(province AS VARCHAR) AS province,
    CAST(latitude AS DOUBLE) AS latitude,
    CAST(longitude AS DOUBLE) AS longitude,
    CAST(timezone AS VARCHAR) AS timezone,
    CAST(tz_label AS VARCHAR) AS tz_label,
    CAST(search_radius_km AS DOUBLE) AS search_radius_km,
    CAST(display_order AS INTEGER) AS display_order,
    CASE tz_label
        WHEN 'WIB'  THEN 7
        WHEN 'WITA' THEN 8
        WHEN 'WIT'  THEN 9
        ELSE 7
    END AS utc_offset_hours
FROM {{ ref('cities_v1') }}
ORDER BY display_order ASC
