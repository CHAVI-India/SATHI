// Fresh (no draft) questionnaire page: answering must trigger a draft
// autosave POST that creates a new in-progress attempt on the server.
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

function questionShell(qid, number, inner, visible) {
  return `<div class="question-item" data-question-id="${qid}" data-question-number="${number}" style="display:${visible ? 'block' : 'none'}">
    <div class="flex items-start mb-4"><div class="font-bold">${number}</div><div class="flex-1"><h3 class="text-xl">Q${number}?</h3></div></div>
    <div class="response-field mb-6"><div class="form-group">${inner}</div></div>
    <div class="flex flex-col sm:grid sm:grid-cols-3 sm:items-center gap-3 mt-6 pt-4 border-t border-gray-200">
      <button type="button" class="prev-btn self-start"></button>
      <button type="button" class="save-draft-btn self-center"></button>
      <div class="flex space-x-3 justify-center sm:justify-self-end">
        <button type="button" class="next-btn"></button>
        <button type="button" class="skip-to-submit-btn" style="display:none"></button>
      </div>
    </div></div>`;
}
const html = `<!DOCTYPE html><html><body>
<script type="application/json" id="draft_data_json">{"responses": {}, "media": {}, "resume_index": 0, "saved_at": null, "attempt_id": null}</script>
<div id="thank-you-section" style="display:none"><div class="flex flex-col"><p id="answer-summary"></p>
<button id="back-to-questionnaire-btn"></button><button id="preview-btn"></button>
<button type="submit" id="submit-btn"></button></div></div>
<div id="preview-section" style="display:none"><div class="bg-white"><h2></h2><button id="preview-back-btn"></button>
<ul id="preview-list"></ul><button type="submit" id="preview-submit-btn"></button></div></div>
<div id="draft-autosave"><span id="draft-autosave-label"></span><span id="draft-status"></span></div>
<div id="progress-bar"></div><span id="current-question-number"></span>
<form id="questionnaire-form">
  ${questionShell('q1', '1', '<textarea name="response_q1" id="response_q1"></textarea>', true)}
  ${questionShell('q2', '2', '<textarea name="response_q2" id="response_q2"></textarea>', false)}
</form></body></html>`;

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'http://localhost/' });
const { window } = dom;
const document = window.document;
window.getCsrfToken = () => 'tok';
window.URL.createObjectURL = () => 'blob:x';
window.URL.revokeObjectURL = () => {};

const fetchLog = [];
window.fetch = (url, opts) => {
  fetchLog.push({ url, method: opts && opts.method, body: opts && opts.body });
  const u = String(url);
  if (u.indexOf('/evaluate/') !== -1) {
    return Promise.resolve({ json: () => Promise.resolve({ should_show: true }) });
  }
  // draft save endpoint: echo success + a fresh attempt id (like the server)
  return Promise.resolve({
    ok: true, status: 200,
    json: () => Promise.resolve({ ok: true, modified: new Date().toISOString(), attempt_id: 'NEW_ATTEMPT' }),
  });
};
window.eval(js);

const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0, fail = 0;
const t = (name, ok) => { ok ? pass++ : fail++; console.log(ok ? 'PASS' : 'FAIL', '-', name); };

(async () => {
  await sleep(700);
  const el = document.querySelector('#response_q1');
  el.value = 'partly answered';
  el.dispatchEvent(new window.Event('change', { bubbles: true }));
  await sleep(2500); // debounce is 1500ms
  const draftPosts = fetchLog.filter(f => f.method === 'POST' && String(f.url).indexOf('/evaluate/') === -1);
  t('a draft autosave POST fired on the fresh page', draftPosts.length >= 1);
  if (draftPosts.length) {
    const body = draftPosts[0].body;
    const hasAnswer = Array.from(body.entries()).some(([k, v]) => k === 'response_q1' && String(v) === 'partly answered');
    t('POST carries the answered value', hasAnswer);
    const hasAttempt = Array.from(body.entries()).some(([k]) => k === 'attempt_id');
    t('POST has no stale attempt_id (fresh attempt)', !hasAttempt);
    const hasCsrf = Array.from(body.entries()).some(([k]) => k === 'csrfmiddlewaretoken');
    t('POST carries CSRF token', hasCsrf);
  }
  const status = document.getElementById('draft-status').textContent;
  t('status shows Auto-saved', status.indexOf('Auto-saved') !== -1 || status.indexOf('X') !== -1);
  console.log(`\n${pass}/${pass + fail} passed`);
  process.exit(fail ? 1 : 0);
})();
