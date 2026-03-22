-- stg_orders: 订单标准化
SELECT
    ORDER_ID        AS order_id,
    CUSTOMER_ID     AS customer_id,
    CAST(ORDER_DATE AS DATE) AS order_date,
    CAST(AMOUNT AS DOUBLE)   AS amount,
    STATUS          AS status,
    CAST(UPDATE_TIME AS TIMESTAMP) AS update_time
FROM {{ source('raw', 'raw_db2_orders') }}
