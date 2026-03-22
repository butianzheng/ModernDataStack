-- mart_process_summary: 工序产能汇总
-- 按产线和产品汇总产能达成情况
SELECT
    line_name,
    product,
    COUNT(*) AS plan_count,
    SUM(planned_qty) AS total_planned,
    SUM(actual_qty) AS total_actual,
    ROUND(
        SUM(actual_qty) * 100.0 / NULLIF(SUM(planned_qty), 0),
        2
    ) AS overall_achievement_rate,
    MIN(plan_date) AS earliest_plan_date,
    MAX(plan_date) AS latest_plan_date,
    ROUND(AVG(achievement_rate), 2) AS avg_achievement_rate
FROM {{ ref('int_capacity_ready') }}
GROUP BY line_name, product
