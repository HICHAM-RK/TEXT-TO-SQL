import {fileURLToPath} from 'node:url';

import AxeBuilder from '@axe-core/playwright';
import {expect, test} from '@playwright/test';
import type {Page} from '@playwright/test';

const SALES_CSV = fileURLToPath(
  new URL('../../../data/demo/sales.csv', import.meta.url),
);
const ORDERS_CSV = fileURLToPath(
  new URL('../../../data/demo/orders.csv', import.meta.url),
);
const CUSTOMERS_CSV = fileURLToPath(
  new URL('../../../data/demo/customers.csv', import.meta.url),
);

test.afterEach(async ({page}) => {
  const deleteSource = page.getByRole('button', {name: 'Delete source'});
  if ((await deleteSource.isVisible()) && (await deleteSource.isEnabled())) {
    await deleteSource.click();
    await page.getByRole('button', {name: 'Delete CSV source'}).click();
    await expect(deleteSource).toBeDisabled();
  }
});

test('golden journey preserves validation, approval, execution, and feedback boundaries', async ({
  page,
}, testInfo) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await openCsvWorkspace(page, SALES_CSV);

  await page.getByRole('button', {name: 'What is net revenue by region?'}).click();
  await page.getByRole('button', {name: 'Prepare reviewed query'}).click();
  await expect(page.getByText('Deterministic validation passed')).toBeVisible();
  await expect(page.getByText('Approval required for one bounded run')).toBeVisible();

  await page.getByRole('button', {name: 'Edit SQL'}).click();
  const sqlEditor = page.getByRole('textbox', {name: 'Revised SQL'});
  await sqlEditor.fill(
    'SELECT region, SUM(net_revenue) AS net_revenue FROM uploaded_data GROUP BY region ORDER BY region DESC',
  );
  await page.getByRole('button', {name: 'Save and revalidate'}).click();
  await expect(page.getByText('Candidate v2')).toBeVisible();
  await expect(page.getByText('Approval required for one bounded run')).toBeVisible();
  await expect(page.getByRole('button', {name: 'Approve and run once'})).toBeEnabled();

  await page.getByRole('button', {name: 'Approve and run once'}).click();
  await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
  await expect(page.getByRole('row', {name: 'West 760'})).toBeVisible();
  await expect(page.getByText('15 recorded events')).toBeVisible();

  await page.getByRole('button', {name: 'Suggest a correction'}).click();
  await page
    .getByRole('textbox', {name: /Corrected meaning/})
    .fill('Keep the original regional ordering for the business review.');
  await page.getByRole('button', {name: 'Submit for review'}).click();
  await expect(page.getByText('Feedback recorded')).toBeVisible();
  await expect(page.getByText(/pending human review/)).toBeVisible();

  for (const width of [320, 375, 768, 1024, 1440]) {
    await page.setViewportSize({width, height: width < 640 ? 812 : 900});
    if (width < 1200) {
      await page.getByRole('radio', {name: 'Query review'}).click();
    }
    await expect(page.getByText('Executed within the approved bounds')).toBeVisible();
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    await page.screenshot({
      path: testInfo.outputPath(`golden-result-${width}.png`),
      fullPage: true,
    });
    if (width === 375) await assertNoAccessibilityViolations(page);
  }
  await assertNoAccessibilityViolations(page);
  expect(runtimeErrors).toEqual([]);
});

test('unsupported question abstains without exposing execution', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await openCsvWorkspace(page, SALES_CSV);

  await page
    .getByRole('textbox', {name: 'Message input'})
    .fill('Which product has the highest profit margin?');
  await page.getByRole('button', {name: 'Prepare reviewed query'}).click();

  await expect(page.getByText('The agent abstained')).toBeVisible();
  await expect(page.getByText(/no SQL was produced or executed/)).toBeVisible();
  await expect(page.getByRole('button', {name: /run once/i})).toHaveCount(0);
  await expect(page.getByText('Was this analysis correct?')).toBeVisible();
  expect(runtimeErrors).toEqual([]);
});

test('unapproved relationship forces the reviewed join to abstain', async ({page}) => {
  const runtimeErrors = captureRuntimeErrors(page);
  await page.goto('/#ask');
  await page.locator('input[type="file"]').setInputFiles(ORDERS_CSV);
  await page.getByRole('button', {name: 'Inspect CSV'}).click();

  await page.locator('input[type="file"]').setInputFiles(CUSTOMERS_CSV);
  await page.getByRole('button', {name: 'Add and inspect file'}).click();
  await expect(page.getByText('No relationship selected')).toBeVisible();
  await page.getByRole('button', {name: 'Approve with no relationships'}).click();

  await page
    .getByRole('button', {name: 'What is net revenue by customer segment?'})
    .click();
  await page.getByRole('button', {name: 'Prepare reviewed query'}).click();
  await expect(page.getByText('The agent abstained')).toBeVisible();
  await expect(page.getByRole('button', {name: /run once/i})).toHaveCount(0);
  expect(runtimeErrors).toEqual([]);
});

test('landing and onboarding avoid global overflow at required breakpoints', async ({
  page,
}, testInfo) => {
  const runtimeErrors = captureRuntimeErrors(page);
  for (const width of [320, 375, 768, 1024, 1440]) {
    await page.setViewportSize({width, height: width < 640 ? 812 : 900});
    await page.goto('/#home');
    await expect(page.getByRole('heading', {name: 'Your data. In your own words.'})).toBeVisible();
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    await page.screenshot({
      path: testInfo.outputPath(`landing-${width}.png`),
      fullPage: true,
    });
    await page.goto('/#ask');
    await expect(page.getByRole('heading', {name: 'Start with your data'})).toBeVisible();
    expect(await globalOverflow(page)).toBeLessThanOrEqual(1);
    await page.screenshot({
      path: testInfo.outputPath(`onboarding-${width}.png`),
      fullPage: true,
    });
  }
  await assertNoAccessibilityViolations(page);
  expect(runtimeErrors).toEqual([]);
});

async function openCsvWorkspace(page: Page, csvPath: string) {
  await page.goto('/#ask');
  await page.locator('input[type="file"]').setInputFiles(csvPath);
  await page.getByRole('button', {name: 'Inspect CSV'}).click();
  await page.getByRole('button', {name: 'Approve catalog'}).click();
  await expect(page.getByRole('heading', {name: 'Ask a question about your data'})).toBeVisible();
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
    result.violations.map(({id, impact, nodes}) => ({id, impact, nodes: nodes.length})),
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
