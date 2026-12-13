import {mkdir, readdir, rm, writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';

import AxeBuilder from '@axe-core/playwright';
import {expect, test} from '@playwright/test';
import type {Page, TestInfo} from '@playwright/test';

const SALES_CSV = fileURLToPath(
  new URL('../../../data/demo/sales.csv', import.meta.url),
);
const ORDERS_CSV = fileURLToPath(
  new URL('../../../data/demo/orders.csv', import.meta.url),
);
const CUSTOMERS_CSV = fileURLToPath(
  new URL('../../../data/demo/customers.csv', import.meta.url),
);
const LARGE_SALES_CSV = '/tmp/queryproof-e2e-fixtures/large-sales.csv';
const API_ORIGIN = 'http://127.0.0.1:8011/api/v1';

test.beforeAll(async () => {
  await mkdir('/tmp/queryproof-e2e-fixtures', {recursive: true});
  const rows = Array.from(
    {length: 125},
    (_, index) =>
      `2026-01-01,Region-${String(index).padStart(3, '0')},1.00`,
  );
  await writeFile(
    LARGE_SALES_CSV,
    ['order_date,region,net_revenue', ...rows, ''].join('\n'),
    'utf8',
  );
});

test.afterEach(async ({page}) => {
  const deleteSource = page.getByRole('button', {name: 'Delete source'});
  if ((await deleteSource.isVisible()) && (await deleteSource.isEnabled())) {
    await deleteSource.click();
    await page.getByRole('button', {name: 'Delete CSV source'}).click();
    await expect(page.getByRole('dialog')).toBeHidden();
    if (!page.url().endsWith('#sources')) await page.goto('/#sources');
    await expect(deleteSource).toBeDisabled();
  }
});

test('golden journey preserves validation, approval, execution, and feedback boundaries', async ({
  page,
  request,
}, testInfo) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await page.setViewportSize({width: 1440, height: 900});
  await openCsvWorkspace(page, SALES_CSV, testInfo);

  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  const firstStartResponsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith('/api/v1/query-sessions'),
  );
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  const firstStartResponse = await firstStartResponsePromise;
  const firstStartBody = (await firstStartResponse.json()) as {
    session: {session_id: string};
  };
  const crossWorkspaceRead = await request.get(
    `${API_ORIGIN}/query-sessions/${firstStartBody.session.session_id}?workspace_id=other-workspace`,
  );
  expect(crossWorkspaceRead.status()).toBe(404);
  await expect(page.getByText('Deterministic validation passed')).toBeVisible();
  await expect(page.getByText('Approval required for one bounded run')).toBeVisible();

  await page.getByRole('button', {name: 'Edit SQL'}).click();
  const sqlEditor = page.getByRole('textbox', {name: 'Revised SQL'});
  await sqlEditor.fill(
    'SELECT region, SUM(net_revenue) AS net_revenue FROM sales GROUP BY region ORDER BY region DESC',
  );
  await page.getByRole('button', {name: 'Save and revalidate'}).click();
  await expect(page.getByText('Candidate v2')).toBeVisible();
  await expect(page.getByText('Approval required for one bounded run')).toBeVisible();
  await expect(page.getByRole('button', {name: 'Approve and run once'})).toBeEnabled();

  await page.getByRole('button', {name: 'Approve and run once'}).click();
  await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
  await expect(page.getByRole('heading', {name: /North has the highest net revenue among the returned groups/})).toBeVisible();
  await expect(page.getByText('Complete bounded result')).toBeVisible();
  await expect(page.getByText('Rows available in this process')).toBeVisible();
  await page.getByRole('button', {name: 'View raw results'}).click();
  await expect(page.getByRole('row', {name: 'West 760'})).toBeVisible();
  await page.getByRole('radio', {name: 'Bar', exact: true}).click();
  await page.getByRole('button', {name: 'West', exact: true}).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('status').filter({hasText: 'West: 760'})).toBeVisible();
  await page.getByRole('button', {name: 'Inspect data sources and validation'}).click();
  await expect(page.getByRole('heading', {name: 'Evidence bundle'})).toBeVisible();
  await page.getByRole('button', {name: 'Inspect data sources and validation'}).click();
  await expect(page.getByText('15 recorded events')).toBeVisible();

  await page.getByRole('button', {name: 'Review this analysis'}).click();
  await page.getByRole('button', {name: 'Suggest a correction'}).click();
  await page
    .getByRole('textbox', {name: /Corrected meaning/})
    .fill('Keep the original regional ordering for the business review.');
  await page.getByRole('button', {name: 'Submit for review'}).click();
  await expect(page.getByText('Feedback recorded')).toBeVisible();
  await expect(page.getByText(/pending human review/)).toBeVisible();
  await page.getByRole('button', {name: 'Review this analysis'}).click();

  for (const width of [320, 375, 768, 1024, 1440]) {
    await page.setViewportSize({width, height: width === 1440 ? 1024 : width < 640 ? 812 : 900});
    if (width < 1200) {
      await expect(page.getByRole('heading', {name: 'Generated SQL'})).toBeVisible();
    }
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    await expect.poll(() => globalOverflow(page)).toBeLessThanOrEqual(1);
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    if (width === 1440) {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({path: testInfo.outputPath('analysis-viewport.png')});
    }
    await page.screenshot({
      path: testInfo.outputPath(`golden-result-${width}.png`),
      fullPage: true,
    });
    if (width === 375) await assertNoAccessibilityViolations(page);
  }
  await assertNoAccessibilityViolations(page);

  await page.getByRole('button', {name: 'Reset analysis'}).click();
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  const secondStartResponsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith('/api/v1/query-sessions'),
  );
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  const secondStartResponse = await secondStartResponsePromise;
  const secondStartBody = (await secondStartResponse.json()) as {
    session: {session_id: string};
  };
  expect(secondStartBody.session.session_id).not.toBe(
    firstStartBody.session.session_id,
  );
  expect(secondStartResponse.request().headers()['idempotency-key']).not.toBe(
    firstStartResponse.request().headers()['idempotency-key'],
  );
  expect(runtimeErrors).toEqual([]);
});

test('unsupported question abstains without exposing execution', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await openCsvWorkspace(page, SALES_CSV);

  await page
    .getByRole('textbox', {name: 'Ask a question about your data'})
    .fill('Which product has the highest profit margin?');
  await page.getByRole('button', {name: 'Ask', exact: true}).click();

  await expect(page.getByText('The agent abstained')).toBeVisible();
  await expect(page.getByText(/no SQL was produced or executed/)).toBeVisible();
  await expect(page.getByRole('button', {name: /run once/i})).toHaveCount(0);
  await expect(
    page
      .getByRole('list', {name: 'Query workflow'})
      .locator('[aria-current="step"]'),
  ).toContainText('Understand');
  await expect(page.getByText('Was this analysis correct?')).toBeVisible();
  expect(runtimeErrors).toEqual([]);
});

test('unapproved relationship forces the reviewed join to abstain', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await inspectOrdersAndCustomers(page);
  await expect(page.getByText('No relationship selected')).toBeVisible();
  await page.getByRole('button', {name: 'Approve with no relationships'}).click();
  await expect(page.getByText('A relationship is required')).toBeVisible();

  await page
    .getByRole('button', {name: 'What is net revenue by customer segment?'})
    .click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  await expect(page.getByText('The agent abstained')).toBeVisible();
  await expect(page.getByRole('button', {name: /run once/i})).toHaveCount(0);
  expect(runtimeErrors).toEqual([]);
});

test('approved relationship executes a validated two-file join', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await inspectOrdersAndCustomers(page);
  await page
    .getByRole('checkbox', {
      name: 'customers.customer_id ↔ orders.customer_id',
    })
    .check();
  await page
    .getByRole('button', {name: 'Approve catalog and relationships'})
    .click();

  await page
    .getByRole('button', {name: 'What is net revenue by customer segment?'})
    .click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();

  await expect(page.getByText('Deterministic validation passed')).toBeVisible();
  await expect(page.getByText('JOIN "customers" AS customer')).toBeVisible();
  await expect(
    page.getByText('ON revenue.customer_id = customer.customer_id'),
  ).toBeVisible();

  await page.getByRole('button', {name: 'Approve and run once'}).click();
  await expect(page.getByText('Returned 2 rows across 2 columns')).toBeVisible();
  await page.getByRole('button', {name: 'View raw results'}).click();
  await expect(page.getByRole('row', {name: 'Enterprise 150'})).toBeVisible();
  await expect(page.getByRole('row', {name: 'SMB 100'})).toBeVisible();
  expect(runtimeErrors).toEqual([]);
});

test('ambiguous start response retries with the same idempotency key', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  let firstKey: string | undefined;
  let secondKey: string | undefined;
  let replayedSessionId: string | undefined;
  let dropFirstResponse = true;
  await page.route('**/api/v1/query-sessions', async (route) => {
    if (route.request().method() !== 'POST') {
      await route.continue();
      return;
    }
    const key = route.request().headers()['idempotency-key'];
    if (dropFirstResponse) {
      dropFirstResponse = false;
      firstKey = key;
      const response = await route.fetch();
      const body = (await response.json()) as {session: {session_id: string}};
      replayedSessionId = body.session.session_id;
      await route.abort('failed');
      return;
    }
    secondKey = key;
    await route.continue();
  });

  await openCsvWorkspace(page, SALES_CSV);
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  await expect(page.getByText('The question could not be prepared')).toBeVisible();

  const replayResponsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith('/api/v1/query-sessions'),
  );
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  const replayResponse = await replayResponsePromise;
  const replayBody = (await replayResponse.json()) as {
    session: {session_id: string};
  };
  expect(secondKey).toBe(firstKey);
  expect(replayBody.session.session_id).toBe(replayedSessionId);
  await expect(page.getByText('Deterministic validation passed')).toBeVisible();
  expect(runtimeErrors).toEqual(['Failed to load resource: net::ERR_FAILED']);
});

test('paged results load only the requested bounded page', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await openCsvWorkspace(page, LARGE_SALES_CSV);
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  await page.getByRole('button', {name: 'Approve and run once'}).click();

  await expect(page.getByText('1–20 of 125')).toBeVisible();
  await expect(page.getByRole('row', {name: 'Region-000 1'})).toBeVisible();
  await page.getByRole('button', {name: 'Go to next page'}).click();
  await expect(page.getByText('21–40 of 125')).toBeVisible();
  for (const range of ['41–60', '61–80', '81–100', '101–120']) {
    await page.getByRole('button', {name: 'Go to next page'}).click();
    await expect(page.getByText(`${range} of 125`)).toBeVisible();
  }
  await page.getByRole('button', {name: 'Go to next page'}).click();
  await expect(page.getByText('121–125 of 125')).toBeVisible();
  await expect(page.getByRole('row', {name: 'Region-124 1'})).toBeVisible();
  expect(runtimeErrors).toEqual([]);
});

test('a result retrieval failure can recover without another execution', async ({page}) => {
  await openCsvWorkspace(page, SALES_CSV);
  const button = (name: string) => page.getByRole('button', {name, exact:true});
  await button('What is net revenue by region?').click();
  await button('Ask').click();
  await page.route('**/results?**', route=>route.abort('connectionrefused'), {times:1});
  let executions=0;
  page.on('request', request=>{
    if(request.method()==='POST' && request.url().endsWith('/executions')) executions++;
  });
  await button('Approve and run once').click();
  await expect(page.getByText('Result rows are unavailable')).toBeVisible();
  await button('Reload first result page').click();
  await expect(button('View raw results')).toBeVisible();
  expect(executions).toBe(1);
});

test('preparation and execution stay visible while the server responds', async ({page}) => {
  await openCsvWorkspace(page, SALES_CSV);
  for (const stage of [
    {endpoint: '**/api/v1/query-sessions', action: 'Ask', message: 'Preparing and validating your query…'},
    {endpoint: '**/executions', action: 'Approve and run once', message: 'Executing approved SQL…'},
  ]) {
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    await page.route(stage.endpoint, async route => { await gate; await route.continue(); }, {times: 1});
    if (stage.action === 'Ask') await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
    try {
      await page.getByRole('button', {name: stage.action, exact: true}).click();
      await expect(page.getByText(stage.message, {exact: true})).toBeVisible();
    } finally {
      release();
    }
  }
  await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
});

test('empty result page explains the completed query without inventing a chart', async ({page}) => {
  await openCsvWorkspace(page, SALES_CSV);
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  await page.getByRole('button', {name: 'Edit SQL'}).click();
  await page.getByRole('textbox', {name: 'Revised SQL'}).fill(
    "SELECT region, SUM(net_revenue) AS net_revenue FROM sales WHERE region = 'No matching region' GROUP BY region",
  );
  await page.getByRole('button', {name: 'Save and revalidate'}).click();
  await expect(page.getByText('Candidate v2')).toBeVisible();
  await page.getByRole('button', {name: 'Approve and run once'}).click();
  await expect(page.getByText('No matching rows')).toBeVisible();
  await expect(page.getByRole('radio', {name: 'Bar', exact: true})).toHaveCount(0);
  await expect(page.getByRole('heading', {name: 'Generated SQL'})).toBeVisible();
});

test('a rejected revision removes approval and offers a fresh analysis', async ({page}) => {
  await openCsvWorkspace(page, SALES_CSV);
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  await page.getByRole('button', {name: 'Edit SQL'}).click();
  await page.getByRole('textbox', {name: 'Revised SQL'}).fill('SELECT missing_column FROM sales');
  await page.getByRole('button', {name: 'Save and revalidate'}).click();
  await expect(page.getByRole('heading', {name: 'The analysis was blocked'})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Approve and run once'})).toHaveCount(0);
  await page.getByRole('button', {name: 'Reset analysis'}).click();
  await expect(page.getByRole('textbox', {name: 'Ask a question about your data'})).toBeEnabled();
  await page.getByRole('link', {name: 'Data sources'}).click();
  await expect(page.getByRole('button', {name: 'Delete source'})).toBeEnabled();
});

test('missing source file produces a terminal execution failure', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await page.goto('/#ask');
  await page.locator('input[type="file"]').setInputFiles(SALES_CSV);
  await page.getByRole('button', {name: 'Inspect CSV'}).click();
  await expect(page.getByRole('button', {name: 'Approve catalog'})).toBeVisible();
  const uploadedFiles = await readdir(
    '/tmp/queryproof-e2e-uploads/local-workspace',
  );
  expect(uploadedFiles).toHaveLength(1);
  await page.getByRole('button', {name: 'Approve catalog'}).click();
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();

  await rm(
    `/tmp/queryproof-e2e-uploads/local-workspace/${uploadedFiles[0]}`,
  );
  await page.getByRole('button', {name: 'Approve and run once'}).click();
  await expect(page.getByText('Execution failed safely')).toBeVisible();
  await expect(page.getByRole('button', {name: /run once/i})).toHaveCount(0);
  expect(runtimeErrors).toEqual([
    'Failed to load resource: the server responded with a status of 409 (Conflict)',
  ]);
});

test('Workspace Home supports draft reset, source selection and responsive navigation', async ({page}, testInfo) => {
  await openCsvWorkspace(page, SALES_CSV);
  const input = page.getByRole('textbox', {name: 'Ask a question about your data'});
  await page.getByRole('button', {name: /^Top customers/}).click();
  await expect(input).toHaveValue('Which customers generated the highest lifetime value?');
  await page.getByRole('button', {name: 'New analysis', exact: true}).click();
  await expect(input).toHaveValue('');
  for (const label of ['Active data source', 'Question data source']) {
    await page.getByRole('combobox', {name: label}).click();
    await expect(page.getByRole('option', {name: /sales.csv/})).toBeVisible();
    await page.getByRole('option', {name: /sales.csv/}).click();
    await expect(page.getByRole('combobox', {name: label})).toContainText('sales.csv');
  }
  for (const width of [1440, 1024, 768, 375, 320]) {
    await page.setViewportSize({width, height: width === 1440 ? 1024 : 900});
    await page.evaluate(() => document.fonts.ready);
    await expect.poll(() => globalOverflow(page)).toBeLessThanOrEqual(1);
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    await page.screenshot({path: testInfo.outputPath(`workspace-home-${width}.png`), fullPage: true});
    await assertNoAccessibilityViolations(page);
  }
  await page.getByRole('button', {name: 'Open navigation'}).click();
  await page.getByRole('link', {name: 'Data sources', exact: true}).click();
  await expect(page).toHaveURL(/#sources$/);
});

test('landing and onboarding avoid global overflow at required breakpoints', async ({
  page,
}, testInfo) => {
  const runtimeErrors = captureRuntimeErrors(page);
  for (const width of [320, 375, 768, 1024, 1133, 1440]) {
    await page.setViewportSize({width, height: width < 640 ? 812 : 900});
    await page.goto('/#home');
    await expect(page.getByRole('heading', {name: 'Your data. In your own words.'})).toBeVisible();
    // Stitch's sidebar is an explicitly illustrative preview, never a live route.
    await expect(page.getByRole('link', {name: 'Schema explorer', exact: true})).toHaveCount(0);
    await expect(page.getByLabel('Illustrative product preview with sample data')
      .getByText('Schema explorer', {exact: true})).toHaveCount(width < 768 ? 0 : 1);
    if (width === 1440) {
      const demo = page.locator('#demo');
      await demo.getByRole('radio', {name: 'SQL'}).click();
      await expect(demo.getByText(/LIMIT 5/)).toBeVisible();
      await demo.getByRole('radio', {name: 'Results'}).click();
      await expect(demo.getByRole('row', {name: /Pro Plan €124,600 40\.4%/})).toBeVisible();
      await demo.getByRole('radio', {name: 'Answer'}).click();
    }
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    for (const section of ['#how-it-works', '#trust']) {
      await expect(page.locator(section).getByRole('heading', {level: 3})).toHaveCount(3);
      const overflowingContent = await page.locator(section).evaluate(element =>
        [...element.querySelectorAll('*')].filter(child => child.clientWidth > 0 && child.scrollWidth > child.clientWidth + 1).length,
      );
      expect(overflowingContent, `${section} must not clip its content at ${width}px`).toBe(0);
    }
    await page.screenshot({
      path: testInfo.outputPath(`landing-${width}.png`),
      fullPage: true,
    });
    if (width === 1440) {
      await assertNoAccessibilityViolations(page);
      await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
      await page.getByRole('button', {name: 'Copy SQL query', exact: true}).click();
      await expect(page.getByRole('button', {name: 'SQL copied', exact: true})).toBeVisible();
      expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('SELECT region, SUM(revenue) AS revenue');
    }
    await page.getByRole('link', {name: 'Get started', exact: true}).click();
    await expect(page).toHaveURL(/#ask$/);
    await expect(page.getByRole('heading', {name: 'What would you like to understand?'})).toBeVisible();
    await expect(page.getByRole('button', {name: 'Inspect CSV'})).toBeVisible();
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    await page.screenshot({
      path: testInfo.outputPath(`onboarding-${width}.png`),
      fullPage: true,
    });
  }
  await assertNoAccessibilityViolations(page);
  expect(runtimeErrors).toEqual([]);
});

async function openCsvWorkspace(
  page: Page,
  csvPath: string,
  testInfo?: TestInfo,
) {
  await page.goto('/#ask');
  await page.locator('input[type="file"]').setInputFiles(csvPath);
  await page.getByRole('button', {name: 'Inspect CSV'}).click();
  await expect(page.getByRole('button', {name: 'Approve catalog'})).toBeVisible();
  if (testInfo != null) {
    await page.screenshot({
      path: testInfo.outputPath('catalog-review-1440.png'),
      fullPage: true,
    });
  }
  await page.getByRole('button', {name: 'Approve catalog'}).click();
  await expect(page.getByRole('textbox', {name: 'Ask a question about your data'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'What would you like to understand?'})).toBeVisible();
  await expect(page.getByRole('button', {name: 'New analysis'})).toBeVisible();
  if (testInfo != null) {
    await page.waitForTimeout(1000);
    await page.screenshot({
      path: testInfo.outputPath('workspace-home-1440.png'),
      fullPage: true,
    });
  }
}

async function inspectOrdersAndCustomers(page: Page) {
  await page.goto('/#ask');
  await page.locator('input[type="file"]').setInputFiles(ORDERS_CSV);
  await page.getByRole('button', {name: 'Inspect CSV'}).click();
  // Wait for the upload form to become the catalog's add-file form. Otherwise
  // the second selection can land in the first form while its request settles.
  await expect(page.getByRole('button', {name: 'Add and inspect file'})).toBeVisible();

  await page.locator('input[type="file"]').setInputFiles(CUSTOMERS_CSV);
  await page.getByRole('button', {name: 'Add and inspect file'}).click();
}

function captureRuntimeErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(error.message));
  return errors;
}

async function assertNoAccessibilityViolations(page: Page) {
  const result = await new AxeBuilder({page}).analyze();
  expect(
    result.violations.map(({id, impact, nodes}) => ({
      id,
      impact,
      nodes: nodes.map(({target, failureSummary}) => ({target, failureSummary})),
    })),
  ).toEqual([]);
}

async function globalOverflow(page: Page): Promise<number> {
  return page.evaluate(() =>
    Math.max(
      document.documentElement.scrollWidth - document.documentElement.clientWidth,
      document.body.scrollWidth - document.body.clientWidth,
    ),
  );
}

test('Data sources distinguishes unavailable providers from a real CSV connection', async ({page}, testInfo) => {
  await page.setViewportSize({width: 1440, height: 1054});
  await page.goto('/#sources');
  await expect(page.getByText('No connected sources')).toBeVisible();
  await page.screenshot({animations: 'disabled', path: testInfo.outputPath('sources-desktop.png')});
  await assertNoAccessibilityViolations(page);
  await page.getByRole('button', {name: 'Unavailable: PostgreSQL connection details'}).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('heading', {name: 'Connect PostgreSQL'})).toBeVisible();
  await expect(dialog.getByRole('button', {name: 'Test connection'})).toBeDisabled();
  await expect(dialog.locator('input[type=password]')).toHaveCount(0);
  await page.screenshot({animations: 'disabled', path: testInfo.outputPath('sources-provider.png')});
  await dialog.getByRole('button', {name: 'Upload a CSV instead'}).click();
  await page.screenshot({animations: 'disabled', path: testInfo.outputPath('sources-upload.png')});
  await dialog.locator('input[type=file]').setInputFiles(SALES_CSV);
  await page.route('**/sources/csv', route => route.abort('failed'), {times: 1});
  await dialog.getByRole('button', {name: 'Inspect CSV'}).click();
  await expect(dialog.getByText('The request could not be completed')).toBeVisible();
  await expect(dialog.getByRole('button', {name: 'Inspect CSV'})).toBeEnabled();
  await dialog.getByRole('button', {name: 'Inspect CSV'}).click();
  await dialog.getByRole('button', {name: 'Approve catalog'}).click();
  await expect(page.getByRole('combobox', {name: 'Active data source'})).toContainText('sales.csv');
  await page.keyboard.press('Escape');
  await expect(page.getByText('1 configured')).toBeVisible();
  await page.screenshot({animations: 'disabled', path: testInfo.outputPath('sources-active.png')});
  await page.getByRole('button', {name: 'Inspect catalog'}).click();
  await expect(dialog.getByRole('button', {name: 'Use approved catalog'})).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByRole('button', {name: 'Delete source'}).click();
  await page.getByRole('button', {name: 'Keep source'}).click();
  await expect(page.getByText('1 configured')).toBeVisible();
  await page.setViewportSize({width: 375, height: 812});
  await expect.poll(() => globalOverflow(page)).toBeLessThanOrEqual(1);
  await page.screenshot({animations: 'disabled', path: testInfo.outputPath('sources-mobile.png'), fullPage: true});
  await assertNoAccessibilityViolations(page);
});

test('schema map shows approved CSV relationships and supports navigation', async ({page}, info) => {
  const errors = captureRuntimeErrors(page);
  await page.setViewportSize({width: 1440, height: 1024});
  await inspectOrdersAndCustomers(page);
  await page.getByRole('checkbox', {name: 'customers.customer_id ↔ orders.customer_id'}).check();
  await page.getByRole('button', {name: 'Approve catalog and relationships'}).click();
  await page.getByRole('link', {name: 'Schema explorer'}).click();
  const nodes = page.locator('.react-flow__node');
  await expect(nodes).toHaveCount(2);
  await expect(page.locator('.react-flow__edge-path')).toHaveCount(1);
  await expect(page.getByRole('group', {name: /Observed cardinality/})).toBeVisible();
  const relationship = page.getByRole('group', {name: /Observed cardinality/});
  const relationshipDetails = page.getByRole('complementary', {name: 'Relationship details'});
  const edgePoint = await page.locator('.react-flow__edge-path').evaluate((edge) => {
    if (!(edge instanceof SVGPathElement)) throw new Error('Expected a relationship path');
    const point = edge.getPointAtLength(edge.getTotalLength() / 4).matrixTransform(edge.getScreenCTM()!);
    return {x: point.x, y: point.y};
  });
  await page.mouse.click(edgePoint.x, edgePoint.y);
  await expect(relationshipDetails).toContainText('customers.customer_id');
  await expect(relationshipDetails).toContainText('orders.customer_id');
  await expect(relationshipDetails).toContainText('Observed cardinality 1:*');
  await expect(relationshipDetails).toContainText('3 shared distinct keys');
  await page.screenshot({path: info.outputPath('relationship-details.png')});
  await assertNoAccessibilityViolations(page);
  await page.getByRole('button', {name: 'Close relationship details'}).click();
  await expect(relationship).toBeFocused();
  await relationship.press('Enter');
  await expect(relationshipDetails).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(relationshipDetails).toHaveCount(0);
  await page.getByRole('button', {name: 'Manage relationships'}).click();
  await expect(page.getByRole('list', {name: 'Relationship mappings'})).toContainText('Approved');
  await page.screenshot({animations: 'disabled', path: info.outputPath('relationship-manager.png')});
  await assertNoAccessibilityViolations(page);
  await page.keyboard.press('Escape');
  await expect(page.getByText(/Approved inference · customer_id/)).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await expect(page.locator('.react-flow')).toHaveCSS('width', '912px');
  await expect.poll(() => page.locator('.react-flow').evaluate(map => {
    const bounds = map.getBoundingClientRect();
    return Math.max(Math.abs(bounds.bottom - window.innerHeight), window.innerHeight * 0.75 - bounds.height);
  })).toBeLessThanOrEqual(1);
  await page.screenshot({path: info.outputPath('schema-map.png')});
  await assertNoAccessibilityViolations(page);
  const button = (name: string) => page.getByRole('button', {name, exact: true});
  await button('Inspect customers').click();
  await expect(button('Copy customers')).toBeVisible();
  await page.getByLabel('Column statistics').selectOption('customer_id');
  await expect(page.getByText(/0 null · .* distinct non-null · .* rows examined/)).toBeVisible();
  await button('Collapse customers').click();
  await expect(button('Expand customers')).toBeVisible();
  await button('Collapse all').click();
  await button('Expand all').click();
  await button('Zoom in').click();
  await expect(page.getByText('120%')).toBeVisible();
  await button('Zoom out').click();
  await button('Fit').click();
  const node = nodes.first();
  const box = (await node.boundingBox())!;
  const drag = async (x: number, y: number) => {
    await page.mouse.move(x,y);
    await page.mouse.down();
    await page.mouse.move(x + 55,y + 35,{steps: 10});
    await page.mouse.up();
  };
  await drag(box.x + 15, box.y + 18);
  await expect.poll(async () => (await node.boundingBox())!.x).toBeGreaterThan(box.x + 40);
  await button('Auto layout').click();
  await expect.poll(async () => Math.abs((await node.boundingBox())!.x - box.x)).toBeLessThan(3);
  await drag(275, 300);
  await expect.poll(async () => (await node.boundingBox())!.x).toBeGreaterThan(box.x + 40);
  await button('Table view').click();
  await button('Expand customers').click();
  await expect(page.getByText('Nullable').first()).toBeVisible();
  await page.screenshot({path: info.outputPath('schema-tree.png')});
  await assertNoAccessibilityViolations(page);
  await button('Close details').click();
  await page.setViewportSize({width: 375, height: 812});
  await button('Schema map').click();
  await expect.poll(() => globalOverflow(page)).toBeLessThanOrEqual(1);
  await expect(button('Fit')).toBeInViewport({ratio: 1});
  await page.screenshot({path: info.outputPath('schema-mobile.png'), fullPage: true});
  await button('Collapse customers').click();
  await expect(button('Expand customers')).toBeVisible();
  await button('Inspect customers').click();
  await expect(button('Copy customers')).toBeVisible();
  await expect.poll(() => globalOverflow(page)).toBeLessThanOrEqual(1);
  await assertNoAccessibilityViolations(page);
  await button('Close details').click();
  await assertNoAccessibilityViolations(page);
  await relationship.press('Space');
  await expect(relationshipDetails).toBeVisible();
  await expect.poll(() => globalOverflow(page)).toBeLessThanOrEqual(1);
  await button('Close relationship details').click();
  await expect(relationship).toBeFocused();
  expect(errors).toEqual([]);
  await page.setViewportSize({width: 1440, height: 1024});
  await page.getByRole('link', {name: 'Data sources'}).click();
});

test('schema handles disconnected, unapproved and unrelated sources', async ({page}) => {
  await page.goto('/#schema');
  await expect(page.getByText(/Connect and approve a data source/)).toBeVisible();
  await page.getByRole('link', {name: 'Manage data sources'}).click();
  await inspectOrdersAndCustomers(page);
  await page.getByRole('button', {name: 'Approve with no relationships'}).click();
  await page.getByRole('link', {name: 'Data sources'}).click();
  await page.getByRole('link', {name: 'Explore schema'}).click();
  await expect(page.locator('.react-flow__node')).toHaveCount(2);
  await expect(page.locator('.react-flow__edge-path')).toHaveCount(0);
  await expect(page.getByText('No approved relationships.')).toBeVisible();
  const search = page.getByRole('textbox', {name: 'Search tables or columns'});
  await search.fill('NET_REVENUE');
  await expect(page.locator('.react-flow__node')).toHaveCount(1);
  await expect(page.getByRole('button', {name: 'Copy orders'})).toBeVisible();
  await search.fill('nothing_matches');
  await expect(page.getByText('No matching tables or columns.')).toBeVisible();
  await page.getByRole('button', {name: 'Clear search', exact: true}).click();
  await expect(page.locator('.react-flow__node')).toHaveCount(2);
  await page.getByRole('link', {name: 'Data sources'}).click();
});

test('schema refresh handles loading, failure, empty, drift and large catalogs', async ({page}) => {
  await openCsvWorkspace(page, SALES_CSV);
  let mode = 'failure';
  let release!: () => void;
  const pending = new Promise<void>(resolve => {release = resolve;});
  await page.route('**/catalog?*', async route => {
    if (mode === 'failure') {
      await pending;
      return route.fulfill({status: 503, json: {}});
    }
    const response = await route.fetch();
    const data = await response.json();
    if (mode === 'empty') data.catalog.relations = [];
    if (mode === 'drift') data.catalog.version = 'changed';
    if (mode === 'large') data.catalog.relations = Array.from({length: 60}, (_, i) =>
      ({...data.catalog.relations[0], name: 'table_' + i}));
    await route.fulfill({response, json: data});
  });
  await page.getByRole('link', {name: 'Schema explorer'}).click();
  await expect(page.getByText('Loading schema…')).toBeVisible();
  release();
  await expect(page.getByText(/Could not load schema/)).toBeVisible();
  mode = 'empty';
  await page.getByRole('button', {name: 'Retry'}).click();
  await expect(page.getByText('This catalog has no tables.')).toBeVisible();
  mode = 'drift';
  await page.getByRole('button', {name: 'Refresh schema'}).click();
  await expect(page.getByText(/The catalog changed/)).toBeVisible();
  mode = 'large';
  await page.getByRole('button', {name: 'Retry'}).click();
  await expect(page.locator('.react-flow__node')).toHaveCount(60);
  await page.getByRole('textbox', {name: 'Search tables or columns'}).fill('table_55');
  await expect(page.locator('.react-flow__node')).toHaveCount(1);
  await expect(page.getByRole('button', {name: 'Copy table_55'})).toBeVisible();
  await page.getByRole('link', {name: 'Data sources'}).click();
});

test('schema single table previews only approved results and opens a draft', async ({page}, info) => {
  await page.setViewportSize({width: 1440, height: 1024});
  await openCsvWorkspace(page, SALES_CSV);
  await page.getByRole('link', {name: 'Schema explorer'}).click();
  await expect(page.locator('.react-flow__node')).toHaveCount(1);
  await expect(page.locator('.react-flow__node')).toContainText('net_revenue');
  await expect(page.getByRole('table', {name: 'Sample rows'})).toHaveCount(0);
  await page.getByRole('button', {name: 'Refresh schema'}).click();
  await page.context().grantPermissions(['clipboard-read','clipboard-write']);
  await page.getByRole('button', {name: 'Copy region', exact: true}).click();
  await expect(page.getByText('Copied region')).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('region');
  await page.getByRole('button', {name: 'Ask a question about this table'}).click();
  await expect(page.getByRole('textbox', {name: 'Ask a question about your data'})).toHaveValue(/sales/);
  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Ask', exact: true}).click();
  await page.getByRole('button', {name: 'Approve and run once'}).click();
  await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
  await page.getByRole('link', {name: 'Schema explorer'}).click();
  await page.getByRole('button', {name: 'Review sample SQL'}).click();
  await expect(page.getByText(/LIMIT 3/)).toBeVisible();
  await expect(page.getByRole('table', {name: 'Sample rows'})).toHaveCount(0);
  await page.getByRole('button', {name: 'Approve sample once'}).click();
  const preview = page.getByRole('table', {name: 'Sample rows'});
  await expect(preview.locator('tbody tr')).toHaveCount(3);
  await expect(preview).toContainText('North');
  await expect(preview).toContainText('2026-01-05');
  await expect(preview).not.toContainText('West');
  await assertNoAccessibilityViolations(page);
  await page.screenshot({path: info.outputPath('schema-preview.png')});
  await page.getByRole('link', {name: 'Data sources'}).click();
});

test('SQL Studio reviews and executes manual SQL, charts returned data and controls drafts', async ({page},info) => {
  await page.setViewportSize({width:1440,height:1024});
  await page.goto('/#sql');
  await expect(page.getByText(/Connect and approve a CSV collection/)).toBeVisible();
  await openCsvWorkspace(page,SALES_CSV);
  await page.getByRole('link',{name:'SQL Studio',exact:true}).click();
  const button=(name:string)=>page.getByRole('button',{name,exact:true});
  const editor=page.getByRole('textbox',{name:'SQL editor'});
  const navigation=page.getByRole('navigation',{name:'Application navigation'});
  const expandedWidth=(await navigation.boundingBox())!.width;
  await button('Collapse sidebar').click();
  await expect(button('Expand sidebar')).toHaveAttribute('aria-expanded','false');
  await expect.poll(async () => (await navigation.boundingBox())!.width).toBeLessThan(expandedWidth);
  await expect(navigation.getByRole('link',{name:'SQL Studio',exact:true})).toBeVisible();
  await button('Expand sidebar').click();
  await expect(button('Collapse sidebar')).toHaveAttribute('aria-expanded','true');
  await expect(page.getByText('Write and edit SQL',{exact:true})).toHaveCount(0);
  await expect(button('Run query')).toBeDisabled();
  await button('Insert table sales').click();
  await expect(editor).toContainText('sales');
  await editor.fill('SELECT reg');
  await editor.press('Control+Space');
  await expect(page.getByRole('option',{name:/region/i}).first()).toBeVisible();
  await editor.press('Escape');
  await editor.fill('select region, sum(net_revenue) as revenue from sales group by region order by revenue desc');
  await button('Format').click();
  await expect(editor).toContainText('SELECT');
  await button('Save').click();
  await button('Validate').click();
  await expect(page.getByText('Valid SQL',{exact:true})).toBeVisible();
  await button('Run query').click();
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await button('Cancel').click();
  await expect(page.getByRole('table',{name:'Studio results'})).toHaveCount(0);
  await button('Run query').click();
  await button('Approve and run once').click();
  const table=page.getByRole('table',{name:'Studio results'});
  await expect(table).toContainText('North');
  await expect(table.locator('tbody tr')).toHaveCount(3);
  await page.screenshot({path:info.outputPath('studio-results.png')});
  await assertNoAccessibilityViolations(page);
  await table.getByRole('button',{name:'revenue'}).click();
  await expect(table.locator('tbody tr').first()).toContainText('West');
  const download=page.waitForEvent('download');
  await page.getByRole('link',{name:'Export CSV'}).click();
  expect((await download).suggestedFilename()).toMatch(/csv$/);
  await button('Visualization').click();
  await expect(page.getByRole('img',{name:'revenue by region'})).toBeVisible();
  await page.screenshot({path:info.outputPath('studio-chart.png')});
  const chartDownload=page.waitForEvent('download');
  await button('Export chart').click();
  expect((await chartDownload).suggestedFilename()).toBe('studio-chart.svg');
  await button('Execution details').click();
  await expect(page.getByText('Session · succeeded')).toBeVisible();
  await expect(page.getByText(/ms execution/)).toBeVisible();
  await page.screenshot({path:info.outputPath('studio-details.png')});
  await button('Limit to 10 rows').click();
  await button('Send prompt').click();
  await expect(page.getByText('Proposed SQL change')).toBeVisible();
  await expect(editor).not.toContainText('LIMIT');
  await page.screenshot({path:info.outputPath('studio-suggestion.png')});
  await button('Apply to editor').click();
  await expect(editor).toContainText('LIMIT 10');
  await expect(button('Restore saved SQL')).toBeVisible();
  await button('New query tab').click();
  await expect(editor.locator('.cm-placeholder')).toHaveText('Write a SELECT query…');
  await expect(button('Run query')).toBeDisabled();
  await button('Query 1 •').click();
  await expect(editor).toContainText('LIMIT 10');
  await button('Restore saved SQL').click();
  await expect(editor).not.toContainText('LIMIT');
  const handle=page.getByRole('separator',{name:'Resize schema'});
  const before=await handle.getAttribute('aria-valuenow');
  await handle.focus();
  await handle.press('ArrowRight');
  await expect(handle).not.toHaveAttribute('aria-valuenow',before!);
  await page.setViewportSize({width:375,height:812});
  await expect.poll(()=>globalOverflow(page)).toBeLessThanOrEqual(1);
  await page.screenshot({path:info.outputPath('studio-mobile.png'),fullPage:true});
  await assertNoAccessibilityViolations(page);
  await page.setViewportSize({width:1440,height:1024});
  await page.getByRole('link',{name:'Data sources'}).click();
});

test('SQL Studio imports analysis and recovers from rejected queries, empty results and assistant errors', async ({page})=>{
  await openCsvWorkspace(page,SALES_CSV);
  const button=(name:string)=>page.getByRole('button',{name,exact:true});
  await button('What is net revenue by region?').click();
  await button('Ask').click();
  await page.getByRole('link',{name:'Open in SQL Studio'}).click();
  await expect(page.getByText(/From AI Analysis · What is net revenue/)).toBeVisible();
  const editor=page.getByRole('textbox',{name:'SQL editor'});
  await expect(editor).toContainText('SUM');
  await editor.fill('DELETE FROM sales');
  await button('Run query').click();
  await expect(page.getByRole('alert').filter({hasText:'read-only SELECT'})).toBeVisible();
  await expect(button('Approve and run once')).toHaveCount(0);
  await editor.fill('SELECT region FROM sales WHERE region = \'absent\'');
  await button('Run query').click();
  await button('Approve and run once').click();
  await expect(page.getByText('No rows matched this query.')).toBeVisible();
  await page.getByRole('button',{name:/^Modify query/}).click();
  await page.getByRole('textbox',{name:'Assistant prompt'}).fill('unsupported edit');
  await button('Send prompt').click();
  await expect(page.getByRole('alert').filter({hasText:'Local edits support'})).toBeVisible();
  await page.getByRole('button',{name:/^Generate SQL/}).click();
  await page.getByRole('textbox',{name:'Assistant prompt'}).fill('What is net revenue by region?');
  await button('Send prompt').click();
  await expect(button('Apply to editor')).toBeVisible();
  await button('Dismiss').click();
  await expect(editor).toContainText('absent');
  await page.getByRole('link',{name:'Data sources'}).click();
});

test('SQL Studio exposes progress, paging, copy and execution failures',async({page})=>{
  const uploadDir='/tmp/queryproof-e2e-uploads/local-workspace';
  await mkdir(uploadDir,{recursive:true});
  const existingFiles=new Set(await readdir(uploadDir));
  await openCsvWorkspace(page,LARGE_SALES_CSV);
  const uploadedFiles=(await readdir(uploadDir)).filter(file=>!existingFiles.has(file));
  expect(uploadedFiles).toHaveLength(1);
  await page.getByRole('link',{name:'SQL Studio',exact:true}).click();
  const button=(name:string)=>page.getByRole('button',{name,exact:true});
  const editor=page.getByRole('textbox',{name:'SQL editor'});
  const sql='SELECT region, net_revenue FROM large_sales ORDER BY region';
  await editor.fill(sql);
  await page.context().grantPermissions(['clipboard-read','clipboard-write']);
  await button('Copy SQL').click();
  expect(await page.evaluate(()=>navigator.clipboard.readText())).toBe(sql);
  async function during(path:string,action:()=>Promise<void>,message:string){
    let release!:()=>void;
    const pending=new Promise<void>(resolve=>{release=resolve});
    await page.route(path,async route=>{await pending;await route.continue()},{times:1});
    try{await action();await expect(page.getByText(message,{exact:true})).toBeVisible()}finally{release()}
  }
  await during('**/studio/validate',()=>button('Run query').click(),'Validating SQL…');
  await during('**/executions',()=>button('Approve and run once').click(),'Executing approved query…');
  await button('Next page').click();
  await expect(page.getByRole('table',{name:'Studio results'})).toContainText('Region-010');
  await button('Previous page').click();
  await button('New query tab').click();
  await button('Query 1 •').click();
  await expect(page.getByRole('table',{name:'Studio results'})).toContainText('Region-000');
  await during('**/studio/assist',()=>page.getByRole('button',{name:/^Explain query/}).click(),'Preparing suggestion…');
  await expect(page.getByText('Query explanation',{exact:true})).toBeVisible();
  await button('Dismiss').click();
  await button('Run query').click();
  await expect(button('Approve and run once')).toBeVisible();
  await rm(uploadDir+'/'+uploadedFiles[0]);
  await button('Approve and run once').click();
  await expect(page.getByText('Execution failed safely. Check the source and validate again.')).toBeVisible();
  await button('Execution details').click();
  await expect(page.getByText('Session · failed')).toBeVisible();
  await page.getByRole('link',{name:'Data sources'}).click();
});
