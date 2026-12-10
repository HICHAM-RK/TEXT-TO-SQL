import {test, expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('workspace settings expose runtime policy, persist the library preference and recover after an outage', async ({
  page,
}, info) => {
  await page.setViewportSize({width: 1440, height: 1024});
  await page.goto('/#home');
  await expect(page.getByText('View live demo', {exact: true})).toHaveCount(0);
  await expect(page.locator('#demo').getByRole('radio', {name: 'SQL'})).toBeAttached();
  await page.goto('/#settings');
  await expect(page.getByRole('heading', {name: 'Execution and validation'})).toBeVisible();
  await expect(page.getByText(/1,000 rows per execution/)).toBeVisible();
  await expect(page.getByRole('link', {name: 'Settings', exact: true})).toHaveAttribute(
    'aria-current',
    'page',
  );
  await page.getByLabel('Default saved insights view').selectOption('list');
  await expect(
    page.getByRole('region', {name: 'General preferences'}).getByRole('status'),
  ).toContainText('Preference saved');
  await page.reload();
  await expect(page.getByLabel('Default saved insights view')).toHaveValue('list');
  await expect(page.getByRole('heading', {name: 'Persistence and history'})).toBeVisible();
  await page.screenshot({path: info.outputPath('settings-desktop.png'), fullPage: true});
  expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
  await page.route('**/api/v1/settings', (route) => route.abort('connectionrefused'));
  await page.reload();
  await expect(page.getByRole('alert')).toContainText('Check the connection');
  await page.screenshot({path: info.outputPath('settings-offline.png')});
  await page.unroute('**/api/v1/settings');
  let release!: () => void;
  const barrier = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    '**/api/v1/settings',
    async (route) => {
      await barrier;
      await route.continue();
    },
    {times: 1},
  );
  await page.getByRole('button', {name: 'Retry configuration'}).click();
  await expect(page.getByText('Loading server configuration…')).toBeVisible();
  release();
  await expect(page.getByRole('heading', {name: 'Execution and validation'})).toBeVisible();
  for (const width of [320, 375, 768, 1024, 1440]) {
    await page.setViewportSize({width, height: 812});
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(width);
    if (width === 375)
      await page.screenshot({path: info.outputPath('settings-mobile.png'), fullPage: true});
  }
  for (const [name, hash] of [
    ['Schema explorer', '#schema'],
    ['SQL Studio', '#sql'],
    ['Data sources', '#sources'],
    ['Query history', '#history'],
    ['Saved insights', '#insights'],
    ['Settings', '#settings'],
  ]) {
    await page.getByRole('link', {name, exact: true}).click();
    await expect(page).toHaveURL(new RegExp(hash + '$'));
    await expect(page.getByRole('link', {name, exact: true})).toHaveAttribute('aria-current', 'page');
  }
  await page.setViewportSize({width: 375, height: 812});
  await page.getByRole('button', {name: 'Open navigation'}).click();
  await expect(page.getByRole('button', {name: 'Close navigation'})).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', {name: 'Open navigation'})).toBeFocused();
  await page.getByRole('button', {name: 'Open navigation'}).click();
  await page.getByRole('link', {name: 'Query history', exact: true}).click();
  await expect(page.getByRole('navigation', {name: 'Application navigation'})).toHaveCount(0);
  await page.goto('/#demo');
  await expect(page.locator('#demo').getByRole('radio', {name: 'SQL'})).toBeVisible();
});
