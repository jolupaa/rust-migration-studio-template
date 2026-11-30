-- Synthetic product table shared by the legacy Express app and the Rust replacement (pilot R-07).
-- `integer` ids on purpose: node-postgres returns `bigint` as a string, which would change the JSON contract.
CREATE TABLE products (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku text NOT NULL UNIQUE,
    name text NOT NULL,
    note text
);

-- Mixed case and a non-ASCII name: database collation order differs from byte order ('apple' sorts first),
-- so a replacement that sorts in application code instead of SQL breaks the contract.
INSERT INTO products (sku, name, note) VALUES
    ('SKU-1', 'Zebra pen', NULL),
    ('SKU-2', 'apple crate', 'fragile'),
    ('SKU-3', 'Málaga map', NULL),
    ('SKU-4', 'Oak stamp', 'seasonal');
