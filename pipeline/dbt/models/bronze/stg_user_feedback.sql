{{ config(materialized='view') }}

WITH raw_feedback AS (
    SELECT
        CAST(feedback_id AS VARCHAR) AS feedback_id,
        CAST(city_slug AS VARCHAR) AS city_slug,
        CAST(activity AS VARCHAR) AS activity,
        CAST(hour_slot_utc AS TIMESTAMPTZ) AS hour_slot_utc,
        CAST(is_comfortable AS BOOLEAN) AS is_comfortable,
        CAST(displayed_score AS SMALLINT) AS displayed_score,
        CAST(data_source_type AS VARCHAR) AS data_source_type,
        CAST(anon_client_id AS VARCHAR) AS anon_client_id,
        CAST(created_at_utc AS TIMESTAMPTZ) AS created_at_utc
    FROM read_parquet(
        '{{ var("bronze_base_path", "../data/bronze") }}/user_feedback/**/*.parquet',
        hive_partitioning=true,
        union_by_name=true
    )
)
SELECT
    feedback_id,
    city_slug,
    activity,
    hour_slot_utc,
    is_comfortable,
    displayed_score,
    data_source_type,
    anon_client_id,
    created_at_utc
FROM raw_feedback
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY feedback_id
    ORDER BY created_at_utc DESC
) = 1
