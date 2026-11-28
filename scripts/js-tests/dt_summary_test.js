// Verifies the thank-you answer summary:
// - only questions that survive the skip logic (rule evaluation) count
// - the message reflects answered vs applicable questions
const fs = require('fs');
const { JSDOM } = require('jsdom');

const tpl = fs.readFileSync('../../templates/promapp/questionnaire_response.html', 'utf8');
const blocks = [...tpl.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
// Keep the rule-eval URL literal (needed by the fetch stub); neutralize the rest.
const js = blocks
  .map(b => b.replace(
    "{% url 'evaluate_question_rules' '00000000-0000-0000-0000-000000000000' %}",
    "'/evaluate/00000000-0000-0000-0000-000000000000/'"
  ))
  .map(b => b.replace(/\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}/g, 'X')).join('\n;\n');

function textQuestion(qid, visible) {
  return `<div class="question-item" data-question-id="${qid}" style="display:${visible ? 'block' : 'none'}">
    <div class="response-field mb-6"><div class="form-group">
      <textarea name="response_${qid}" id="response_${qid}"></textarea>
    </div></div>
    <div class="flex justify-between mt-6 pt-4 border-t border-gray-200">
      <button type="button" class="prev-btn"></button>
      <div class="flex space-x-3">
        <button type="button" class="next-btn"></button>
        <button type="button" class="skip-to-submit-btn" style="display:none"></button>
      </div>
    </div>
  </div>`;
}

const html = `<!DOCTYPE html><html><body>
<div id="thank-you-section" style="display:none">
  <div class="flex flex-col">
    <p id="answer-summary"></p>
    <button id="back-to-questionnaire-btn"></button>
    <button type="submit" id="submit-btn"></button>
  </div>
</div>
<div id="progress-bar"></div><span id="current-question-number"></span>
<form id="questionnaire-form">
  ${textQuestion('q1', true)}
  ${textQuestion('q2', false)}
  ${textQuestion('q3', false)}
</form></body></html>`;

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'http://localhost/' });
const { window } = dom;
const document = window.document;
window.getCsrfToken = () => 'tok';

// fetch stub: skip logic hides q2 for everyone.
const fetchCalls = [];
window.fetch = (url) => {
  const qid = url.split('/').filter(Boolean).slice(-2)[0] || 'unknown';
  fetchCalls.push(qid);
  return Promise.resolve({ json: () => Promise.resolve({ should_show: qid !== 'q2' }) });
};

window.eval(js); // jsdom fires DOMContentLoaded itself, exactly like a browser

const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0, fail = 0;
const t = (name, ok) => { ok ? pass++ : fail++; console.log(ok ? 'PASS' : 'FAIL', '-', name); };

const q = i => document.querySelectorAll('.question-item')[i];
// The test harness strips template tags, leaving stray 'X' markers around the
// translated strings; normalize before asserting.
const clean = s => s.replace(/^X+|X+$/g, '');
const answer = (qid, value) => {
  const el = document.querySelector(`#response_${qid}`);
  el.value = value;
  el.dispatchEvent(new window.Event('change', { bubbles: true }));
};
const clickNext = i => q(i).querySelector('.next-btn').click();

(async () => {
  await sleep(700); // let DOMContentLoaded + fade code settle

  t('q1 visible initially', q(0).style.display === 'block');

  // Answer q1 -> auto-advance skips q2 (rule says hidden) -> lands on q3
  answer('q1', 'hello');
  await sleep(500);
  t('advanced to q3, skipping rule-hidden q2', q(2).style.display === 'block' && q(1).style.display === 'none');

  // Skip to submit with only q1 answered
  q(2).querySelector('.skip-to-submit-btn').click();
  await sleep(700);
  const summary = document.getElementById('answer-summary');
  t('thank-you section shown', document.getElementById('thank-you-section').style.display === 'block');
  t('partial summary: "1 of 2" (q2 skipped by rule)',
    clean(summary.textContent) === 'You have answered 1 of 2 questions in this questionnaire.');

  // Go back, navigate to q3, answer it -> all applicable answered
  document.getElementById('back-to-questionnaire-btn').click();
  await sleep(500);
  clickNext(0); // -> q2
  await sleep(400);
  clickNext(1); // -> q3
  await sleep(400);
  answer('q3', 'world');
  await sleep(600);
  t('thank-you section shown again', document.getElementById('thank-you-section').style.display === 'block');
  t('all-applicable summary: "all 2"',
    clean(summary.textContent) === 'You have answered all 2 questions in this questionnaire.');

  console.log(`\n${pass}/${pass + fail} passed`);
  process.exit(fail ? 1 : 0);
})();
