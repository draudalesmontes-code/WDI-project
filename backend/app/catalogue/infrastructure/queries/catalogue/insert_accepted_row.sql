INSERT INTO upload_rows
(batch_id, row_number, part_number, description, list_price_cents,
 stock_quantity, accepted, error_reason, duplicate_warning)
VALUES (?, ?, ?, ?, ?, ?, 1, NULL, ?);
