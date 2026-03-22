-- DuckDB 初始化脚本
-- 创建 schema 和 ops 表

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS marts;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS hist;
CREATE SCHEMA IF NOT EXISTS meta;

-- 批次记录表
CREATE TABLE IF NOT EXISTS ops.ops_batch (
    batch_id        VARCHAR PRIMARY KEY,
    job_name        VARCHAR NOT NULL,
    started_at      TIMESTAMP NOT NULL DEFAULT current_timestamp,
    ended_at        TIMESTAMP,
    status          VARCHAR NOT NULL DEFAULT 'started',
    summary         VARCHAR
);

-- 接入日志表
CREATE TABLE IF NOT EXISTS ops.ops_ingestion_log (
    batch_id            VARCHAR NOT NULL,
    source_name         VARCHAR NOT NULL,
    raw_table           VARCHAR NOT NULL,
    load_mode           VARCHAR,
    rows_extracted      INTEGER DEFAULT 0,
    rows_loaded         INTEGER DEFAULT 0,
    schema_changed_flag BOOLEAN DEFAULT false,
    status              VARCHAR NOT NULL DEFAULT 'started',
    error_message       VARCHAR,
    created_at          TIMESTAMP NOT NULL DEFAULT current_timestamp
);

-- 导出日志表
CREATE TABLE IF NOT EXISTS ops.ops_export_log (
    batch_id        VARCHAR NOT NULL,
    export_name     VARCHAR NOT NULL,
    source_model    VARCHAR NOT NULL,
    output_file     VARCHAR,
    row_count       INTEGER DEFAULT 0,
    status          VARCHAR NOT NULL DEFAULT 'started',
    error_message   VARCHAR,
    created_at      TIMESTAMP NOT NULL DEFAULT current_timestamp
);

-- 质量检查日志表
CREATE TABLE IF NOT EXISTS ops.ops_quality_log (
    batch_id        VARCHAR NOT NULL,
    rule_name       VARCHAR NOT NULL,
    target_object   VARCHAR,
    actual_value    DOUBLE,
    threshold       DOUBLE,
    status          VARCHAR NOT NULL,
    detail          VARCHAR,
    created_at      TIMESTAMP NOT NULL DEFAULT current_timestamp
);

-- Schema 版本表
CREATE TABLE IF NOT EXISTS ops.schema_version (
    version     INTEGER PRIMARY KEY,
    name        VARCHAR NOT NULL,
    applied_at  TIMESTAMP NOT NULL DEFAULT current_timestamp
);

CREATE TABLE IF NOT EXISTS meta.meta_field_dictionary (
    domain            VARCHAR NOT NULL,
    raw_name          VARCHAR NOT NULL,
    canonical_name    VARCHAR NOT NULL,
    zh_name           VARCHAR,
    description       VARCHAR,
    required_level    VARCHAR NOT NULL,
    is_core           BOOLEAN NOT NULL,
    source_name       VARCHAR,
    stg_model         VARCHAR,
    loaded_at         TIMESTAMP NOT NULL DEFAULT current_timestamp,
    metadata_version  VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS meta.meta_coverage_summary (
    domain                    VARCHAR NOT NULL,
    is_core                   BOOLEAN NOT NULL,
    source_name               VARCHAR,
    stg_model                 VARCHAR,
    raw_table                 VARCHAR,
    field_total               INTEGER NOT NULL,
    zh_name_filled            INTEGER NOT NULL,
    description_filled        INTEGER NOT NULL,
    full_coverage_count       INTEGER NOT NULL,
    zh_name_coverage_pct      DOUBLE NOT NULL,
    description_coverage_pct  DOUBLE NOT NULL,
    full_coverage_pct         DOUBLE NOT NULL,
    loaded_at                 TIMESTAMP NOT NULL DEFAULT current_timestamp,
    metadata_version          VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS meta.meta_missing_fields (
    domain            VARCHAR NOT NULL,
    source_name       VARCHAR,
    raw_table         VARCHAR,
    column_name       VARCHAR NOT NULL,
    severity          VARCHAR NOT NULL,
    detected_at       TIMESTAMP NOT NULL DEFAULT current_timestamp,
    metadata_version  VARCHAR NOT NULL
);

INSERT INTO ops.schema_version (version, name)
SELECT 0, 'bootstrap'
WHERE NOT EXISTS (
    SELECT 1 FROM ops.schema_version
);

-- 常用运维索引
CREATE INDEX IF NOT EXISTS idx_ops_batch_started_at
    ON ops.ops_batch(started_at);
CREATE INDEX IF NOT EXISTS idx_ops_batch_status
    ON ops.ops_batch(status);
CREATE INDEX IF NOT EXISTS idx_ops_ingestion_log_batch_id
    ON ops.ops_ingestion_log(batch_id);
CREATE INDEX IF NOT EXISTS idx_ops_export_log_batch_id
    ON ops.ops_export_log(batch_id);
CREATE INDEX IF NOT EXISTS idx_ops_quality_log_batch_id
    ON ops.ops_quality_log(batch_id);
