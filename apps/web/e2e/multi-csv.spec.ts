import {test, expect} from '@playwright/test';
import {fileURLToPath} from 'node:url';
const fixture = (name: string) =>
  fileURLToPath(
    new URL('../../api/tests/fixtures/csv_mvp/' + name, import.meta.url),
  );
test('batch CSV import, preview, switch collection and revise a stable table', async ({
  page,
  request,
}, info) => {
  const button = (name: string) =>
    page.getByRole('button', {name, exact: true});
  await page.goto('/#ask');
  await page
    .locator('input[type=file]')
    .setInputFiles([
      fixture('related/customers.csv'),
      fixture('related/orders.csv'),
      fixture('difficult/invalid.csv'),
    ]);
  await button('Remove invalid.csv').click();
  const selectedFiles = page.getByRole('list', {name: 'Selected CSV files'});
  await expect(selectedFiles.getByRole('listitem')).toHaveCount(2);
  await expect(selectedFiles).not.toContainText('invalid.csv');
  const created = page.waitForRequest(
    (r) =>
      r.method() === 'POST' && new URL(r.url()).pathname.endsWith('/csv-files'),
  );
  await button('Inspect CSV').click();
  const id = new URL((await created).url()).pathname.split('/').at(-2)!;
  try {
    await expect(page).toHaveURL(/#sources$/);
    await expect(page.getByRole('heading', {name: 'Data sources', exact: true})).toBeVisible();
    await expect(page.getByRole('main').getByText('customers.csv, orders.csv', {exact: true})).toBeVisible();
    await expect(page.getByText('2 related CSV files')).toBeVisible();
    await expect(page.getByText('Awaiting review', {exact: true})).toBeVisible();
    await expect(page.getByText('CSV inspected—review required', {exact: true})).toHaveCount(0);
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
    await button('Manage relationships').click();
    const mappings = page.getByRole('list', {name:'Relationship mappings'});
    await expect(mappings).toContainText('Proposed');
    await button('Add mapping').click();
    const firstColumn = page.getByLabel('First column');
    const matchingColumn = page.getByLabel('Matching column');
    await expect(firstColumn).toBeFocused();
    await expect(matchingColumn).toBeDisabled();
    await expect(firstColumn).toHaveCSS('border-top-style', 'solid');
    await expect(matchingColumn).toHaveCSS('border-top-style', 'solid');
    await firstColumn.selectOption({label:'customers.customer_id'});
    await expect(matchingColumn).toBeEnabled();
    await page.screenshot({animations: 'disabled', path: info.outputPath('mapping-fields.png')});
    await matchingColumn.selectOption({label:'orders.order_id'});
    await button('Propose mapping').click();
    await expect(page.getByRole('dialog')).toContainText('CSV source');
    const manual = page.getByRole('checkbox', {name:'customers.customer_id ↔ orders.order_id'});
    await manual.check();
    await button('Approve catalog and relationships').click();
    await expect(button('Use approved catalog')).toBeVisible();
    const api = 'http://127.0.0.1:8011/api/v1';
    const profiles = api + '/settings/ai-providers';
    const readCatalog = async () => {
      const response = await request.get(`${api}/sources/${id}/catalog?workspace_id=local-workspace`);
      expect(response.ok()).toBeTruthy();
      return response.json();
    };
    const approvedCatalog = await readCatalog();
    expect(approvedCatalog.catalog.relationship_ids).toHaveLength(1);
    try {
      for (const profile of [
        {provider: 'ollama', model: 'test-local-model'},
        {provider: 'openai', model: 'test-cloud-model', api_key: 'fixture-only'},
      ]) {
        expect((await request.put(profiles, {data: profile})).ok()).toBeTruthy();
      }
      const switched = await request.post(profiles + '/openai/default');
      expect(switched.ok()).toBeTruthy();
      expect(await switched.json()).toContainEqual(
        expect.objectContaining({provider: 'openai', default: true}),
      );
      expect(await readCatalog()).toEqual(approvedCatalog);
    } finally {
      await request.delete(profiles + '/openai');
      await request.delete(profiles + '/ollama');
    }
    await page.keyboard.press('Escape');
    await button('Manage relationships').click();
    await expect(mappings.getByRole('listitem').filter({hasText:'orders.order_id'})).toContainText('Approved');
    await button('Reject customers.customer_id ↔ orders.order_id').click();
    await expect(page.getByRole('dialog')).toContainText('CSV source');
    await expect(manual).toHaveCount(0);
    await page.keyboard.press('Escape');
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
    await expect(page).toHaveURL(/#sources$/);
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

test('signed totals and follow-up grouping return measured values', async ({page,request}) => {
  const button = (name:string) => page.getByRole('button',{name,exact:true});
  await page.goto('/#ask');
  await page.locator('input[type=file]').setInputFiles({
    name:'adjustments.csv', mimeType:'text/csv',
    buffer:Buffer.from('region,product,amount\nNorth,Pen,7\nSouth,Pen,-4\nSouth,Book,-2\n')
  });
  await button('Inspect CSV').click();
  const review = page.waitForRequest(req=>req.url().endsWith('/catalog/review') && req.method()==='POST');
  await button('Approve catalog').click();
  const id = new URL((await review).url()).pathname.split('/').at(-3);
  try {
    await page.getByLabel('Ask a question about your data').fill('Total amount by region');
    await button('Ask').click();
    await button('Approve and run once').click();
    await expect(button('South')).toBeVisible();
    await button('South').click();
    await expect(page.getByRole('status').filter({hasText:'South: -6'})).toBeVisible();
    await page.getByLabel('New question about this source').fill('Now by product?');
    await button('Ask').click();
    await button('Approve and run once').click();
    await button('Pen').click();
    await expect(page.getByRole('status').filter({hasText:'Pen: 3'})).toBeVisible();
    await button('View raw results').click();
    await button('Save view to history').click();
    await expect(page.getByText('History view saved.')).toBeVisible();
    await page.goto('/#history');
    await expect(page.getByRole('heading', {name:'Now by product?', exact:true})).toBeVisible();
    await page.getByText(/^Historical results ·/).click();
    await expect(page.getByRole('table',{name:'Historical results'})).toContainText('Pen');
    await expect(page.getByRole('group',{name:'sum_amount by product'})).toHaveCount(0);
  } finally {
    const deleted = await request.post('http://127.0.0.1:8011/api/v1/sources/'+id+'/deletion',{data:{workspace_id:'local-workspace'}});
    expect(deleted.ok()).toBeTruthy();
  }
});
