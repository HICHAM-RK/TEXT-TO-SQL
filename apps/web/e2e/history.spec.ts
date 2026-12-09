import {test, expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {fileURLToPath} from 'node:url';
import {readdir, rm, mkdir} from 'node:fs/promises';
const api = 'http://127.0.0.1:8011/api/v1';
const workspace = 'local-workspace';
const uploads = '/tmp/queryproof-e2e-uploads/' + workspace;
test('history follows real analysis and manual sessions through rerun, failure and deletion', async ({
  page,
  request,
}, info) => {
  test.setTimeout(80000);
  await page.setViewportSize({width: 1440, height: 1164});
  const btn = (name: string) => page.getByRole('button', {name, exact: true});
  const history = () => page.getByRole('link', {name: 'Query history', exact: true}).click();
  const shot = (name: string) => page.screenshot({path: info.outputPath('history-' + name + '.png')});
  const detail = page.getByRole('complementary', {name: 'Query details'});
  let release!: () => void;
  const loading = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/history/search?**', async (route) => {
    await loading;
    await route.continue();
  });
  await page.goto('/#history');
  await expect(page.getByText('Loading query history…')).toBeVisible();
  await shot('loading');
  release();
  await expect(page.getByRole('heading', {name: 'No query history yet'})).toBeVisible();
  await page.unroute('**/history/search?**');
  await shot('empty');
  await page.route('**/history/search?**', (route) => route.fulfill({status: 503, body: 'Unavailable'}));
  await page.reload();
  await expect(btn('Retry history')).toBeVisible();
  await page.unroute('**/history/search?**');
  await btn('Retry history').click();
  await expect(page.getByRole('link', {name: 'Open workspace'})).toBeVisible();
  await page.getByRole('link', {name: 'Open workspace'}).click();
  await mkdir(uploads, {recursive: true});
  const before = new Set(await readdir(uploads));
  await page
    .locator('input[type=file]')
    .setInputFiles(fileURLToPath(new URL('../../../data/demo/sales.csv', import.meta.url)));
  await btn('Inspect CSV').click();
  await btn('Approve catalog').click();
  const file = (await readdir(uploads)).filter((f) => !before.has(f));
  expect(file).toHaveLength(1);
  try {
    const question = 'What is net revenue by region?';
    await btn(question).click();
    await btn('Ask').click();
    await btn('Approve and run once').click();
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    await history();
    await expect(detail.getByRole('heading', {name: question, exact: true})).toBeVisible();
    await expect(btn('Copy SQL')).toBeEnabled();
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
    await btn('Copy SQL').click();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('SELECT');
    await btn('Continue analysis').click();
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    await history();
    await btn('Run again').click();
    await expect(btn('Approve and run once')).toBeVisible();
    await btn('Approve and run once').click();
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    await history();
    await btn('Executed ↓').click();
    await expect(btn('Executed ↑')).toBeVisible();
    await page.getByLabel('Data source', {exact: true}).selectOption({label: 'sales.csv'});
    await page.getByLabel('Query type').selectOption('AI Analysis');
    await btn('Open in SQL Studio').click();
    const editor = page.getByRole('textbox', {name: 'SQL editor'});
    await expect(editor).toContainText('SUM');
    const sql = 'SELECT region FROM uploaded_data ORDER BY region';
    await editor.fill(sql);
    await btn('Run query').click();
    await btn('Approve and run once').click();
    await expect(page.getByRole('table', {name: 'Studio results'})).toBeVisible();
    await history();
    await page.reload();
    await expect(detail.getByRole('heading', {name: sql, exact: true})).toBeVisible();
    const table = page.getByRole('table', {name: 'Query history'});
    await expect(table.locator('tbody tr')).toHaveCount(3);
    await page.route('**/results?**', (route) =>
      route.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({detail: 'Complete result rows are no longer available'}),
      }),
    );
    await table.getByRole('button', {name: question, exact: true}).click();
    await expect(detail.getByText(/Historical result rows are unavailable/)).toBeVisible();
    await page.unroute('**/results?**');
    await table.getByRole('button', {name: sql, exact: true}).click();
    await table.getByRole('button', {name: question, exact: true}).click();
    await expect(detail.getByText('Stored result summary')).toBeVisible();
    await shot('populated');
    await detail.locator('summary').click();
    await expect(detail.getByRole('table', {name: 'Historical results'})).toContainText('North');
    await expect(detail.getByText(/North has the highest/)).toBeVisible();
    expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
    await page.getByRole('textbox', {name: 'Search query history'}).fill('missing-historical-question');
    await expect(page.getByText('No matching queries')).toBeVisible();
    await shot('no-results');
    await btn('Reset filters').click();
    await page.getByLabel('Date range').selectOption('custom');
    await page.getByLabel('From', {exact: true}).fill('2099-01-01');
    await expect(page.getByText('No matching queries')).toBeVisible();
    await btn('Reset filters').click();
    await page.getByLabel('Query type').selectOption('SQL Studio');
    await expect(table.locator('tbody tr')).toHaveCount(2);
    await page.getByRole('textbox', {name: 'Search query history'}).fill('ORDER BY region');
    await expect(table.getByRole('button', {name: sql, exact: true})).toBeVisible();
    await table.getByRole('button', {name: sql, exact: true}).click();
    await btn('Run again').click();
    await expect(btn('Approve and run once')).toBeVisible();
    await rm(uploads + '/' + file[0]);
    await btn('Approve and run once').click();
    await expect(page.getByText('Execution failed safely', {exact: true})).toBeVisible();
    await history();
    await page.getByLabel('Execution status').selectOption('failed');
    await expect(table.locator('tbody tr')).toHaveCount(1);
    await expect(detail.getByText(/execution failed/i).first()).toBeVisible();
    await shot('failed');
    await btn('Run again').click();
    await expect(detail.getByRole('alert')).toContainText('unavailable');
    await btn('Delete entry').click();
    await expect(page.getByRole('alertdialog')).toBeVisible();
    await shot('delete');
    await btn('Cancel').click();
    await btn('Delete entry').click();
    await btn('Delete from history').click();
    await expect(page.getByText('No matching queries')).toBeVisible();
    const page1 = await (
      await request.get(api + '/workspaces/' + workspace + '/history?limit=1')
    ).json();
    const page2 = await (
      await request.get(
        api +
          '/workspaces/' +
          workspace +
          '/history?limit=1&cursor=' +
          encodeURIComponent(page1.next_cursor),
      )
    ).json();
    expect(page1.items[0].session_id).not.toBe(page2.items[0].session_id);
    await btn('Reset filters').click();
    await page.setViewportSize({width: 375, height: 812});
    await expect(table).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
    ).toBeLessThanOrEqual(1);
    await shot('mobile');
    expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
  } finally {
    await rm(uploads + '/' + file[0], {force: true});
  }
});

test('history paginates filtered sources in stable execution order', async ({page, request}) => {
  const add = await request.post(api + '/workspaces/' + workspace + '/sources/csv', {
    headers: {'Content-Type': 'text/csv', 'X-Filename': 'history-paging.csv'},
    data: 'region,amount\nNorth,12\n',
  });
  expect(add.ok()).toBe(true);
  const source = await add.json(),
    id = source.source.source_id;
  const binding = {workspace_id: workspace, catalog_version: source.catalog.version};
  try {
    expect((await request.post(api + '/sources/' + id + '/catalog/review', {data: binding})).ok()).toBe(
      true,
    );
    for (let n = 1; n <= 6; n++) {
      const draft = await request.post(api + '/sources/' + id + '/studio/validate', {
        headers: {'Idempotency-Key': crypto.randomUUID()},
        data: {...binding, sql: 'SELECT region FROM uploaded_data LIMIT ' + n},
      });
      expect(draft.ok()).toBe(true);
    }
    await page.goto('/#history');
    await page.getByLabel('Data source', {exact: true}).selectOption(id);
    const table = page.getByRole('table', {name: 'Query history'});
    await expect(table.locator('tbody tr')).toHaveCount(5);
    await expect(table.locator('tbody tr').first()).toContainText('LIMIT 6');
    await page.getByRole('button', {name: 'Next', exact: true}).click();
    await expect(table.locator('tbody tr')).toHaveCount(1);
    await expect(table).toContainText('LIMIT 1');
    await page.getByRole('button', {name: 'Previous', exact: true}).click();
    await expect(table.locator('tbody tr')).toHaveCount(5);
    await page.getByRole('button', {name: 'Executed ↓'}).click();
    await expect(table.locator('tbody tr').first()).toContainText('LIMIT 1');
  } finally {
    await request.post(api + '/sources/' + id + '/deletion', {data: {workspace_id: workspace}});
  }
});
