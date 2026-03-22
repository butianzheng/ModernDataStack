-- stg_process: 工序标准化
SELECT
    PROCESS_ID      AS process_id,
    ORDER_ID        AS order_id,
    STEP_NAME       AS step_name,
    CAST(START_TIME AS TIMESTAMP) AS start_time,
    CAST(END_TIME AS TIMESTAMP)   AS end_time,
    STATUS          AS status
FROM {{ source('raw', 'raw_db2_process') }}
