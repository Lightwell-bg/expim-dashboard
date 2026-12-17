-- Inventory and management analytics schema.
-- Money: integer kopecks. Dates: ISO 'YYYY-MM-DD' text (lexical order == chronological).

CREATE TABLE IF NOT EXISTS products (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS marketplaces (
    id   INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE CHECK (code IN ('ozon', 'wb')),
    name TEXT NOT NULL
);

-- One receipt row == one purchase batch (FIFO layer).
CREATE TABLE IF NOT EXISTS receipts (
    id            INTEGER PRIMARY KEY,
    product_id    INTEGER NOT NULL REFERENCES products(id),
    receipt_date  TEXT    NOT NULL CHECK (date(receipt_date) IS receipt_date),
    qty           INTEGER NOT NULL CHECK (typeof(qty) = 'integer' AND qty > 0),
    unit_cost_kop INTEGER NOT NULL CHECK (typeof(unit_cost_kop) = 'integer' AND unit_cost_kop >= 0),
    created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

-- Marketplace costs are stored per whole sale line (simplification allowed by the task).
CREATE TABLE IF NOT EXISTS sales (
    id             INTEGER PRIMARY KEY,
    sale_date      TEXT    NOT NULL CHECK (date(sale_date) IS sale_date),
    marketplace_id INTEGER NOT NULL REFERENCES marketplaces(id),
    product_id     INTEGER NOT NULL REFERENCES products(id),
    qty            INTEGER NOT NULL CHECK (typeof(qty) = 'integer' AND qty > 0),
    unit_price_kop INTEGER NOT NULL CHECK (typeof(unit_price_kop) = 'integer' AND unit_price_kop > 0),
    commission_kop INTEGER NOT NULL CHECK (typeof(commission_kop) = 'integer' AND commission_kop >= 0),
    logistics_kop  INTEGER NOT NULL CHECK (typeof(logistics_kop) = 'integer' AND logistics_kop >= 0),
    ads_kop        INTEGER NOT NULL CHECK (typeof(ads_kop) = 'integer' AND ads_kop >= 0),
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

-- One row links one sale to one batch: how many units were written off and their cost.
CREATE TABLE IF NOT EXISTS fifo_allocations (
    id         INTEGER PRIMARY KEY,
    sale_id    INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    receipt_id INTEGER NOT NULL REFERENCES receipts(id),
    qty        INTEGER NOT NULL CHECK (qty > 0),
    cost_kop   INTEGER NOT NULL CHECK (cost_kop >= 0),
    UNIQUE (sale_id, receipt_id)
);

CREATE TABLE IF NOT EXISTS app_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_receipts_product_date ON receipts(product_id, receipt_date, id);
CREATE INDEX IF NOT EXISTS ix_sales_product_date    ON sales(product_id, sale_date, id);
CREATE INDEX IF NOT EXISTS ix_sales_date            ON sales(sale_date);
CREATE INDEX IF NOT EXISTS ix_alloc_sale            ON fifo_allocations(sale_id);
CREATE INDEX IF NOT EXISTS ix_alloc_receipt         ON fifo_allocations(receipt_id);
