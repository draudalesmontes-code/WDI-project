SELECT parent_snapshot_id FROM catalogue_snapshots WHERE id = (
    SELECT CAST(value AS INTEGER) FROM app_state WHERE key = 'active_snapshot_id'
);
