{{ config(materialized='view', schema='analysis_zh') }}

-- analysis_zh_contract_tracking: mart_contract_tracking 中文便利视图
SELECT
    order_id AS "订单号(order_id)",
    customer_id AS "客户编号(customer_id)",
    order_date AS "下单日期(order_date)",
    amount AS "订单金额(amount)",
    order_status AS "汇总订单状态(order_status)",
    total_steps AS "总工序数(total_steps)",
    completed_steps AS "已完成工序数(completed_steps)",
    completion_rate AS "完成率(completion_rate)",
    earliest_start AS "最早开工时间(earliest_start)",
    latest_end AS "最晚完工时间(latest_end)",
    total_duration_hours AS "总耗时小时数(total_duration_hours)"
FROM {{ ref('mart_contract_tracking') }}
