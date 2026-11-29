const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const REPO_ROOT = path.resolve(__dirname, '..', '..', '..');

function readFixture() {
  return JSON.parse(
    fs.readFileSync(path.join(__dirname, '..', 'fixture.json'), 'utf8'));
}

/** Log in via the real allauth login form; land on the set's list page. */
async function login(page, set) {
  const base = readFixture().base_url;
  await page.goto(base + set.login_url);
  await page.fill('input[name="login"]', set.username);
  await page.fill('input[name="password"]', set.password);
  await Promise.all([
    page.waitForURL(base + set.list_url),
    page.click('button[type="submit"], input[type="submit"]'),
  ]);
  await page.waitForSelector('text=E2E browser instrument', { timeout: 15_000 });
}

/**
 * Read-only DB assertion helper (promapp e2e_browser_query command).
 * dbQuery(['--patient-questionnaire', id]) ->
 *   {final_count, in_progress_count, in_progress_ids, latest_final_id}
 * dbQuery(['--submission', id]) ->
 *   {responses, scores, composite, media, state}
 */
function dbQuery(args) {
  const out = execSync(
    ['venv/bin/python', 'manage.py', 'e2e_browser_query', ...args]
      .map(a => JSON.stringify(a)).join(' '),
    {
      cwd: REPO_ROOT,
      encoding: 'utf8',
      env: { ...process.env, DJANGO_DATABASE_NAME: 'chaviprom_browser' },
    });
  return JSON.parse(out);
}

/** Wait until the question block with this qi id is the visible one. */
async function waitForQuestion(page, qiId) {
  const block = page.locator(`.question-item[data-question-id="${qiId}"]`);
  await block.waitFor({ state: 'visible' });
  return block;
}

module.exports = { readFixture, login, dbQuery, waitForQuestion, REPO_ROOT };
