// Verifies: date presets (today / yesterday / one week ago) fill the date AND
// the time part (current time) on DateTime questions.
const fs = require('fs');
const { JSDOM } = require('jsdom');

const tpl = fs.readFileSync('../../templates/promapp/questionnaire_response.html', 'utf8');
const blocks = [...tpl.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
const js = blocks.map(b => b.replace(/\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}/g, 'X')).join('\n;\n');

function inputPart(base, part, max, label) {
  return `<div class="flex flex-col"><label for="${base}_${part}">${label}</label>
    <input type="text" inputmode="numeric" data-dt-part="${part}" id="${base}_${part}"
           name="${base}_${part}" maxlength="${max}" placeholder="${label}"></div>`;
}
const composite = (type, base, presets) => `<div class="dt-composite" data-dt-type="${type}" data-dt-base="${base}">
  <input type="hidden" name="${base}" class="dt-combined">
  <fieldset class="dt-date-group">${inputPart(base, 'day', 2, 'DD')}${inputPart(base, 'month', 2, 'MM')}<span class="dt-month-name"></span>${inputPart(base, 'year', 4, 'YYYY')}</fieldset>
  <fieldset class="dt-time-group">${inputPart(base, 'hour', 2, 'HH')}${inputPart(base, 'minute', 2, 'MM')}${inputPart(base, 'second', 2, 'SS')}<span class="dt-meridiem-echo"></span>
  ${presets.map(p => `<button type="button" data-dt-preset="${p}">${p}</button>`).join('')}
  </fieldset>
  <p class="dt-error hidden" role="alert"></p></div>`;

const nav = `<button type="button" class="prev-btn"></button>
             <button type="button" class="next-btn"></button>
             <button type="button" class="skip-to-submit-btn"></button>`;

const html = `<!DOCTYPE html><html><body>
<div id="thank-you-section" style="display:none"></div>
<button id="back-to-questionnaire-btn"></button>
<div id="progress-bar"></div><span id="current-question-number"></span>
<form id="questionnaire-form">
  <div class="question-item" data-question-id="q1" style="display:block">
    ${composite('DateTime', 'response_q1', ['today', 'yesterday', 'week-ago'])}${nav}</div>
</form></body></html>`;

const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'http://localhost/' });
const { window } = dom;
window.getCsrfToken = () => 'tok';
window.eval(js + `\n;(function(){\n  document.dispatchEvent(new window.Event("DOMContentLoaded"));\n})();`);

const document = window.document;
const sleep = ms => new Promise(r => setTimeout(r, ms));

const parts = base => {
  const p = {};
  window.document.querySelectorAll(`.dt-composite[data-dt-base="${base}"] [data-dt-part]`).forEach(el => { p[el.dataset.dtPart] = el.value; });
  return p;
};
const clickPreset = (base, preset) =>
  window.document.querySelector(`.dt-composite[data-dt-base="${base}"] [data-dt-preset="${preset}"]`).click();

(async () => {
  await sleep(650); // let DOMContentLoaded + fade code settle
  const now = new window.Date();
  const pad2 = n => String(n).padStart(2, '0');
  let pass = 0, fail = 0;
  const t = (name, ok) => { ok ? pass++ : fail++; console.log(ok ? 'PASS' : 'FAIL', '-', name); };

  // --- today: date = today, time = current time ---
  clickPreset('response_q1', 'today');
  let p = parts('response_q1');
  t('today fills day/month/year',
    p.day === pad2(now.getDate()) && p.month === pad2(now.getMonth() + 1) && p.year === String(now.getFullYear()));
  t('today fills current time (hh:mm:00)',
    p.hour === pad2(now.getHours()) && p.minute === pad2(now.getMinutes()) && p.second === '00');

  // --- yesterday: date shifted, time still current ---
  clickPreset('response_q1', 'yesterday');
  p = parts('response_q1');
  const y = new window.Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
  t('yesterday shifts date',
    p.day === pad2(y.getDate()) && p.month === pad2(y.getMonth() + 1) && p.year === String(y.getFullYear()));
  t('yesterday fills current time',
    p.hour === pad2(now.getHours()) && p.minute === pad2(now.getMinutes()) && p.second === '00');

  // --- one week ago: date shifted, time still current ---
  clickPreset('response_q1', 'week-ago');
  p = parts('response_q1');
  const w = new window.Date(now.getFullYear(), now.getMonth(), now.getDate() - 7);
  t('week-ago shifts date',
    p.day === pad2(w.getDate()) && p.month === pad2(w.getMonth() + 1) && p.year === String(w.getFullYear()));
  t('week-ago fills current time',
    p.hour === pad2(now.getHours()) && p.minute === pad2(now.getMinutes()) && p.second === '00');

  console.log(`\n${pass}/${pass + fail} passed`);
  process.exit(fail ? 1 : 0);
})();
