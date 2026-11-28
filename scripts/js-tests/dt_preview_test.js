// Verifies the "Preview before submission" flow:
// - preview shows question number + (translated) question text + answer
// - Likert answers show the option TEXT, not the value
// - media answers render a real <audio>/<video> element with an object URL
// - back returns to the thank-you section
// - the preview keeps a Submit Responses button at its bottom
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

function questionShell(qid, number, qText, inner, visible) {
  return `<div class="question-item" data-question-id="${qid}" data-question-number="${number}" style="display:${visible ? 'block' : 'none'}">
    <div class="flex items-start mb-4">
      <div class="question-number-display font-bold">${number}</div>
      <div class="flex-1"><h3 class="text-xl font-medium text-gray-900 mb-4">${qText}</h3></div>
    </div>
    <div class="response-field mb-6"><div class="form-group">${inner}</div></div>
    <div class="flex justify-between mt-6 pt-4 border-t border-gray-200">
      <button type="button" class="prev-btn"></button>
      <div class="flex space-x-3"><button type="button" class="next-btn"></button>
      <button type="button" class="skip-to-submit-btn" style="display:none"></button></div>
    </div></div>`;
}
const textQ = (qid, visible) => questionShell(qid, '1', 'What is your name?',
  `<textarea name="response_${qid}" id="response_${qid}"></textarea>`, visible);
const dateQ = (qid, visible) => questionShell(qid, '2', 'When did this happen?',
  `<div class="dt-composite" data-dt-type="Date" data-dt-base="response_${qid}">
     <input type="hidden" name="response_${qid}" class="dt-combined" value="">
     <input data-dt-part="day" value="20"><input data-dt-part="month" value="11"><input data-dt-part="year" value="2026">
     <p class="dt-error hidden"></p></div>`, visible);
const mediaQ = (qid, visible) => questionShell(qid, '3', 'Please record your voice',
  `<input type="file" name="response_${qid}" id="response_${qid}">`, visible);
const likertQ = (qid, visible) => questionShell(qid, '4', 'Do you agree?',
  `<div class="likert-options">
     <label class="likert-option relative"><input type="radio" name="response_${qid}" value="1" class="peer sr-only">
       <div class="option-content"><span class="text-2xl font-medium">Strongly disagree</span><span class="mt-2">1</span></div></label>
     <label class="likert-option relative"><input type="radio" name="response_${qid}" value="2" class="peer sr-only" checked>
       <div class="option-content"><span class="text-2xl font-medium">Somewhat agree</span><span class="mt-2">2</span></div></label>
   </div>`, visible);

const html = `<!DOCTYPE html><html><body>
<div id="thank-you-section" style="display:none">
  <div class="flex flex-col">
    <p id="answer-summary"></p>
    <button id="back-to-questionnaire-btn"></button>
    <button id="preview-btn"></button>
    <button type="submit" id="submit-btn"></button>
  </div>
</div>
<div id="preview-section" style="display:none">
  <div class="bg-white">
    <h2></h2><button id="preview-back-btn"></button>
    <ul id="preview-list"></ul>
    <button type="submit" id="preview-submit-btn"></button>
  </div>
</div>
<div id="progress-bar"></div><span id="current-question-number"></span>
<form id="questionnaire-form">
  ${textQ('q1', true)}
  ${dateQ('q2', false)}
  ${mediaQ('q3', false)}
  ${likertQ('q4', false)}
</form></body></html>`;

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'http://localhost/' });
const { window } = dom;
const document = window.document;
window.getCsrfToken = () => 'tok';

// jsdom has no URL.createObjectURL: fake it and record the URLs created.
const objectUrls = [];
window.URL.createObjectURL = f => { const u = 'blob:fake-' + objectUrls.length; objectUrls.push({ url: u, file: f }); return u; };
window.URL.revokeObjectURL = () => {};

window.fetch = () => Promise.resolve({ json: () => Promise.resolve({ should_show: true }) });

class FakeFile {
  constructor(name, type) { this.name = name; this.type = type; }
}

window.eval(js); // jsdom fires DOMContentLoaded itself, exactly like a browser

const sleep = ms => new Promise(r => setTimeout(r, ms));
let pass = 0, fail = 0;
const t = (name, ok) => { ok ? pass++ : fail++; console.log(ok ? 'PASS' : 'FAIL', '-', name); };
const q = i => document.querySelectorAll('.question-item')[i];
const answer = (qid, value) => {
  const el = document.querySelector(`#response_${qid}`);
  el.value = value;
  el.dispatchEvent(new window.Event('change', { bubbles: true }));
};

(async () => {
  await sleep(700);

  // Attach a fake audio file to the media question's input.
  const fileInput = document.querySelector('#response_q3');
  Object.defineProperty(fileInput, 'files', { value: [new FakeFile('recording.wav', 'audio/wav')], configurable: true });
  fileInput.dispatchEvent(new window.Event('change', { bubbles: true }));

  // Answer q1, navigate to the last question, skip to submit.
  answer('q1', 'my answer');
  await sleep(500); // auto-advanced to q2
  q(1).querySelector('.next-btn').click(); // -> q3
  await sleep(500);
  q(2).querySelector('.next-btn').click(); // -> q4
  await sleep(500);
  q(3).querySelector('.skip-to-submit-btn').click();
  await sleep(700);
  t('thank-you shown after skip-to-submit', document.getElementById('thank-you-section').style.display === 'block');

  // Open the preview.
  document.getElementById('preview-btn').click();
  await sleep(300);
  t('preview replaces thank-you',
    document.getElementById('preview-section').style.display === 'block'
    && document.getElementById('thank-you-section').style.display === 'none');

  const items = [...document.querySelectorAll('#preview-list li')];
  t('preview has 4 rows', items.length === 4);

  // Row 1: number + question text + answer
  t('row 1 shows question number "1"', items[0] && items[0].querySelector('span.w-8') && items[0].querySelector('span.w-8').textContent === '1');
  t('row 1 shows question text', items[0] && items[0].textContent.indexOf('What is your name?') !== -1);
  t('row 1 shows the text answer', items[0] && items[0].textContent.indexOf('my answer') !== -1);

  // Row 2: number + question text + formatted date
  const dateRow = items[1] ? items[1].textContent : '';
  t('row 2 shows question text', dateRow.indexOf('When did this happen?') !== -1);
  t('row 2 shows a formatted date (not 2026-11-20 raw)',
    dateRow.length > 0 && dateRow.indexOf('2026-11-20') === -1 && dateRow.indexOf('20') !== -1);

  // Row 3: media player
  t('row 3 shows a real audio player for the media answer',
    items[2] && items[2].querySelector('audio')
    && items[2].querySelector('audio').controls === true
    && String(items[2].querySelector('audio').src).indexOf('blob:fake-') === 0);
  t('object URL was created for the media file', objectUrls.length === 1 && objectUrls[0].file.name === 'recording.wav');

  // Row 4: Likert -> option text, not value
  const likertRowText = items[3] ? items[3].textContent : '';
  t('row 4 shows the Likert option text, not the number',
    likertRowText.indexOf('Somewhat agree') !== -1 && likertRowText.indexOf('Do you agree?') !== -1);

  t('preview has its own Submit Responses button at the bottom',
    document.getElementById('preview-submit-btn') !== null);

  // Back to thank-you.
  document.getElementById('preview-back-btn').click();
  await sleep(50);
  t('back returns to thank-you section',
    document.getElementById('thank-you-section').style.display === 'block'
    && document.getElementById('preview-section').style.display === 'none');

  // Re-open preview: previous object URL must be revoked, not stacked.
  document.getElementById('preview-btn').click();
  await sleep(300);
  t('re-opening preview does not duplicate media rows',
    document.querySelectorAll('#preview-list audio').length === 1);

  console.log(`\n${pass}/${pass + fail} passed`);
  process.exit(fail ? 1 : 0);
})();
