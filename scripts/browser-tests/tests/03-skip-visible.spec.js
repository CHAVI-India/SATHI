const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.skip;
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

test('q2=Always reveals q4; answering it stores 2.00 and A scores 2.33',
  async ({ page }) => {
    await login(page, set);
    await page.goto(base + set.answer_url);

    // q1 = Sometimes (2.00)
    await pickLikert(page, q(1), '2.00');
    await waitForQuestion(page, q(2).qi_id);

    // q2 = Always (4.00) -> q4's rule passes
    await pickLikert(page, q(2), '4.00');
    await ensureAdvanced(page, q(2).qi_id, q(3).qi_id);
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');

    // q4 now visible (rule passed) — progress shows 4
    await ensureAdvanced(page, q(3).qi_id, q(4).qi_id);
    await expect(page.locator(
      `.question-item[data-question-id="${q(4).qi_id}"]`)).toBeVisible();
    await expect(page.locator('#current-question-number')).toHaveText('4');
    // answer Yes (2.00)
    await pickLikert(page, q(4), '2.00');
    await ensureAdvanced(page, q(4).qi_id, q(5).qi_id);

    // set q5/q6 values (auto-advance via change), then walk to the end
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

    const pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.final_count).toBe(1);
    const sub = dbQuery(['--submission', pq.latest_final_id]);
    expect(sub.responses[q(4).qi_id]).toBe('2.00');
    const scoreA = sub.scores.find(s => /Pain construct/.test(s.construct));
    expect(scoreA.score).toBe(fixture.expected.construct_a_q2_4); // (2+4+1)/3
    expect(scoreA.items_answered).toBe(4);
    expect(scoreA.items_not_answered).toBe(0);
  });
