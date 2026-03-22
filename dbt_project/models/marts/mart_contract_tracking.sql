-- mart_contract_tracking: 合同跟踪主题表
-- 按订单维度汇总工序进度和物料情况
SELECT
    cp.order_id,
    cp.customer_id,
    cp.order_date,
    cp.amount,
    cp.order_status,
    COUNT(DISTINCT cp.process_id) AS total_steps,
    SUM(CASE WHEN cp.process_status = 'DONE' THEN 1 ELSE 0 END) AS completed_steps,
    ROUND(
        SUM(CASE WHEN cp.process_status = 'DONE' THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(DISTINCT cp.process_id), 0),
        2
    ) AS completion_rate,
    MIN(cp.start_time) AS earliest_start,
    MAX(cp.end_time) AS latest_end,
    ROUND(SUM(cp.duration_hours), 2) AS total_duration_hours
FROM {{ ref('int_contract_process') }} cp
GROUP BY
    cp.order_id,
    cp.customer_id,
    cp.order_date,
    cp.amount,
    cp.order_status
