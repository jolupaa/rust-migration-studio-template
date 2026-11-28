// Products CRUD over PostgreSQL (pilot R-07). Mounted only when DATABASE_URL is set.
const express = require('express');
const {Pool} = require('pg');

const COLUMNS = 'id, sku, name, note';
const INSERT = `INSERT INTO products (sku, name, note) VALUES ($1, $2, $3) RETURNING ${COLUMNS}`;

// A page parameter is absent (default) or one string of digits within bounds; repeated parameters arrive as arrays.
function count(value, fallback, max) {
  if (value === undefined) return fallback;
  if (typeof value !== 'string' || !/^\d+$/.test(value)) return null;
  const number = Number(value);
  return number <= max ? number : null;
}

function valid(item) {
  return item !== null && typeof item === 'object' && !Array.isArray(item)
    && typeof item.sku === 'string' && item.sku !== ''
    && typeof item.name === 'string' && item.name !== ''
    && (item.note === undefined || item.note === null || typeof item.note === 'string');
}

const values = item => [item.sku, item.name, item.note ?? null];

function fail(res, error) {
  if (error.code === '23505') return res.status(409).json({error: 'duplicate_sku'});
  console.error(error.message);
  return res.status(500).json({error: 'internal'});
}

function products(databaseUrl) {
  const pool = new Pool({connectionString: databaseUrl});
  const router = express.Router();
  router.use(express.json());

  router.get('/', async (req, res) => {
    const limit = count(req.query.limit, 20, 50);
    const offset = count(req.query.offset, 0, 100000);
    if (!limit || offset === null) return res.status(400).json({error: 'invalid_page'});
    try {
      // One extra row tells whether another page exists. Order comes from the database collation.
      const {rows} = await pool.query(`SELECT ${COLUMNS} FROM products ORDER BY name, id LIMIT $1 OFFSET $2`,
        [limit + 1, offset]);
      res.json({items: rows.slice(0, limit), next_offset: rows.length > limit ? offset + limit : null});
    } catch (error) {
      fail(res, error);
    }
  });

  router.post('/', async (req, res) => {
    if (!valid(req.body)) return res.status(400).json({error: 'invalid_product'});
    try {
      const {rows} = await pool.query(INSERT, values(req.body));
      res.status(201).json(rows[0]);
    } catch (error) {
      fail(res, error);
    }
  });

  // All or nothing: one transaction for the whole batch.
  router.post('/batch', async (req, res) => {
    const items = req.body?.items;
    if (!Array.isArray(items) || items.length < 1 || items.length > 10 || !items.every(valid)) {
      return res.status(400).json({error: 'invalid_product'});
    }
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      const created = [];
      for (const item of items) created.push((await client.query(INSERT, values(item))).rows[0]);
      await client.query('COMMIT');
      res.status(201).json({items: created});
    } catch (error) {
      await client.query('ROLLBACK').catch(() => {});
      fail(res, error);
    } finally {
      client.release();
    }
  });
  return router;
}
module.exports = {products};
