CREATE TABLE items (id integer PRIMARY KEY, sku text UNIQUE NOT NULL, note text);
-- GET /items?after=N binds $1 to N and $2 to the requested limit.
SELECT id, sku, note FROM items WHERE id > $1 ORDER BY id ASC LIMIT $2;
-- A create and its audit event must succeed together.
BEGIN;
INSERT INTO items(id, sku, note) VALUES ($1, $2, $3);
INSERT INTO audit_events(item_id, action) VALUES ($1, 'created');
COMMIT;
