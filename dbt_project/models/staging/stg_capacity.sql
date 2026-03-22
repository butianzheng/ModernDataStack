-- stg_capacity: 产能计划标准化
SELECT
    PLAN_ID         AS plan_id,
    LINE_NAME       AS line_name,
    PRODUCT         AS product,
    CAST(PLANNED_QTY AS INTEGER) AS planned_qty,
    CAST(ACTUAL_QTY AS INTEGER)  AS actual_qty,
    CAST(PLAN_DATE AS DATE)      AS plan_date
FROM {{ source('raw', 'raw_file_capacity') }}
