import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {execFileSync, spawnSync} from 'node:child_process';

const guard = readFileSync(new URL('./floor-guard.mjs', import.meta.url), 'utf8');
const constraints = readFileSync(new URL('../docs/quality-policy.md', import.meta.url), 'utf8');
const oldAssertion = "await expect(page.getByRole('heading', {name: 'Ask a question about your data'})).toBeVisible();";
const newAssertion = oldAssertion.replace("'heading'", "'textbox'");
const oldEntryHeading = "await expect(page.getByRole('heading', {name: 'Start with your data'})).toBeVisible();";
const newEntryHeading = "await expect(page.getByRole('heading', {name: 'What would you like to understand?'})).toBeVisible();";
const inspectAction = "await expect(page.getByRole('button', {name: 'Inspect CSV'})).toBeVisible();";

for (const [name, before, after, succeeds] of [
  ['accepts documented exact role migration', oldAssertion, newAssertion, true],
  ['rejects missing replacement', oldAssertion, '', false],
  ['rejects unrelated assertion removal', 'expect(safety).toBe(true);', newAssertion, false],
  ['accepts both CSV workspace entry checks', oldEntryHeading, [newEntryHeading, inspectAction].join('\n'), true],
  ['rejects CSV workspace entry without the inspection check', oldEntryHeading, newEntryHeading, false],
]) {
  test(name, () => {
    const cwd = mkdtempSync(join(tmpdir(), 'workspace-floor-test-'));
    const git = (...args) => execFileSync('git', args, {cwd, stdio: 'pipe'});
    try {
      git('init', '-q');
      git('config', 'user.email', 'test@example.invalid');
      git('config', 'user.name', 'Floor guard test');
      mkdirSync(join(cwd, 'scripts'));
      mkdirSync(join(cwd, 'docs'));
      mkdirSync(join(cwd, 'apps/web/e2e'), {recursive: true});
      writeFileSync(join(cwd, 'scripts/floor-guard.mjs'), guard);
      writeFileSync(join(cwd, 'docs/quality-policy.md'), constraints);
      const fixture = join(cwd, 'apps/web/e2e/query-workflow.spec.ts');
      writeFileSync(fixture, before + '\n');
      git('add', '.');
      git('commit', '-qm', 'Fixture baseline');
      git('branch', 'baseline');
      writeFileSync(fixture, after + '\n');
      const result = spawnSync(process.execPath, [resolve(cwd, 'scripts/floor-guard.mjs'), '--base', 'baseline'], {cwd, encoding: 'utf8'});
      assert.equal(result.status, succeeds ? 0 : 1, result.stdout + result.stderr);
    } finally {
      rmSync(cwd, {recursive: true, force: true});
    }
  });
}
