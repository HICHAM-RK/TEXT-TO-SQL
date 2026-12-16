#!/usr/bin/env node
// Diff-scoped enforcement of the repository floor in docs/quality-policy.md.

import { execFileSync } from "node:child_process";
import {readFileSync} from "node:fs";

const baseIndex = process.argv.indexOf("--base");
const base = baseIndex >= 0 ? process.argv[baseIndex + 1] : "origin/main";

const git = (args, { allowDiffExit = false } = {}) => {
  try {
    return execFileSync("git", args, {
      encoding: "utf8",
      maxBuffer: 32 * 1024 * 1024,
      stdio: ["ignore", "pipe", "pipe"],
    });
  } catch (error) {
    if (allowDiffExit && error.status === 1 && typeof error.stdout === "string") {
      return error.stdout;
    }
    return null;
  }
};

const bail = (message) => {
  console.error(`floor-guard: ${message}`);
  process.exit(2);
};

const repositoryRoot = git(["rev-parse", "--show-toplevel"])?.trim();
if (!repositoryRoot) bail("not inside a git work tree");
process.chdir(repositoryRoot);

const mergeBase = git(["merge-base", base, "HEAD"])?.trim();
if (!mergeBase) bail(`no merge base against ${base}`);

const trackedDiff = git(["diff", "--unified=0", mergeBase, "--"]);
if (trackedDiff === null) bail(`could not diff against ${mergeBase}`);

const untrackedFiles = git(["ls-files", "--others", "--exclude-standard"]);
if (untrackedFiles === null) bail("could not list untracked files");
const untrackedDiff = untrackedFiles
  .split("\n")
  .filter(Boolean)
  .map((file) => {
    const diff = git(["diff", "--no-index", "--unified=0", "/dev/null", file], {
      allowDiffExit: true,
    });
    if (diff === null) bail(`could not diff untracked file ${file}`);
    return diff;
  })
  .join("\n");

const added = [];
const removed = [];
const deleted = [];
const stripPrefix = (path) => path.replace(/^[ab]\//, "");
let currentFile = "";
let oldFile = "";
let inHeader = false;

for (const line of `${trackedDiff}\n${untrackedDiff}`.split("\n")) {
  if (line.startsWith("diff ")) inHeader = true;
  else if (line.startsWith("@@")) inHeader = false;
  else if (inHeader && line.startsWith("--- ")) oldFile = stripPrefix(line.slice(4));
  else if (inHeader && line.startsWith("+++ ")) {
    const newFile = stripPrefix(line.slice(4));
    currentFile = newFile === "/dev/null" ? oldFile : newFile;
    if (newFile === "/dev/null") deleted.push(currentFile);
  } else if (!inHeader && line.startsWith("+")) {
    added.push({ file: currentFile, text: line.slice(1) });
  } else if (!inHeader && line.startsWith("-")) {
    removed.push({ file: currentFile, text: line.slice(1) });
  }
}

const findings = [];
const flag = (rule, file, text) => {
  findings.push({ rule, file, text: text.trim().slice(0, 120) });
};
const isTest = (file) => /\.(test|spec)\.|_test\.|test_/.test(file);
const isConstraints = (file) => /CONSTRAINTS\.md$/.test(file) || file === "docs/quality-policy.md";
const isGuardMetadata = (file) =>
  file === "scripts/floor-guard.mjs" ||
  isConstraints(file) ||
  file.endsWith("package-lock.json") ||
  file.endsWith("uv.lock");

const suppressions = /@ts-ignore|@ts-nocheck|eslint-disable|biome-ignore|# *noqa|# *type: *ignore|istanbul ignore|nosemgrep|gitleaks:allow|Stryker disable/;
const stubs = /raise +NotImplementedError|throw new (Error|NotImplemented).*[Nn]ot implemented|catch\s*\([^)]*\)\s*\{\s*\}|catch\s*\{\s*\}|\bTODO\b|\bpass\s*# *stub/;
const skips = /\.(skip|todo)\b|\bxit\(|\bxdescribe\(|@pytest\.mark\.skip|t\.Skip\(/;

for (const { file, text } of added) {
  if (!isGuardMetadata(file)) {
    if (suppressions.test(text)) flag("silenced-checker", file, text);
    if (stubs.test(text)) flag("unfinished-work", file, text);
    if (skips.test(text)) flag("test-made-easier", file, text);
  }
  if (isConstraints(file) && /^\| *(W|E)\d+ *\|/.test(text)) {
    flag("new-exception", file, text);
  }
}

for (const file of deleted) {
  if (isTest(file)) flag("test-deleted", file, "file deleted");
}
const csvWorkspaceAssertions = new Map([
  ["await expect(page.getByText('1–100 of 125')).toBeVisible();", [
    "await expect(page.getByText('1–20 of 125')).toBeVisible();",
  ]],
  ["await expect(page.getByText('101–125 of 125')).toBeVisible();", [
    "await expect(page.getByText('21–40 of 125')).toBeVisible();",
    "await expect(page.getByText('121–125 of 125')).toBeVisible();",
  ]],
  ["await expect(page.getByRole('heading', {name: 'Start with your data'})).toBeVisible();", [
    "await expect(page.getByRole('heading', {name: 'What would you like to understand?'})).toBeVisible();",
    "await expect(page.getByRole('button', {name: 'Inspect CSV'})).toBeVisible();",
  ]],
]);
const csvFilenameAssertions = new Map([
  ['apps/api/tests/api/test_saved_insights.py', [['uploaded_data', 'sales']]],
  ['apps/api/tests/api/test_studio.py', [['uploaded_data', 'sales']]],
  ['apps/api/tests/application/test_csv_sources.py', [
    ['{"uploaded_data"}', '{"sales"}'],
    ['{"uploaded_data", "customers"}', '{"orders", "customers"}'],
    ['proposal.right_relation == "uploaded_data"', 'proposal.right_relation == "orders"'],
  ]],
  ['apps/api/tests/api/test_csv_mvp.py', [
    ['assert {link["right_field"] for link in links} == {', 'assert {link["left_field"] for link in links} == {'],
    ['assert all(link["left_relation"] == "customers" for link in links)',
      'assert pairs == {("ambiguous_orders", "customers")}'],
  ]],
  ['apps/api/tests/application/test_reviewed_queries.py', [
    ['assert "JOIN customers" in prepared.candidate.sql', `assert 'JOIN "customers"' in prepared.candidate.sql`],
  ]],
  ['apps/web/e2e/query-workflow.spec.ts', [
    ['Copy uploaded_data', 'Copy orders'],
    ['/uploaded_data/', '/sales/'],
    ["toContainText('uploaded_data')", "toContainText('sales')"],
    ['JOIN customers AS customer', 'JOIN "customers" AS customer'],
  ]],
]);
const allowCsvFilenameMigration = new Date() < new Date('2027-01-04T00:00:00Z')
  && readFileSync('docs/quality-policy.md', 'utf8').includes('CSV filename assertion migration (reviewed 2026-12-13, owner repository maintainer, expires 2027-01-03)');
for (const { file, text } of removed) {
  if (isTest(file) && !deleted.includes(file) && /\b(expect|assert|should)\b/.test(text)) {
    // Narrow, expiring UI-role migration documented in docs/quality-policy.md.
    const previous = "await expect(page.getByRole('heading', {name: 'Ask a question about your data'})).toBeVisible();";
    const replacement = "await expect(page.getByRole('textbox', {name: 'Ask a question about your data'})).toBeVisible();";
    const approvedMigration = file === 'apps/web/e2e/query-workflow.spec.ts'
      && text.trim() === previous
      && new Date() < new Date('2026-12-19T00:00:00Z')
      && readFileSync('docs/quality-policy.md', 'utf8').includes('Workspace Home assertion migration (reviewed 2026-12-04; owner: repository maintainer, Workspace Home redesign; expires: 2026-12-18)')
      && added.some(line => line.file === file && line.text.trim() === replacement);
    const csvReplacements = csvWorkspaceAssertions.get(text.trim());
    const approvedCsvMigration = file === 'apps/web/e2e/query-workflow.spec.ts'
      && csvReplacements != null
      && new Date() < new Date('2026-12-27T00:00:00Z')
      && readFileSync('docs/quality-policy.md', 'utf8').includes('CSV workspace assertion migration (reviewed 2026-12-12, owner repository maintainer, expires 2026-12-26)')
      && csvReplacements.every(replacement => added.some(line => line.file === file && line.text.trim() === replacement));
    const approvedCsvFilenameMigration = allowCsvFilenameMigration
      && csvFilenameAssertions.get(file)?.some(([before, after]) =>
        text.includes(before)
          && added.some(line => line.file === file
            && line.text.trim() === text.trim().replace(before, after)));
    if (approvedMigration || approvedCsvMigration || approvedCsvFilenameMigration) continue;
    flag("assertion-removed", file, text);
  }
}

const ruleKey = (text) => {
  const value = text.trim();
  if (value.startsWith("|")) {
    return value.split("|").map((cell) => cell.trim()).filter(Boolean)[0] ?? null;
  }
  if (/^[-*] /.test(value)) return value.slice(2).split(":")[0].trim();
  return null;
};
const removedRules = removed.filter(
  (line) => isConstraints(line.file) && ruleKey(line.text) !== null,
);
const addedRules = added.filter(
  (line) => isConstraints(line.file) && ruleKey(line.text) !== null,
);

const minimumBefore = /(>=|>|≥|at least|minimum|no less than|not fall|not drop)\s*$/;
const maximumBefore = /(<=|<|≤|at most|maximum|no more than|under|below|not grow|not exceed)\s*$/;
const minimumAfter = /^\s*\S*\s*(or more|or higher|must not fall|must not drop)/;
const maximumAfter = /^\s*\S*\s*(or less|or lower|must not grow|must not exceed)/;
const thresholds = (text) => {
  const values = [];
  const pattern = /\d+(?:\.\d+)?/g;
  for (const match of text.matchAll(pattern)) {
    const before = text.slice(Math.max(0, match.index - 24), match.index).toLowerCase();
    const after = text
      .slice(match.index + match[0].length, match.index + match[0].length + 40)
      .toLowerCase();
    const direction =
      minimumBefore.test(before) || minimumAfter.test(after)
        ? "minimum"
        : maximumBefore.test(before) || maximumAfter.test(after)
          ? "maximum"
          : null;
    values.push({ value: Number(match[0]), direction });
  }
  return values;
};

for (const previous of removedRules) {
  const replacement = addedRules.find((line) => ruleKey(line.text) === ruleKey(previous.text));
  if (!replacement) {
    if (!/^\| *(W|E)\d+ *\|/.test(previous.text.trim())) {
      flag("rule-removed", previous.file, previous.text);
    }
    continue;
  }
  const before = thresholds(previous.text);
  const after = thresholds(replacement.text);
  for (const direction of ["minimum", "maximum", null]) {
    const oldValues = before.filter((item) => item.direction === direction);
    const newValues = after.filter((item) => item.direction === direction);
    oldValues.forEach((oldItem, index) => {
      const newItem = newValues[index];
      if (!newItem) {
        flag("threshold-removed", previous.file, previous.text);
      } else if (
        (direction === "minimum" && newItem.value < oldItem.value) ||
        (direction === "maximum" && newItem.value > oldItem.value) ||
        (direction === null && newItem.value !== oldItem.value)
      ) {
        flag("threshold-loosened", previous.file, `${previous.text} -> ${replacement.text}`);
      }
    });
  }
}

if (findings.length === 0) {
  console.log("floor-guard: clean");
  process.exit(0);
}

console.error(`floor-guard: ${findings.length} floor violation(s):`);
for (const finding of findings) {
  console.error(`  [${finding.rule}] ${finding.file}: ${finding.text}`);
}
console.error("Fix the code or add a reviewed, owned, expiring exception.");
process.exit(1);
