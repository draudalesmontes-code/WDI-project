INSERT INTO catalogue_parts(snapshot_id, part_number, description, list_price_cents, stock_quantity)
SELECT ?, part_number, description, list_price_cents, stock_quantity
FROM catalogue_parts WHERE snapshot_id = ?;
