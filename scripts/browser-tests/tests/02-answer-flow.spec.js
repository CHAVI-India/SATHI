const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.main;
const base = fixture.base_url;
// helper lookups by question number
const q = (n) => set.questions.find(x => x.number === n);

/**
 * Click the Likert option card. The actual radio is `sr-only` (visually
 * hidden, peer-styled by the .option-content card), so the patient clicks
 * the card — which is inside the wrapping <label>, toggling the radio
 * and firing `change` (the auto-advance hook).
 */
async function pickLikert(page, question, value) {
  await page.click(
    `.question-item[data-question-id="${question.qi_id}"] ` +
    `.option-content[data-value="${value}"]`);
}

/** Set a Range input value and fire change (auto-advance hook). */
async function setRange(page, question, value) {
  await page.evaluate(([qi, v]) => {
    const el = document.querySelector(
      `.question-item[data-question-id="${qi}"] input[type="range"]`);
    el.value = v;
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }, [question.qi_id, value]);
}

/**
 * The UI auto-advances when the current question receives a non-empty
 * answer (change event -> handleQuestionAnswer()). If it has not moved
 * within 2 s, advance manually with Next — a clean single step for
 * non-date/time questions.
 */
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

test('answer all eleven questions via the UI; scores land in the DB',
  async ({ page }) => {
    await login(page, set);
    await page.goto(base + set.answer_url);

    // UI chrome: autosave indicator + progress
    await expect(page.locator('#draft-autosave-label'))
      .toContainText('Your answers are saved automatically as you go');
    await expect(page.locator('#current-question-number')).toHaveText('1');
    await waitForQuestion(page, q(1).qi_id);

    // q1 Likert = 2.00 (Sometimes) -> auto-advance to q2
    await pickLikert(page, q(1), '2.00');
    await waitForQuestion(page, q(2).qi_id);
    await expect(page.locator('#current-question-number')).toHaveText('2');

    // q2 Likert = 3.00 (Often) -> q4's rule will fail; q3 shows next
    await pickLikert(page, q(2), '3.00');
    await expect(page.locator(
      `.question-item[data-question-id="${q(4).qi_id}"]`)).not.toBeVisible();
    await waitForQuestion(page, q(3).qi_id);
    await expect(page.locator('#current-question-number')).toHaveText('3');

    // q3 Number = 1 -> auto-advance walks past rule-hidden q4 to q5
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');
    await ensureAdvanced(page, q(3).qi_id, q(5).qi_id);
    await expect(page.locator('#current-question-number')).toHaveText('5');

    // q5/q6 Range
    await setRange(page, q(5), '4');
    await ensureAdvanced(page, q(5).qi_id, q(6).qi_id);
    await setRange(page, q(6), '6');
    await ensureAdvanced(page, q(6).qi_id, q(7).qi_id);

    // q7 Text
    await page.fill(`textarea[name="response_${q(7).qi_id}"]`, 'feeling ok');
    await ensureAdvanced(page, q(7).qi_id, q(8).qi_id);

    // q8 Date: the dt component auto-advances the moment the year box
    // becomes complete and valid (no click needed).
    const q8 = q(8);
    await page.fill(`input[name="response_${q8.qi_id}_day"]`, '15');
    await page.fill(`input[name="response_${q8.qi_id}_month"]`, '03');
    await page.fill(`input[name="response_${q8.qi_id}_year"]`, '2026');
    await waitForQuestion(page, q(9).qi_id);

    // q9 Time (seconds left blank): focusout from the boxes accepts the
    // time and advances. Clicking the question-number badge (a neutral,
    // non-interactive element outside the dt container) produces exactly
    // that focusout — unlike Next, which would double-advance.
    const q9 = q(9);
    await page.fill(`input[name="response_${q9.qi_id}_hour"]`, '08');
    await page.fill(`input[name="response_${q9.qi_id}_minute"]`, '30');
    await page.click(
      `.question-item[data-question-id="${q9.qi_id}"] .question-number-display`);
    await waitForQuestion(page, q(10).qi_id);

    // q10 DateTime (seconds left blank): same focusout pattern
    const q10 = q(10);
    await page.fill(`input[name="response_${q10.qi_id}_day"]`, '15');
    await page.fill(`input[name="response_${q10.qi_id}_month"]`, '03');
    await page.fill(`input[name="response_${q10.qi_id}_year"]`, '2026');
    await page.fill(`input[name="response_${q10.qi_id}_hour"]`, '09');
    await page.fill(`input[name="response_${q10.qi_id}_minute"]`, '15');
    await page.click(
      `.question-item[data-question-id="${q10.qi_id}"] .question-number-display`);
    await waitForQuestion(page, q(11).qi_id);

    // q11 Media: no recording this run -> skip straight to submit
    await page.click(
      `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`);
    await expect(page.locator('#thank-you-section')).toBeVisible();

    // Final submit: fetch POST -> redirect to the list
    await Promise.all([
      page.waitForURL(base + set.list_url),
      page.click('#submit-btn'),
    ]);
    await expect(page.locator('text=Last answered')).toBeVisible();

    // ---- server-side truth ------------------------------------------------
    const pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.final_count).toBe(1);
    expect(pq.in_progress_count).toBe(0);
    const sub = dbQuery(['--submission', pq.latest_final_id]);
    expect(sub.state).toBe('final');
    const r = sub.responses;
    expect(r[q(1).qi_id]).toBe('2.00');
    expect(r[q(2).qi_id]).toBe('3.00');
    expect(r[q(3).qi_id]).toBe('1');
    expect(r[q(4).qi_id]).toBeNull();      // skipped by the rule
    expect(r[q(5).qi_id]).toBe('4');
    expect(r[q(6).qi_id]).toBe('6');
    expect(r[q(7).qi_id]).toBe('feeling ok');
    expect(r[q(8).qi_id]).toBe('2026-03-15');
    expect(r[q(9).qi_id]).toBe('08:30:00');
    expect(r[q(10).qi_id]).toBe('2026-03-15 09:15:00');
    const scoreA = sub.scores.find(s => /Pain construct/.test(s.construct));
    expect(scoreA.score).toBe(fixture.expected.construct_a_q2_3);
    expect(scoreA.items_answered).toBe(3);
    expect(scoreA.items_not_answered).toBe(1);
    const scoreB = sub.scores.find(s => /Mood construct/.test(s.construct));
    expect(scoreB.score).toBe(fixture.expected.construct_b);
    expect(scoreB.items_answered).toBe(2);
    expect(sub.composite[0].score).toBe(fixture.expected.composite);
    expect(sub.scores.length).toBe(2);   // once-only scoring: no duplicates
  });
