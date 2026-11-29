const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.draft;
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

test('autosave creates an in-progress attempt; resume prefills; start-over; ' +
     'finalization scores once', async ({ page }) => {
  // accept the start-over confirm() dialog
  page.on('dialog', d => d.accept());

  await login(page, set);
  await page.goto(base + set.answer_url);

  // Answer q1 only (Sometimes), let the 1.5 s debounce fire
  await pickLikert(page, q(1), '2.00');
  await waitForQuestion(page, q(2).qi_id);
  await expect(page.locator('#draft-status'),
    'autosave lands: "Saving…" then "Auto-saved <time>"')
    .toContainText(/Auto-saved \d{1,2}:\d{2}/, { timeout: 15_000 });

  // server: one in-progress, no final, no scores
  let pq = dbQuery(['--patient-questionnaire', set.pq_id]);
  expect(pq.in_progress_count).toBe(1);
  expect(pq.final_count).toBe(0);

  // list shows the In-progress state
  await page.goto(base + set.list_url);
  await expect(page.locator('text=In progress').first()).toBeVisible();
  await expect(page.locator('text=Resume answering').first()).toBeVisible();

  // resume -> lands on the LAST ANSWERED question (q1), pre-checked.
  // anchor-scoped: the note paragraph also mentions "Resume answering"
  await page.locator('a:has-text("Resume answering")').click();
  await page.waitForURL(base + set.answer_url);
  await waitForQuestion(page, q(1).qi_id);
  await expect(page.locator(
    `.question-item[data-question-id="${q(1).qi_id}"] ` +
    'input[type="radio"][value="2.00"]')).toBeChecked();

  // start over (discard) -> fresh attempt, answer cleared. The button
  // lives in the form POSTing to .../draft/discard/; select it there so
  // the selector never collides with the note text.
  await page.goto(base + set.list_url);
  await page.locator('form[action*="discard"]').locator(
    'button[type="submit"], input[type="submit"]').click();
  // plain form post -> 302 to answer_url?fresh=<nonce>
  // (Playwright >= 1.4x passes a URL object to the predicate)
  await page.waitForURL(url => String(url).startsWith(base + set.answer_url));
  await waitForQuestion(page, q(1).qi_id);
  await expect(page.locator(
    `.question-item[data-question-id="${q(1).qi_id}"] ` +
    'input[type="radio"][value="2.00"]')).not.toBeChecked();
  pq = dbQuery(['--patient-questionnaire', set.pq_id]);
  expect(pq.in_progress_count).toBe(0);
  expect(pq.final_count).toBe(0);

  // answer the happy path and finalize
  await pickLikert(page, q(1), '2.00');
  await ensureAdvanced(page, q(1).qi_id, q(2).qi_id);
  await pickLikert(page, q(2), '3.00');
  await ensureAdvanced(page, q(2).qi_id, q(3).qi_id);
  await page.fill(
    `input[type="number"][name="response_${q(3).qi_id}"]`, '1');
  await ensureAdvanced(page, q(3).qi_id, q(5).qi_id);  // q4 hidden (q2=Often)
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

  // exactly ONE final; the discarded attempt is gone; A = 2.00
  pq = dbQuery(['--patient-questionnaire', set.pq_id]);
  expect(pq.final_count).toBe(1);
  expect(pq.in_progress_count).toBe(0);
  const sub = dbQuery(['--submission', pq.latest_final_id]);
  expect(sub.responses[q(1).qi_id]).toBe('2.00');
  expect(sub.responses[q(4).qi_id]).toBeNull();
  const scoreA = sub.scores.find(s => /Pain construct/.test(s.construct));
  expect(scoreA.score).toBe(fixture.expected.construct_a_q2_3);
  expect(sub.scores.length).toBe(2);   // once-only scoring, both constructs
});
