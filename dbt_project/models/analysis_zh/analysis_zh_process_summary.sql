{{ config(materialized='view', schema='analysis_zh') }}

-- analysis_zh_process_summary: mart_process_summary 中文便利视图
SELECT
    line_name AS "产线(line_name)",
    product AS "产品(product)",
    plan_count AS "计划条数(plan_count)",
    total_planned AS "计划总量(total_planned)",
    total_actual AS "实际总量(total_actual)",
    overall_achievement_rate AS "总体达成率(overall_achievement_rate)",
    earliest_plan_date AS "最早计划日期(earliest_plan_date)",
    latest_plan_date AS "最晚计划日期(latest_plan_date)",
    avg_achievement_rate AS "平均达成率(avg_achievement_rate)"
FROM {{ ref('mart_process_summary') }}
