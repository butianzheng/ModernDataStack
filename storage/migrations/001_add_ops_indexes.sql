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
