-- Initial catalogue, identity, session and upload schema.

CREATE TABLE IF NOT EXISTS customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  price_level TEXT NOT NULL CHECK (price_level IN ('BRONZE','SILVER','GOLD'))
);

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('STAFF','CUSTOMER')),
  customer_id INTEGER UNIQUE REFERENCES customers(id),
  CHECK ((role = 'CUSTOMER' AND customer_id IS NOT NULL) OR
         (role = 'STAFF' AND customer_id IS NULL))
);

CREATE TABLE IF NOT EXISTS sessions (
  id_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS catalogue_snapshots (
  id INTEGER PRIMARY KEY,
  parent_snapshot_id INTEGER REFERENCES catalogue_snapshots(id),
  source_upload_id INTEGER,
  created_at TEXT NOT NULL,
  created_by_user_id INTEGER NOT NULL REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS catalogue_parts (
  snapshot_id INTEGER NOT NULL REFERENCES catalogue_snapshots(id) ON DELETE CASCADE,
  part_number TEXT NOT NULL,
  description TEXT NOT NULL,
  list_price_cents INTEGER NOT NULL CHECK (list_price_cents >= 0),
  stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
  PRIMARY KEY (snapshot_id, part_number)
);

CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS upload_batches (
  id INTEGER PRIMARY KEY,
  created_by_user_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT NOT NULL CHECK (status IN ('PREVIEWED','CONFIRMED','CANCELLED')),
  created_at TEXT NOT NULL,
  confirmed_snapshot_id INTEGER REFERENCES catalogue_snapshots(id)
);

CREATE TABLE IF NOT EXISTS upload_rows (
  id INTEGER PRIMARY KEY,
  batch_id INTEGER NOT NULL REFERENCES upload_batches(id) ON DELETE CASCADE,
  row_number INTEGER NOT NULL,
  part_number TEXT,
  description TEXT,
  list_price_cents INTEGER,
  stock_quantity INTEGER,
  accepted INTEGER NOT NULL CHECK (accepted IN (0,1)),
  error_reason TEXT,
  duplicate_warning TEXT
);

DROP INDEX IF EXISTS idx_catalogue_parts_part_number;
CREATE INDEX IF NOT EXISTS idx_catalogue_parts_part_number_nocase
  ON catalogue_parts (snapshot_id, part_number COLLATE NOCASE);
DROP INDEX IF EXISTS idx_catalogue_parts_description;
CREATE INDEX IF NOT EXISTS idx_catalogue_parts_description_nocase
  ON catalogue_parts (snapshot_id, description COLLATE NOCASE);
