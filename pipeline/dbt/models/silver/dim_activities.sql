{{ config(materialized='table') }}

SELECT
    CAST(activity AS VARCHAR) AS activity,
    CAST(activity_label AS VARCHAR) AS activity_label,
    CAST(w_air AS DOUBLE) AS w_air,
    CAST(w_temp AS DOUBLE) AS w_temp,
    CAST(w_rain AS DOUBLE) AS w_rain,
    CAST(w_uv AS DOUBLE) AS w_uv,
    CAST(w_wind AS DOUBLE) AS w_wind,
    CAST(cap_rain_prob_pct AS SMALLINT) AS cap_rain_prob_pct,
    CAST(cap_rain_max_score AS SMALLINT) AS cap_rain_max_score,
    CAST(cap_us_aqi AS SMALLINT) AS cap_us_aqi,
    CAST(cap_aqi_max_score AS SMALLINT) AS cap_aqi_max_score,
    CAST(cap_wind_kmh AS DOUBLE) AS cap_wind_kmh,
    CAST(cap_wind_max_score AS SMALLINT) AS cap_wind_max_score
FROM {{ ref('activities_v1') }}
