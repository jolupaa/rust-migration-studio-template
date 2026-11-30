// The evaluator owns the selectors and assertions. Both servers use real form navigation.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const {chromium} = require('./node_modules/playwright-core');
const [legacy, replacement, executablePath] = process.argv.slice(2);
const browser = await chromium.launch({executablePath, headless: true});
const observations = [];
try {
  for (const baseURL of [legacy, replacement]) {
    const context = await browser.newContext({baseURL, viewport: {width: 390, height: 844}});
    const page = await context.newPage();
    await page.goto('/');
    assert.equal(await page.title(), 'Field catalog');
    assert.deepEqual(await page.getByRole('listitem').allTextContents(), ['Field notes', 'Málaga map', 'Oak stamp']);
    const results = [];
    for (const category of ['wood', 'metal']) {
      await page.getByLabel('Category').selectOption(category);
      await Promise.all([page.waitForURL(url => url.searchParams.get('category') === category),
                         page.getByRole('button', {name: 'Filter'}).click()]);
      if (category === 'wood') {
        assert.deepEqual(await page.getByRole('listitem').allTextContents(), ['Oak stamp']);
      } else {
        assert.equal(await page.getByRole('status').textContent(), 'No matching items');
      }
      assert.equal(await page.getByLabel('Category').inputValue(), category);
      results.push({category, rows: await page.getByRole('listitem').allTextContents()});
    }
    const invalid = await page.goto('/?category=unknown');
    assert.equal(invalid.status(), 400);
    assert.equal(await page.getByRole('main').getByRole('alert').textContent(), 'Choose a supported category');
    observations.push(results);
    await context.close();
  }
  assert.deepEqual(observations[0], observations[1]);
  console.log(JSON.stringify({engine: 'chromium', version: browser.version(), 
    cases: ['initial-list', 'filter-navigation', 'selected-filter', 'empty-state', 'invalid-state']}));
} finally {
  await browser.close();
}
