const {mkdirSync} = require('node:fs');
const {chromium} = require('playwright');

const base = 'http://127.0.0.1:8765/screens';
const root = '/Users/hicham/Documents/ChatGPT/TEXT TO SQL/design-references/stitch/screens';

async function open(page, slug) {
  await page.goto(`${base}/${slug}/source.html`, {waitUntil: 'networkidle'});
  await page.waitForTimeout(500);
}

async function shot(page, slug, name, options = {}) {
  const directory = `${root}/${slug}/states`;
  mkdirSync(directory, {recursive: true});
  await page.screenshot({path: `${directory}/${name}.png`, fullPage: true, ...options});
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 1440, height: 1100}, colorScheme: 'light'});

  await open(page, 'landing-page');
  const demo = page.locator('section').filter({hasText: 'INTERACTIVE DEMO'}).first();
  mkdirSync(`${root}/landing-page/states`, {recursive: true});
  await demo.screenshot({path: `${root}/landing-page/states/interactive-demo.png`});

  await open(page, 'data-sources');
  await page.getByRole('button', {name: 'Add source'}).click();
  const modal = page.locator('#connection-modal > div');
  mkdirSync(`${root}/data-sources/states`, {recursive: true});
  await modal.screenshot({path: `${root}/data-sources/states/connection-default.png`});
  for (const state of ['loading', 'success', 'error']) {
    await page.locator(`[data-demo-state="${state}"]`).click();
    await modal.screenshot({path: `${root}/data-sources/states/connection-${state}.png`});
  }

  await open(page, 'schema-explorer');
  const map = page.locator('main').first();
  mkdirSync(`${root}/schema-explorer/states`, {recursive: true});
  await map.screenshot({path: `${root}/schema-explorer/states/visual-erd.png`});

  await open(page, 'query-history');
  for (const state of ['populated', 'loading', 'empty', 'no-results']) {
    await page.locator(`[data-state-btn="${state}"]`).click();
    await shot(page, 'query-history', state);
  }
  await page.locator('[data-state-btn="populated"]').click();
  await page.locator('#action-delete').click();
  await shot(page, 'query-history', 'delete-confirmation');

  await open(page, 'saved-insights');
  for (const state of ['library', 'detail', 'empty']) {
    await page.locator(`[data-page-mode="${state}"]`).click();
    await shot(page, 'saved-insights', state);
  }
  await page.locator('[data-page-mode="detail"]').click();
  await page.locator('#detail-delete-btn').click();
  await shot(page, 'saved-insights', 'delete-confirmation');

  await browser.close();
})();
