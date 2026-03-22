-- int_contract_process: 订单工序关联
-- JOIN stg_orders + stg_process，计算订单维度的工序进度
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.amount,
    o.status AS order_status,
    p.process_id,
    p.step_name,
    p.start_time,
    p.end_time,
    p.status AS process_status,
    CASE
        WHEN p.end_time IS NOT NULL AND p.start_time IS NOT NULL
        THEN EXTRACT(EPOCH FROM (p.end_time - p.start_time)) / 3600.0
        ELSE NULL
    END AS duration_hours
FROM {{ ref('stg_orders') }} o
LEFT JOIN {{ ref('stg_process') }} p ON o.order_id = p.order_id
