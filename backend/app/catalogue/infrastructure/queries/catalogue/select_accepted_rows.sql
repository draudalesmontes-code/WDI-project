SELECT row_number, part_number, description, list_price_cents, stock_quantity
FROM upload_rows WHERE batch_id = ? AND accepted = 1 ORDER BY row_number;
