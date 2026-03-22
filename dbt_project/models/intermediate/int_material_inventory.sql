-- int_material_inventory: 物料库存聚合
-- 按仓库和物料汇总库存
SELECT
    warehouse,
    material_name,
    unit,
    COUNT(*) AS sku_count,
    SUM(quantity) AS total_quantity,
    AVG(quantity) AS avg_quantity,
    MAX(update_time) AS last_update_time
FROM {{ ref('stg_materials') }}
GROUP BY warehouse, material_name, unit
