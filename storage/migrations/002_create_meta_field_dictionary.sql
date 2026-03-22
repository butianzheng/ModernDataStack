CREATE SCHEMA IF NOT EXISTS meta;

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
