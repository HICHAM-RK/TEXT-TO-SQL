import {expect, test} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {mkdir, readdir, rm, readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';

test('save reviewed CSV analyses, manage the library and refresh with approval', async ({
  page,
  request,
}, info) => {
  test.setTimeout(90000);
  await page.setViewportSize({width: 1440, height: 1024});
  const button = (name: string) => page.getByRole('button', {name, exact: true});
  const shot = (state: string) => page.screenshot({path: info.outputPath('insights-' + state + '.png')});
  const library = () => page.goto('/#insights');
  await library();
  await expect(page.getByText('Keep the insights that matter.')).toBeVisible();
  await shot('empty');
  await page.route('**/insights/search', (route) => route.fulfill({status: 503, body: 'Unavailable'}));
  await page.reload();
  await expect(button('Retry library')).toBeVisible();
  await shot('retrieval-error');
  await page.unroute('**/insights/search');
  await button('Retry library').click();
  await expect(page.getByText('Keep the insights that matter.')).toBeVisible();
  const uploads = '/tmp/queryproof-e2e-uploads/local-workspace';
  await mkdir(uploads, {recursive: true});
  const before = new Set(await readdir(uploads));
  await page.goto('/#ask');
  await page
    .locator('input[type=file]')
    .setInputFiles(fileURLToPath(new URL('../../../data/demo/sales.csv', import.meta.url)));
  let source = '';
  await button('Inspect CSV').click();
  const remove = () =>
    request.post('http://127.0.0.1:8011/api/v1/sources/' + source + '/deletion', {
      data: {workspace_id: 'local-workspace'},
    });
  try {
    await button('Approve catalog').click();
    await button('What is net revenue by region?').click();
    await button('Ask').click();
    await button('Approve and run once').click();
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    let executions = 0;
    page.on('request', (r) => {
      if (r.method() === 'POST' && r.url().endsWith('/executions')) executions++;
    });
    const save = async (title: string) => {
      const previous = executions;
      await button('Save insight').click();
      await page.getByLabel('Insight title').fill(title);
      await page
        .getByLabel('Description (optional)')
        .fill('Regional totals from the reviewed sales CSV.');
      const retain = page.getByRole('checkbox');
      if (await retain.isVisible()) await retain.check();
      if (title === 'Regional revenue') {
        let release!: () => void;
        const barrier = new Promise<void>((resolve) => {
          release = resolve;
        });
        await page.route(
          '**/insights',
          async (route) => {
            await barrier;
            await route.continue();
          },
          {times: 1},
        );
        await button('Save to library').click();
        await expect(button('Saving…')).toBeDisabled();
        await shot('saving');
        release();
      } else await button('Save to library').click();
      await expect(page.getByText('Insight saved.', {exact: false}).first()).toBeVisible();
      await page.getByRole('link', {name: 'View saved insight'}).click();
      await expect(page.getByRole('heading', {name: title, exact: true})).toBeVisible();
      expect(executions).toBe(previous);
    };
    await save('Regional revenue');
    const original = page.url();
    source = (
      await (
        await request.get(
          'http://127.0.0.1:8011/api/v1/workspaces/local-workspace/insights/' +
            original.split('/').pop(),
        )
      ).json()
    ).record.source_id;
    await expect(page.getByRole('table', {name: 'Saved results'})).toContainText('North');
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
    await button('Copy SQL').click();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('SELECT');
    await button('Continue analysis').click();
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    await page.goto(original);
    await button('Open in SQL Studio').click();
    await button('Run query').click();
    await button('Approve and run once').click();
    await save('Studio revenue');
    await page.goto('/#history');
    await page.getByLabel('Data source', {exact: true}).selectOption(source);
    await save('Historical revenue');
    const exportChart = page.waitForEvent('download');
    await button('Export visualization').click();
    expect(await readFile((await (await exportChart).path())!, 'utf8')).toContain('<svg');
    const exportRows = page.waitForEvent('download');
    await page.getByRole('link', {name: 'Export results'}).click();
    expect(await readFile((await (await exportRows).path())!, 'utf8')).toContain('North');
    await library();
    await page.getByLabel('Filter by source').selectOption(source);
    await page.getByLabel('Sort insights').selectOption('title');
    const cards = page.getByRole('list', {name: 'Insight library'}).getByRole('listitem');
    await expect(cards).toHaveCount(3);
    await expect(cards.first()).toContainText('Historical revenue');
    await page.getByLabel('Sort insights').selectOption('updated');
    await expect(cards.first()).toContainText('Historical revenue');
    await page.getByLabel('Sort insights').selectOption('saved');
    await expect(cards.first()).toContainText('Historical revenue');
    await shot('library');
    for (const width of [320, 375, 768, 1024, 1440]) {
      await page.setViewportSize({width, height: width < 500 ? 812 : 1024});
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
        .toBeLessThanOrEqual(width);
      if (width === 375) await shot('library-mobile');
    }
    expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
    await page.goto('/#settings');
    await page.getByLabel('Default saved insights view').selectOption('list');
    await library();
    await expect(button('List')).toHaveAttribute('aria-pressed','true');
    await button('Grid').click();
    await button('List').click();
    await shot('list');
    await page.getByLabel('Search saved insights').fill('absent-title');
    await expect(page.getByText('No matching insights')).toBeVisible();
    await shot('no-results');
    await page.goto(original);
    await button('Rename insight').click();
    await page.getByLabel('Insight title').fill('Regional sales');
    await button('Save changes').click();
    await page.reload();
    await expect(page.getByRole('heading', {name: 'Regional sales'})).toBeVisible();
    await shot('detail');
    expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
    await button('Refresh data').click();
    await button('Cancel').click();
    await button('Refresh data').click();
    let release!: () => void;
    const pending = new Promise<void>((resolve) => {
      release = resolve;
    });
    await page.route(
      '**/executions',
      async (route) => {
        await pending;
        await route.continue();
      },
      {times: 1},
    );
    await button('Approve refresh once').click();
    await expect(page.getByText('Refreshing data…')).toBeVisible();
    await shot('refreshing');
    release();
    await expect(page.getByText('Refresh complete. Showing the new execution.')).toBeVisible();
    await shot('refreshed');
    for (const width of [320, 375, 768, 1024, 1440]) {
      await page.setViewportSize({width, height: width < 500 ? 812 : 1024});
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
        .toBeLessThanOrEqual(width);
      if (width === 375) await shot('mobile');
    }
    await button('Refresh data').click();
    const files = (await readdir(uploads)).filter((f) => !before.has(f));
    expect(files).toHaveLength(1);
    await rm(uploads + '/' + files[0]);
    await button('Approve refresh once').click();
    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page.getByRole('table', {name: 'Saved results'})).toContainText('North');
    await shot('refresh-failed');
    await remove();
    await button('Refresh data').click();
    await expect(page.getByRole('alert')).toContainText(/unavailable|changed/i);
    await expect(page.getByRole('table', {name: 'Saved results'})).toContainText('North');
    await shot('unavailable');
    await button('Delete insight').click();
    await expect(page.getByRole('alertdialog')).toBeVisible();
    await shot('delete');
    await button('Confirm delete').click();
    await expect(page.getByRole('list', {name: 'Insight library'})).toBeVisible();
    await expect(cards).toHaveCount(2);
  } finally {
    if (source) await remove();
  }
});
