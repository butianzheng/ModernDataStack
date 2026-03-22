{% snapshot snap_orders %}

{{
    config(
        target_schema='raw',
        unique_key='ORDER_ID',
        strategy='timestamp',
        updated_at='updated_at',
    )
}}

SELECT *, CAST(UPDATE_TIME AS TIMESTAMP) AS updated_at
FROM raw.raw_db2_orders

{% endsnapshot %}
