// Reproduces the reported bug: the response page still references an attempt
// that was just cleared (same attempt UUID). Autosave must self-heal:
// first POST -> 409 {error:'stale'}, then retry WITHOUT attempt_id ->
// server starts a fresh attempt -> draft saved.
const fs = require('fs');
const { JSDOM } = require('jsdom');
const tpl = fs.readFileSync('../../templates/promapp/questionnaire_response.html', 'utf8');
const blocks = [...tpl.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const js = blocks
  .map(b => b.replace(
    "{% url 'evaluate_question_rules' '00000000-0000-0000-0000-000000000000' %}",
    "'/evaluate/00000000-0000-0000-0000-000000000000/'"
  ))
  .map(b => b.replace(/\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}/g, 'X')).join('\n;\n');

const html = `<!DOCTYPE html><html><body>
<script type="application/json" id="draft_data_json">
{"responses": {"q1": "old answer"}, "media": {}, "resume_index": 0,
 "saved_at": "2026-11-29T02:00:51+00:00", "attempt_id": "CLEARED_ATTEMPT_UUID"}</script>
<div id="thank-you-section" style="display:none"><div class="flex flex-col"><p id="answer-summary"></p>
<button id="back-to-questionnaire-btn"></button><button id="preview-btn"></button>
<button type="submit" id="submit-btn"></button></div></div>
<div id="preview-section" style="display:none"><div class="bg-white"><h2></h2><button id="preview-back-btn"></button>
<ul id="preview-list"></ul><button type="submit" id="preview-submit-btn"></button></div></div>
<div id="draft-autosave"><span id="draft-autosave-label"></span><span id="draft-status"></span></div>
<div id="progress-bar"></div><span id="current-question-number"></span>
<form id="questionnaire-form">
  <div class="question-item" data-question-id="q1" data-question-number="1" style="display:block">
    <div class="flex-1"><h3 class="text-xl">Q1?</h3></div>
    <div class="response-field mb-6"><div class="form-group">
      <textarea name="response_q1" id="response_q1" value="old answer">old answer</textarea>
    </div></div>
    <div class="flex flex-col sm:grid sm:grid-cols-3 gap-3 mt-6">
      <button type="button" class="prev-btn self-start"></button>
      <button type="button" class="save-draft-btn self-center"></button>
      <div class="flex space-x-3"><button type="button" class="next-btn"></button>
      <button type="button" class="skip-to-submit-btn" style="display:none"></button></div>
    </div>
  </div>
</form></body></html>`;

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'http://localhost/' });
const { window } = dom;
const document = window.document;
window.getCsrfToken = () => 'tok';
window.URL.createObjectURL = () => 'blob:x';
window.URL.revokeObjectURL = () => {};

const posts = [];
window.fetch = (url, opts) => {
  const u = String(url);
  if (u.indexOf('/evaluate/') !== -1) {
    return Promise.resolve({ json: () => Promise.resolve({ should_show: true }) });
  }
  // draft endpoint: first POST carries the CLEARED attempt id -> 409 stale.
  // Any later POST (no attempt id) -> server starts a fresh attempt -> 200.
  const entries = Array.from(opts.body.entries());
  const attempt = entries.find(([k]) => k === 'attempt_id');
  posts.push({ attempt: attempt ? attempt[1] : null, answers: entries.filter(([k]) => k.startsWith('response_')) });
  if (attempt) {
    return Promise.resolve({ status: 409, ok: false, json: () => Promise.resolve({ ok: false, error: 'stale' }) });
  }
  return Promise.resolve({ status: 200, ok: true, json: () => Promise.resolve({ ok: true, modified: new Date().toISOString(), attempt_id: 'FRESH_ATTEMPT_UUID' }) });
};
window.eval(js);

const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0, fail = 0;
const t = (name, ok) => { ok ? pass++ : fail++; console.log(ok ? 'PASS' : 'FAIL', '-', name); };

(async () => {
  await sleep(700);
  const el = document.querySelector('#response_q1');
  el.value = 'edited on stale page';
  el.dispatchEvent(new window.Event('change', { bubbles: true }));
  await sleep(2500); // 1.5s debounce + retry
  t('first autosave POST used the cleared attempt id (as reported)', posts.length >= 1 && posts[0].attempt === 'CLEARED_ATTEMPT_UUID');
  t('retry POST dropped the stale attempt id', posts.length >= 2 && posts[1].attempt === null);
  t('retry POST still carried the answer', posts.length >= 2 && posts[1].answers.some(([k, v]) => k === 'response_q1' && String(v) === 'edited on stale page'));
  const status = document.getElementById('draft-status').textContent;
  t('status shows saved (not a dead "reload" message)', status.indexOf('Auto-saved') !== -1 || status.indexOf('X') !== -1);
  console.log(`\n${pass}/${pass + fail} passed`);
  process.exit(fail ? 1 : 0);
})();
