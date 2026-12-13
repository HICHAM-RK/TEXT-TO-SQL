import {expect, test} from '@playwright/test';

test('local AI provider setup, default and disconnect', async ({page}, info) => {
  await page.goto('/#settings');
  const providers = page.getByRole('region', {name: 'AI Providers'});
  await expect(providers.getByText('Connect an AI provider to start analyzing your data.')).toBeVisible();
  const dialog = page.getByRole('dialog', {name: 'Configure AI provider'});
  const model = dialog.getByRole('combobox', {name: 'Choose a model'});
  await providers.getByRole('button', {name: 'Configure Anthropic'}).click();
  await expect(dialog.getByText('Anthropic', {exact: true})).toBeVisible();
  await expect(dialog.getByRole('combobox')).toHaveCount(1);
  await expect(model).toHaveValue('');
  await expect(dialog.getByRole('option', {name: 'Choose a model'})).toHaveCount(1);
  await dialog.getByRole('button', {name: 'Close', exact: true}).click();
  await providers.getByRole('button', {name: 'Configure Ollama'}).click();
  await expect(dialog.getByText('Ollama', {exact: true})).toBeVisible();
  await expect(dialog.getByLabel('Ollama endpoint')).toBeVisible();
  await expect(dialog.getByLabel('API key', {exact: true})).toHaveCount(0);
  await expect(model).toBeDisabled();
  await page.route('**/settings/ai-providers/models', route => {
    expect(route.request().postDataJSON().provider).toBe('ollama');
    return route.fulfill({json: ['local-test-model', 'edited-test-model']});
  });
  await dialog.getByRole('button', {name: 'Load models'}).click();
  await model.selectOption('local-test-model');
  await page.route('**/settings/ai-providers/test', route => route.fulfill({
    json: {connected: true, input_tokens: 110, output_tokens: 9},
  }));
  await dialog.getByRole('button', {name: 'Test connection'}).click();
  const usage = dialog.getByRole('status').filter({hasText: '110 input and 9 output tokens'});
  await expect(usage).toBeVisible();
  await model.selectOption('edited-test-model');
  await expect(usage).toHaveCount(0);
  await model.selectOption('local-test-model');
  await dialog.screenshot({path: info.outputPath('ai-provider-dialog.png')});
  await dialog.getByRole('button', {name: 'Save configuration'}).click();
  try {
    await expect(providers.getByText('Ollama · local-test-model')).toBeVisible();
    await providers.screenshot({path: info.outputPath('ai-providers.png')});
    await page.reload();
    await expect(providers.getByText('Ollama · local-test-model')).toBeVisible();
  } finally {
    await providers.getByRole('button', {name: 'Disconnect Ollama'}).click();
    await expect(providers.getByText('Connect an AI provider to start analyzing your data.')).toBeVisible();
  }
});
