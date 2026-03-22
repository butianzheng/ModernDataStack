{% snapshot snap_materials %}

{{
    config(
        target_schema='raw',
        unique_key='MATERIAL_ID',
        strategy='timestamp',
        updated_at='updated_at',
    )
}}

SELECT *, CAST(UPDATE_TIME AS TIMESTAMP) AS updated_at
FROM raw.raw_db2_materials

{% endsnapshot %}
