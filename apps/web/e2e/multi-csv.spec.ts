import {test, expect} from '@playwright/test';
import {fileURLToPath} from 'node:url';
const fixture = (name: string) =>
  fileURLToPath(
    new URL('../../api/tests/fixtures/csv_mvp/' + name, import.meta.url),
  );
test('batch CSV import, preview, switch collection and revise a stable table', async ({
  page,
  request,
}) => {
  const button = (name: string) =>
    page.getByRole('button', {name, exact: true});
  await page.goto('/#ask');
  await page
    .locator('input[type=file]')
    .setInputFiles([
      fixture('related/customers.csv'),
      fixture('related/orders.csv'),
    ]);
  const created = page.waitForRequest(
    (r) =>
      r.method() === 'POST' && new URL(r.url()).pathname.endsWith('/csv-files'),
  );
  await button('Inspect CSV').click();
  const id = new URL((await created).url()).pathname.split('/').at(-2)!;
  try {
    await expect(page.getByText('2 related CSV files')).toBeVisible();
    await page
      .getByLabel('Preview staged CSV')
      .selectOption({label: 'customers.csv'});
    await expect(
      page.getByRole('table', {name: 'CSV import preview'}),
    ).toContainText('South');
    await button('Approve with no relationships').click();
    await expect(
      page.getByRole('textbox', {name: 'Ask a question about your data'}),
    ).toBeEnabled();
    await page.goto('/#sources');
    const selector = page.getByLabel('Analytical collection');
    await expect(selector).toHaveValue(id);
    await page.reload();
    await selector.selectOption(id);
    await button('rename orders').click();
    await page.getByLabel('SQL table name').fill('sales_orders');
    await button('Confirm rename').click();
    await expect(page.getByRole('dialog')).toContainText('sales_orders');
    await page.keyboard.press('Escape');
    await button('replace sales_orders').click();
    await page
      .getByRole('dialog')
      .locator('input[type=file]')
      .setInputFiles(fixture('single/sales.csv'));
    await button('Confirm replace').click();
    await expect(page.getByRole('dialog')).toContainText('CSV source');
    await expect(page.getByRole('dialog')).toContainText('sales.csv');
    await page.keyboard.press('Escape');
    await button('remove sales_orders').click();
    await button('Confirm remove').click();
    await expect(page.getByRole('dialog')).toContainText('customers.csv');
    await expect(page.getByRole('dialog')).not.toContainText('sales_orders');
  } finally {
    const deleted = await request.post(
      'http://127.0.0.1:8011/api/v1/sources/' + id + '/deletion',
      {data: {workspace_id: 'local-workspace'}},
    );
    expect(deleted.ok()).toBeTruthy();
  }
});

test('partial batch shows the failing file and can recover by adding a corrected table', async ({
  page,
  request,
}) => {
  await page.goto('/#ask');
  await page
    .locator('input[type=file]')
    .setInputFiles([
      fixture('related/customers.csv'),
      fixture('difficult/invalid.csv'),
    ]);
  const append = page.waitForRequest(
    (r) =>
      r.method() === 'POST' && new URL(r.url()).pathname.endsWith('/csv-files'),
  );
  await page.getByRole('button', {name: 'Inspect CSV'}).click();
  const id = new URL((await append).url()).pathname.split('/').at(-2)!;
  try {
    await expect(
      page.getByText(/invalid.csv:.*1 of 2 files staged/).first(),
    ).toBeVisible();
    await page.getByLabel('Preview staged CSV').selectOption({label: 'customers.csv'});
    await expect(
      page.getByRole('table', {name: 'CSV import preview'}),
    ).toContainText('South');
    await page
      .locator('input[type=file]')
      .setInputFiles(fixture('related/orders.csv'));
    await page.getByRole('button', {name: 'Add and inspect file'}).click();
    await expect(page.getByText('2 related CSV files')).toBeVisible();
  } finally {
    const deleted = await request.post(
      'http://127.0.0.1:8011/api/v1/sources/' + id + '/deletion',
      {data: {workspace_id: 'local-workspace'}},
    );
    expect(deleted.ok()).toBeTruthy();
  }
});
