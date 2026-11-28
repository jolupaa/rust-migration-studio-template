const express = require('express');
const next = require('next');
const fs = require('node:fs');
const {search} = require('./domain.cjs');

async function main() {
  const web = next({dev: false, dir: __dirname});
  await web.prepare();
  const app = express();
  app.get('/api/items', (req, res) => {
    const result = search(req.query.category);
    res.status(result.status).json(result.body);
  });
  if (process.env.DATABASE_URL) {
    app.use('/api/products', require('./products.cjs').products(process.env.DATABASE_URL));
  }
  const render = web.getRequestHandler();
  app.use((req, res) => render(req, res));
  const server = app.listen(0, '127.0.0.1', () => {
    fs.writeFileSync(process.env.PORT_FILE, String(server.address().port));
  });
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
