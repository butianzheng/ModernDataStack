-- 自定义 schema 生成宏
-- 避免 dbt 默认的 target_schema + custom_schema 拼接行为
-- 如果模型指定了 custom_schema，直接使用该 schema 名
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
