CREATE SCHEMA IF NOT EXISTS meta;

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
