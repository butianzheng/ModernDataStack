-- int_capacity_ready: 产能达成率
SELECT
    line_name,
    product,
    plan_date,
    planned_qty,
    actual_qty,
    CASE
        WHEN planned_qty > 0
        THEN ROUND(actual_qty * 100.0 / planned_qty, 2)
        ELSE 0
    END AS achievement_rate
FROM {{ ref('stg_capacity') }}
