-- stg_materials: 物料标准化
SELECT
    MATERIAL_ID     AS material_id,
    MATERIAL_NAME   AS material_name,
    CAST(QUANTITY AS INTEGER) AS quantity,
    UNIT            AS unit,
    WAREHOUSE       AS warehouse,
    CAST(UPDATE_TIME AS TIMESTAMP) AS update_time
FROM {{ source('raw', 'raw_db2_materials') }}
