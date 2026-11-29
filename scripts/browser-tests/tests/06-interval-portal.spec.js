const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.locked;
const base = fixture.base_url;
const q = (n) => set.questions.find(x => x.number === n);

async function pickLikert(page, question, value) {
  await page.click(
    `.question-item[data-question-id="${question.qi_id}"] ` +
    `.option-content[data-value="${value}"]`);
}

async function setRange(page, question, value) {
  await page.evaluate(([qi, v]) => {
    const el = document.querySelector(
      `.question-item[data-question-id="${qi}"] input[type="range"]`);
    el.value = v;
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }, [question.qi_id, value]);
}

async function ensureAdvanced(page, curQi, nextQiId) {
  const nextBlock = page.locator(
    `.question-item[data-question-id="${nextQiId}"]`);
  const curBlock = page.locator(
    `.question-item[data-question-id="${curQi}"]`);
  const t0 = Date.now();
  while (Date.now() - t0 < 2000) {
    if (await nextBlock.isVisible()) return;
    await page.waitForTimeout(100);
  }
  if (await curBlock.isVisible()) {
    await curBlock.locator('.next-btn').click();
  }
  await nextBlock.waitFor({ state: 'visible' });
}

test('final submission locks the questionnaire; portal shows history',
  async ({ page }) => {
    await login(page, set);
    await page.goto(base + set.answer_url);

    // minimal answers for both constructs, then submit
    await pickLikert(page, q(1), '2.00');
    await ensureAdvanced(page, q(1).qi_id, q(2).qi_id);
    await pickLikert(page, q(2), '3.00');
    await ensureAdvanced(page, q(2).qi_id, q(3).qi_id);
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');
    await ensureAdvanced(page, q(3).qi_id, q(5).qi_id);
    await setRange(page, q(5), '4');
    await ensureAdvanced(page, q(5).qi_id, q(6).qi_id);
    await setRange(page, q(6), '6');
    for (let n = 6; n <= 10; n++) {
      await ensureAdvanced(page, q(n).qi_id, q(n + 1).qi_id);
    }
    await page.click(
      `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`);
    await Promise.all([
      page.waitForURL(base + set.list_url),
      page.click('#submit-btn'),
    ]);
    await expect(page.locator('text=Last answered').first()).toBeVisible();

    // locked: navigating back to the answer page bounces to the list
    // (dispatch interval check -> redirect, never a disabled form)
    await page.goto(base + set.answer_url);
    await expect(page).toHaveURL(base + set.list_url);
    await expect(page.locator('text=Not available').first()).toBeVisible();

    // portal: response history with the instrument
    await page.goto(base + set.portal_url);
    await expect(page.locator('text=Response History').first()).toBeVisible();
    await expect(page.locator('text=E2E browser instrument').first())
      .toBeVisible();

    // server state
    const pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.final_count).toBe(1);
    const sub = dbQuery(['--submission', pq.latest_final_id]);
    const scoreA = sub.scores.find(s => /Pain construct/.test(s.construct));
    expect(scoreA.score).toBe(fixture.expected.construct_a_q2_3);
    const scoreB = sub.scores.find(s => /Mood construct/.test(s.construct));
    expect(scoreB.score).toBe(fixture.expected.construct_b);
    expect(sub.composite[0].score).toBe(fixture.expected.composite);
  });
