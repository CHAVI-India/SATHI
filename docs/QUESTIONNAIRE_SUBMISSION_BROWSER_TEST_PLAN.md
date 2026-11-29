# Questionnaire Submission — Browser (Playwright) E2E Test Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Real-browser end-to-end tests (Playwright + headless Chromium) that log into the
running site as a patient and drive the *actual* UI of the questionnaire submission flow —
including the JavaScript that the Django test-client suite cannot execute: one-question-at-a-time
paging, auto-advance, rule-based question hiding, the 1.5 s debounced autosave ("Saving…" →
"Auto-saved HH:MM"), draft resume / start-over, and media recording (via Chromium fake media
devices). Server-side state (responses, scores, media files) is asserted through a read-only
management command.

**Architecture:**
- Tests live in `scripts/browser-tests/` (sibling of the existing `scripts/js-tests/` jsdom
  suite; Playwright is added as a root `package.json` devDependency).
- `run.sh` orchestrates a hermetic run: recreate a dedicated Postgres DB
  (`chaviprom_browser`), migrate, bootstrap the fixture via a management command (which also
  writes `scripts/browser-tests/fixture.json`), start `runserver` on `127.0.0.1:8765`, run
  `npx playwright test`, tear the server down.
- Two new **test-tooling** management commands in `promapp` (read-only / bootstrap only — no
  production behaviour changes):
  - `e2e_browser_fixture` — builds the same 11-item instrument as
    `promapp/tests/test_questionnaire_submission_e2e.py` for N patient sets and emits
    `fixture.json` (URLs via `reverse()`, credentials, per-question ids/types/options,
    expected scores).
  - `e2e_browser_query` — read-only DB assertions as JSON (submission counts, stored response
    values, construct/composite scores, media file existence).
- Specs assert **UI-observable** behaviour (visibility, text, redirects) and, at the end of a
  scenario, **DB state** through `e2e_browser_query` with the exact expected values from the
  Django suite (A=2.00, B=50.00, composite=26.00 on the q2=3 path; A=2.33 on the q2=4 path).

**Tech Stack:** Node 22 (available), `@playwright/test` (new devDependency), headless Chromium
with `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream`, Django dev server,
Postgres (env from the repo `.env`, loaded by `chaviprom/settings.py` via dotenv — only
`DJANGO_DATABASE_NAME` is overridden).

**Spec (grounding):** `docs/QUESTIONNAIRE_SUBMISSION_E2E_TEST_PLAN.md` (Django test-client
suite this complements), `templates/promapp/questionnaire_response.html` (UI mechanics),
`templates/promapp/components/media_recorder{,_script}.html` (recorder),
`templates/promapp/my_questionnaire_list.html` (cards/badges/buttons), `chaviprom/views.py:12`
(`PatientLoginView`).

## Global Constraints

- **One browser, one worker, no retries:** `workers: 1`, `retries: 0`, `fullyParallel: false`
  (specs mutate shared DB state in a fixed order; spec files run in numeric name order).
- **Hermetic DB:** `run.sh` does `dropdb --if-exists chaviprom_browser && createdb
  chaviprom_browser` then `migrate`. The DB name never collides with dev or test DBs.
- **Server:** `venv/bin/python manage.py runserver 127.0.0.1:8765` with
  `DJANGO_DATABASE_NAME=chaviprom_browser` (all other `DJANGO_*` come from the repo `.env`);
  readiness = HTTP 200/302 from `/` for up to 30 s. Server PID is killed on exit (trap).
- **fixture.json** (generated, git-ignored; add `scripts/browser-tests/fixture.json` and
  `scripts/browser-tests/test-results/` to `.gitignore`):
  ```json
  {
    "base_url": "http://127.0.0.1:8765",
    "expected": {"construct_a_q2_3": "2.00", "construct_b": "50.00",
                 "composite": "26.00", "construct_a_q2_4": "2.33"},
    "sets": {
      "main":   {"username": "...", "password": "...", "login_url": "/en-gb/account/login/",
                  "list_url": "/en-gb/promapp/my-questionnaires/",
                  "answer_url": "/en-gb/promapp/questionnaire/<pq>/response/",
                  "portal_url": "/en-gb/my-portal/", "pq_id": "...",
                  "questions": [{"number": 1, "qi_id": "...", "type": "Likert",
                                  "options": [{"value": "2.00", "text": "Sometimes"}],
                                  "rule": null}, ...]}
      // also: "skip", "draft", "media", "locked"
    }
  }
  ```
- **Credentials:** username `<set>_browser` (e.g. `main_browser`), password from
  `E2E_BROWSER_PASSWORD` env with documented default `e2e-browser-pw-1` (test-only DB).
  The bootstrap creates a **verified primary `EmailAddress`** for each user
  (`allauth.account.models.EmailAddress`, `primary=True`, `verified=True`) so
  `ACCOUNT_EMAIL_VERIFICATION='mandatory'` never interferes with login.
- **Login form (allauth 65, custom template `templates/account/login.html`):** single
  `input[name="login"]` (username or email) + `input[name="password"]`; `PatientLoginView`
  redirects a logged-in patient with a plain redirect to `my_questionnaire_list`.
- **UI mechanics (grounded in the template — do not re-derive, assert against these):**
  - Questions are `.question-item[data-question-id="<qi_id>"][data-question-number="<n>"]`,
    one visible at a time; progress: `#current-question-number` (the 1-based *DOM index+1*,
    so a hidden question makes it jump, e.g. 3 → 5), `#progress-bar`.
  - **Auto-advance:** answering the current question (input `change` with a non-empty value)
    calls `handleQuestionAnswer()`, which walks forward evaluating
    `evaluateRules()` and shows the next *visible* question, or the thank-you section on the
    last question. A rule-hidden question is skipped silently.
  - `.next-btn` advances by DOM index without rule checks; `.skip-to-submit-btn` (visible
    only on the last DOM question) opens `#thank-you-section`; `#submit-btn` there triggers
    the form `submit` handler → fetch POST → on redirect the JS does
    `window.location.href = response.url` (lands on the list).
  - Autosave: `scheduleDraftSave()` debounces **1500 ms**; `#draft-status` shows "Saving…"
    then "Auto-saved <HH:MM:SS>"; the persistent label `#draft-autosave-label` reads
    "Your answers are saved automatically as you go".
  - Likert: `input[type="radio"][value="<stringified decimal>"]` (e.g. `value="2.00"`)
    inside the question block; clicking it fires `change` → auto-advance.
  - Number: `input[type="number"][name="response_<qi_id>"]` (**name only — no id**);
    Playwright `fill` fires `change` → auto-advance.
  - Range: `input[type="range"]`; set via `evaluate(el => {el.value='4'; el.dispatchEvent(new Event('change', {bubbles:true}))})`.
  - Temporal boxes: `input[name="response_<qi_id>_<day|month|year|hour|minute|second>"]`;
    auto-advance only after the dt-component marks the answer complete — fill all parts,
    then explicitly click `.next-btn` (deterministic).
  - Text: `textarea[name="response_<qi_id>"]`.
  - Media (q11): `templates/promapp/components/media_recorder.html` —
    `.media-type-btn[data-type="audio"|"video"]`, `.record-btn`, `.stop-btn`, `.status-text`,
    hidden `input.media-file-input[name="response_media_<qi_id>"]`. The recorder script
    (`media_recorder_script.html`) uses `getUserMedia` + `MediaRecorder` and, on stop, sets
    the resulting `File` on the hidden input via `DataTransfer`. With Chromium fake devices
    this produces a real (tiny) webm. **Fallback if the fake audio stream yields an empty
    blob** (assert `files.length === 1` and `file.size > 0`): set a small file on the hidden
    input via `page.evaluate` (DataTransfer + Blob) and mark the fallback in the test name;
    do not silently pass.
  - List page (`my_questionnaire_list.html`): "Available now" / "Not available" badges,
    "Last answered:" line; when an in-progress draft exists: "In progress" badge,
    "Resume answering" button (goes to the answer page), and a form-POST
    "Answer New Questionnaire" button to `discard_questionnaire_draft` (JS
    `confirm()` dialog — accept it with Playwright; plain form post → 302 to
    `answer_url?fresh=<nonce>`).
  - Portal: `# Response History` section on the patient portal page.
- **Expected DB values (parity with the Django suite, per instrument set):**
  - q1=2.00 (Likert), q2=3.00 (Likert), q3=1 (Number), q4=None (hidden), q5=4, q6=6 (Range),
    q7='feeling ok', q8='2026-03-15', q9='08:30:00', q10='2026-03-15 09:15:00', q11=media or
    None → construct A `({q1}+{q2}+{q3})/3` = **2.00** (items_answered 3, not_answered 1),
    construct B `(({q1}+{q2})/20)*100` = **50.00** (2/0), composite Average = **26.00**.
  - With q2=4.00 and q4=2.00 answered: A = (2+4+1)/3 = **2.33** (items_answered 4).
  - Skip-logic rule per set: q4 shown only when q2 `EQUALS` `4` (coerced float compare;
    the UI posts `'4.00'`).
- **No production code changes are expected.** If a browser test exposes a real bug, stop and
  report it (or fix it in a separate, clearly-labelled commit) — do not weaken the test.
- Run everything from the repo root. One-time: `npm install --save-dev @playwright/test &&
  npx playwright install chromium`.
- Full run: `bash scripts/browser-tests/run.sh`.
- The Django suite must stay green: `venv/bin/python manage.py test promapp.tests
  patientapp.tests chaviprom` (308 tests).

### The fixture (shared by all sets)

Built by `e2e_browser_fixture` for each of five patient sets — `main`, `skip`, `draft`,
`media`, `locked` — each getting its own `Questionnaire` (so intervals are independent) but
the identical instrument shape from the Django E2E suite:

| # | Item name | type | construct | item_number | notes |
|---|---|---|---|---|---|
| 1 | Pain severity right now | Likert (0–4) | A | 1 | required |
| 2 | How often do you have pain? | Likert (0–4) | A | 2 | rule driver |
| 3 | Hours per day affected by pain | Number | A | 3 | |
| 4 | Would you recommend this treatment to others? | Likert (Yes/No) | A | 4 | hidden unless q2=4 |
| 5 | Mood today (0-10) | Range 0–10 | B | 1 | |
| 6 | Mood this week (0-10) | Range 0–10 | B | 2 | |
| 7 | Describe your pain | Text | — | — | |
| 8 | Date of your last flare-up | Date | — | — | |
| 9 | Time you took your medication | Time | — | — | |
| 10 | Date and time of your last visit | DateTime | — | — | |
| 11 | Voice note about your mood | Media | — | — | |

Construct A: equation `({q1} + {q2} + {q3}) / 3`, min 3 items. Construct B:
`(({q1} + {q2}) / 20) * 100` (`{qN}` = item_number **within the construct**), min 2 items.
Composite "Browser E2E composite": Average(A, B). Rule: q4 shown when q2 EQUALS `'4'`.
Interval: 0 s for `main`/`skip`/`draft`/`media`; `4 * 86400` s for `locked`.

---

### Task 1: Infrastructure (Playwright install, config, fixture + query commands, run.sh)

**Files:**
- Modify: `package.json` (add `@playwright/test` devDependency via npm)
- Create: `scripts/browser-tests/playwright.config.js`
- Create: `scripts/browser-tests/tests/helpers.js`
- Create: `scripts/browser-tests/run.sh`
- Create: `scripts/browser-tests/prepare_db.py` (recreates `chaviprom_browser`
  using the same Postgres credentials Django uses — repo `.env` via dotenv;
  replaces interactive `dropdb`/`createdb` CLIs; see Execution Findings)
- Create: `promapp/management/commands/e2e_browser_fixture.py`
- Create: `promapp/management/commands/e2e_browser_query.py`
- Modify: `.gitignore` (add `scripts/browser-tests/fixture.json`,
  `scripts/browser-tests/test-results/`)

**Interfaces:**
- Produces: `fixture.json` (shape in Global Constraints), helpers
  `readFixture()`, `login(page, set)`, `dbQuery(argsArray)`,
  `waitForQuestion(page, qiId)`; commands `e2e_browser_fixture`,
  `e2e_browser_query`. All later tasks consume these.

- [ ] **Step 1: Install Playwright**

Run (repo root):
```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```
Verify: `node -e "console.log(require('@playwright/test/package.json').version)"` prints a
version; `npx playwright --version` works. (Chromium download goes to
`~/.cache/ms-playwright`, not the repo.)

- [ ] **Step 2: Write `playwright.config.js`**

```js
const { defineConfig, devices } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './tests',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: 'list',
  outputDir: './test-results/artifacts',
  use: {
    baseURL: 'http://127.0.0.1:8765',
    trace: 'retain-on-failure',
    viewport: { width: 1280, height: 900 },
  },
  projects: [{
    name: 'chromium',
    use: {
      ...devices['Desktop Chrome'],
      launchOptions: {
        args: [
          '--use-fake-ui-for-media-stream',
          '--use-fake-device-for-media-stream',
        ],
      },
    },
  }],
});
```

- [ ] **Step 3: Write `tests/helpers.js`**

```js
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
  await page.goto(set.login_url);
  await page.fill('input[name="login"]', set.username);
  await page.fill('input[name="password"]', set.password);
  await Promise.all([
    page.waitForURL(`**${set.list_url}`),
    page.click('button[type="submit"], input[type="submit"]'),
  ]);
  await page.waitForSelector('text=E2E browser instrument', { timeout: 15_000 });
}

/**
 * Read-only DB assertion helper.
 * dbQuery(['--patient-questionnaire', id]) -> {final_count, in_progress_count,
 *                                              latest_final_id}
 * dbQuery(['--submission', id]) -> {responses, scores, composite, media}
 */
function dbQuery(args) {
  const out = execSync(
    ['venv/bin/python', 'manage.py', 'e2e_browser_query', ...args]
      .map(a => JSON.stringify(a)).join(' '),
    { cwd: REPO_ROOT, encoding: 'utf8' });
  return JSON.parse(out);
}

/** Wait until the question block with this qi id is the visible one. */
async function waitForQuestion(page, qiId) {
  const block = page.locator(`.question-item[data-question-id="${qiId}"]`);
  await block.waitFor({ state: 'visible' });
  return block;
}

module.exports = { readFixture, login, dbQuery, waitForQuestion, REPO_ROOT };
```

(Note: the questionnaire name in the fixture is `E2E browser instrument` — see Step 4; the
helper asserts that text after login to prove we are on the list page.)

- [ ] **Step 4: Write `promapp/management/commands/e2e_browser_fixture.py`**

```python
"""
Bootstrap the browser (Playwright) E2E fixture and emit fixture.json.

Creates N patient sets, each with the same 11-item instrument as
promapp/tests/test_questionnaire_submission_e2e.py, plus known login
credentials, and writes everything the specs need (URLs via reverse(),
question ids/types/options, expected scores) to a JSON file.

Read/write scope: creates rows only; safe on the dedicated
`chaviprom_browser` database that run.sh recreates each run.
"""
import json
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand
from django.urls import reverse
from allauth.account.models import EmailAddress

from patientapp.models import Institution, Patient
from promapp.models import (
    CompositeConstructScaleScoring,
    ConstructScale,
    Item,
    LikertScale,
    LikertScaleResponseOption,
    PatientQuestionnaire,
    Questionnaire,
    QuestionnaireItem,
    QuestionnaireItemRule,
)

SETS = ('main', 'skip', 'draft', 'media', 'locked')
INSTRUMENT = 'E2E browser instrument'


def build_likert(name, pairs):
    scale = LikertScale.objects.create(likert_scale_name=name)
    for value, text, order in pairs:
        LikertScaleResponseOption.objects.create(
            likert_scale=scale, option_text=text,
            option_value=value, option_order=order)
    return scale


class Command(BaseCommand):
    help = 'Bootstrap the browser E2E fixture; emit fixture.json'

    def add_arguments(self, parser):
        parser.add_argument('--base-url', default='http://127.0.0.1:8765')
        parser.add_argument('--json-out',
                            default='scripts/browser-tests/fixture.json')

    def handle(self, *args, **opts):
        password = os.environ.get('E2E_BROWSER_PASSWORD', 'e2e-browser-pw-1')
        institution = Institution.objects.create(name='Browser E2E Inst')
        sets = {}
        for name in SETS:
            sets[name] = self.build_set(name, password, institution)
        fixture = {
            'base_url': opts['base_url'],
            'expected': {
                'construct_a_q2_3': '2.00',
                'construct_b': '50.00',
                'composite': '26.00',
                'construct_a_q2_4': '2.33',
            },
            'sets': sets,
        }
        with open(opts['json_out'], 'w') as f:
            json.dump(fixture, f, indent=2)
        self.stdout.write(self.style.SUCCESS(
            f'fixture written to {opts["json_out"]}'))

    def build_set(self, name, password, institution):
        # scales (per set: keeps ids independent)
        likert_0_4 = build_likert('0-4', [
            (0, 'Never', 1), (1, 'Rarely', 2), (2, 'Sometimes', 3),
            (3, 'Often', 4), (4, 'Always', 5)])
        likert_yn = build_likert('Yes/No', [(1, 'No', 1), (2, 'Yes', 2)])
        from promapp.models import RangeScale
        range_0_10 = RangeScale.objects.create(
            range_scale_name='0-10 NRS', min_value=0, max_value=10,
            increment=1)

        construct_a = ConstructScale.objects.create(
            name=f'Pain construct ({name})', instrument_name=INSTRUMENT)
        construct_b = ConstructScale.objects.create(
            name=f'Mood construct ({name})', instrument_name=INSTRUMENT)

        items = [
            Item.objects.create(name='Pain severity right now', response_type='Likert',
                                item_number=1, likert_response=likert_0_4,
                                is_required=True),
            Item.objects.create(name='How often do you have pain?', response_type='Likert',
                                item_number=2, likert_response=likert_0_4),
            Item.objects.create(name='Hours per day affected by pain',
                                response_type='Number', item_number=3),
            Item.objects.create(name='Would you recommend this treatment to others?',
                                response_type='Likert', item_number=4,
                                likert_response=likert_yn),
            Item.objects.create(name='Mood today (0-10)', response_type='Range',
                                item_number=1, range_response=range_0_10),
            Item.objects.create(name='Mood this week (0-10)', response_type='Range',
                                item_number=2, range_response=range_0_10),
            Item.objects.create(name='Describe your pain', response_type='Text'),
            Item.objects.create(name='Date of your last flare-up',
                                response_type='Date'),
            Item.objects.create(name='Time you took your medication',
                                response_type='Time'),
            Item.objects.create(name='Date and time of your last visit',
                                response_type='DateTime'),
            Item.objects.create(name='Voice note about your mood',
                                response_type='Media'),
        ]
        for i in (0, 1, 2, 3):
            items[i].construct_scale.add(construct_a)
        for i in (4, 5):
            items[i].construct_scale.add(construct_b)

        construct_a.scale_equation = '({q1} + {q2} + {q3}) / 3'
        construct_a.minimum_number_of_items = 3
        construct_a.save()
        construct_b.scale_equation = '(({q1} + {q2}) / 20) * 100'
        construct_b.minimum_number_of_items = 2
        construct_b.save()
        composite = CompositeConstructScaleScoring.objects.create(
            composite_construct_scale_name=f'Browser E2E composite ({name})',
            scoring_type='Average')
        composite.construct_scales.add(construct_a, construct_b)

        interval = 4 * 86400 if name == 'locked' else 0
        questionnaire = Questionnaire.objects.create(
            name=INSTRUMENT,
            questionnaire_answer_interval=interval,
            questionnaire_order=1)
        qis = []
        for n, item in enumerate(items, start=1):
            qis.append(QuestionnaireItem.objects.create(
                questionnaire=questionnaire, question_number=n, item=item))
        QuestionnaireItemRule.objects.create(
            questionnaire_item=qis[3], dependent_item=qis[1],
            operator='EQUALS', comparison_value='4', rule_order=1)

        User = get_user_model()
        username = f'{name}_browser'
        user = User.objects.create_user(
            username=username, email=f'{name}_browser@example.com',
            password=password)
        EmailAddress.objects.create(user=user, email=f'{name}_browser@example.com',
                                    primary=True, verified=True)
        patient = Patient.objects.create(
            institution=institution, user=user, name=f'Browser {name}',
            patient_id=f'PID-BROWSER-{name.upper()}', age=42, gender='Male')
        for codename in ('view_patientquestionnaire',
                         'add_questionnaireitemresponse',
                         'add_questionnairesubmission'):
            user.user_permissions.add(Permission.objects.get(
                codename=codename, content_type__app_label='promapp'))
        patient_questionnaire = PatientQuestionnaire.objects.create(
            patient=patient, questionnaire=questionnaire,
            display_questionnaire=True)

        questions = []
        for qi, item in zip(qis, items):
            entry = {'number': qi.question_number, 'qi_id': str(qi.id),
                     'type': item.response_type}
            if item.response_type == 'Likert':
                entry['options'] = [
                    {'value': str(o.option_value), 'text': o.option_text}
                    for o in item.likert_response.likertscaleresponseoption_set.all()
                    .order_by('option_order')]
            if qi.question_number == 4:
                entry['rule'] = {'dependent_qi_id': str(qis[1].id),
                                 'operator': 'EQUALS', 'value': '4'}
            questions.append(entry)

        return {
            'username': username,
            'password': password,
            'login_url': reverse('patient_login'),
            'list_url': reverse('my_questionnaire_list'),
            'answer_url': reverse('questionnaire_response',
                                  args=[patient_questionnaire.id]),
            'portal_url': reverse('patient_portal'),
            'pq_id': str(patient_questionnaire.id),
            'questions': questions,
        }
```

(Notes: `Patient` is created the same way as `make_patient` in
`promapp/tests/test_questionnaire_drafts.py`; `preferred_language` defaults to
`LANGUAGE_CODE` (en-gb), so all URLs carry the `/en-gb/` prefix that `reverse()`
emits — the specs use the URLs verbatim.)

- [ ] **Step 5: Write `promapp/management/commands/e2e_browser_query.py`**

```python
"""
Read-only JSON queries used by the browser (Playwright) E2E specs to assert
server-side state. Never writes anything.

Usage:
  manage.py e2e_browser_query --patient-questionnaire <pq_uuid>
  manage.py e2e_browser_query --submission <submission_uuid>
"""
import json

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from promapp.models import (
    PatientQuestionnaire,
    QuestionnaireConstructScore,
    QuestionnaireConstructScoreComposite,
    QuestionnaireItemResponse,
    QuestionnaireSubmission,
    SubmissionStateChoices,
)


class Command(BaseCommand):
    help = 'Read-only JSON queries for the browser E2E suite'

    def add_arguments(self, parser):
        parser.add_argument('--patient-questionnaire')
        parser.add_argument('--submission')

    def handle(self, *args, **opts):
        if opts['submission']:
            sub = QuestionnaireSubmission.objects.get(pk=opts['submission'])
            responses = {}
            media = {}
            for row in QuestionnaireItemResponse.objects.filter(
                    questionnaire_submission=sub):
                key = str(row.questionnaire_item_id)
                responses[key] = row.response_value
                if row.response_media:
                    media[key] = {
                        'name': row.response_media.name,
                        'exists': default_storage.exists(
                            row.response_media.name),
                        'size': (default_storage
                                 .size(row.response_media.name)
                                 if default_storage.exists(
                                     row.response_media.name) else None),
                    }
            scores = [{
                'construct': s.construct.name,
                'score': str(s.score) if s.score is not None else None,
                'items_answered': s.items_answered,
                'items_not_answered': s.items_not_answered,
            } for s in QuestionnaireConstructScore.objects.filter(
                questionnaire_submission=sub)]
            composite = [{
                'name': c.composite_construct_scale.composite_construct_scale_name,
                'score': str(c.score) if c.score is not None else None,
            } for c in QuestionnaireConstructScoreComposite.objects.filter(
                questionnaire_submission=sub)]
            result = {'responses': responses, 'scores': scores,
                      'composite': composite, 'media': media,
                      'state': sub.submission_state}
        elif opts['patient_questionnaire']:
            pq = PatientQuestionnaire.objects.get(pk=opts['patient_questionnaire'])
            finals = list(QuestionnaireSubmission.objects.filter(
                patient_questionnaire=pq,
                submission_state=SubmissionStateChoices.FINAL)
                .order_by('submission_date'))
            in_progress = list(QuestionnaireSubmission.objects.filter(
                patient_questionnaire=pq,
                submission_state=SubmissionStateChoices.IN_PROGRESS))
            result = {
                'final_count': len(finals),
                'in_progress_count': len(in_progress),
                'in_progress_ids': [str(s.id) for s in in_progress],
                'latest_final_id': str(finals[-1].id) if finals else None,
            }
        else:
            self.stderr.write('Provide --patient-questionnaire or --submission')
            raise SystemExit(2)
        self.stdout.write(json.dumps(result))
```

- [ ] **Step 6: Write `run.sh`**

```bash
#!/usr/bin/env bash
# Hermetic browser-E2E run: fresh DB, fixture, dev server, Playwright.
set -euo pipefail
cd "$(dirname "$0")/../../"   # repo root

DB=chaviprom_browser
PORT=8765
export DJANGO_DATABASE_NAME=$DB

echo "== preparing dedicated database ($DB) =="
venv/bin/python scripts/browser-tests/prepare_db.py
venv/bin/python manage.py migrate --no-input

echo "== bootstrapping fixture =="
venv/bin/python manage.py e2e_browser_fixture \
  --base-url "http://127.0.0.1:$PORT" \
  --json-out scripts/browser-tests/fixture.json

echo "== starting dev server =="
venv/bin/python manage.py runserver "127.0.0.1:$PORT" --noreload \
  > /tmp/chavi_browser_server.log 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT

for _ in $(seq 1 60); do
  if curl -s -o /dev/null "http://127.0.0.1:$PORT/"; then break; fi
  sleep 0.5
done

echo "== running playwright =="
status=0
( cd scripts/browser-tests && npx playwright test ) || status=$?
kill $SERVER_PID 2>/dev/null || true
trap - EXIT
exit $status
```

Run: `chmod +x scripts/browser-tests/run.sh`

- [ ] **Step 7: Verify the commands work standalone**

```bash
DJANGO_DATABASE_NAME=chaviprom_browser venv/bin/python manage.py e2e_browser_fixture \
  --json-out /tmp/fixture_probe.json
DJANGO_DATABASE_NAME=chaviprom_browser venv/bin/python manage.py e2e_browser_query \
  --patient-questionnaire "$(python3 -c "import json;print(json.load(open('/tmp/fixture_probe.json'))['sets']['main']['pq_id'])")"
```
Expected: fixture JSON contains 5 sets; query prints `{"final_count": 0, ...}`.
(Clean up the probe DB afterwards: `dropdb --if-exists chaviprom_browser`.)

- [ ] **Step 8: Commit**

```bash
git add package.json package-lock.json scripts/browser-tests playwright.config.js \
  promapp/management .gitignore
git commit -m "test(browser): Playwright E2E infrastructure (fixture/query commands, run.sh, config)"
```

---

### Task 2: Spec 01 — real login flow

**Files:**
- Create: `scripts/browser-tests/tests/01-auth.spec.js`

**Interfaces:** Consumes Task 1 (`readFixture`, `login`).

- [ ] **Step 1: Write the spec**

```js
const { test, expect } = require('@playwright/test');
const { readFixture, login } = require('./helpers');

test.describe('patient login', () => {
  test('wrong password shows an error and stays on the login page', async ({ page }) => {
    const fixture = readFixture();
    const set = fixture.sets.main;
    await page.goto(set.login_url);
    await page.fill('input[name="login"]', set.username);
    await page.fill('input[name="password"]', 'definitely-wrong-password');
    await page.click('button[type="submit"], input[type="submit"]');
    await expect(page).toHaveURL(`**${set.login_url}**`);
    // allauth renders the field error in a red div (templates/account/login.html)
    await expect(page.locator('div.text-red-600').first()).toBeVisible();
  });

  test('valid credentials land on the My Questionnaires list', async ({ page }) => {
    const fixture = readFixture();
    const set = fixture.sets.main;
    await login(page, set);
    await expect(page).toHaveURL(`**${set.list_url}**`);
    await expect(page.locator('text=E2E browser instrument')).toBeVisible();
    await expect(page.locator('text=Available now')).toBeVisible();
    await expect(page.locator('text=Answer Questionnaire')).toBeVisible();
  });
});
```

- [ ] **Step 2: Run**

Run: `bash scripts/browser-tests/run.sh` (first full infrastructure pass)
Expected: both tests PASS. If the login template's submit button selector
differs, adjust the selector (do not change the assertions on URL/text).

- [ ] **Step 3: Commit**

```bash
git add scripts/browser-tests/tests/01-auth.spec.js
git commit -m "test(browser): spec 01 — real allauth login (error + success paths)"
```

---

### Task 3: Spec 02 — full answer flow through the real UI (happy path)

**Files:**
- Create: `scripts/browser-tests/tests/02-answer-flow.spec.js`

**Interfaces:** Consumes Task 1 helpers; fixture set `main`.

- [ ] **Step 1: Write the spec**

```js
const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.main;
// helper lookups by question number
const q = (n) => set.questions.find(x => x.number === n);

/** Click the Likert radio whose stringified-decimal value is given. */
async function pickLikert(page, question, value) {
  await page.click(
    `.question-item[data-question-id="${question.qi_id}"] ` +
    `input[type="radio"][value="${value}"]`);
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

test('answer all eleven questions via the UI; scores land in the DB',
  async ({ page }) => {
    await login(page, set);
    await page.goto(set.answer_url);

    // UI chrome: autosave indicator + progress
    await expect(page.locator('#draft-autosave-label'))
      .toContainText('Your answers are saved automatically as you go');
    await expect(page.locator('#current-question-number')).toHaveText('1');
    await waitForQuestion(page, q(1).qi_id);

    // q1 Likert = 2.00 (Sometimes) -> auto-advance to q2
    await pickLikert(page, q(1), '2.00');
    await waitForQuestion(page, q(2).qi_id);
    await expect(page.locator('#current-question-number')).toHaveText('2');

    // q2 Likert = 3.00 (Often) -> q4's rule fails, auto-advance skips it
    await pickLikert(page, q(2), '3.00');
    await expect(page.locator(
      `.question-item[data-question-id="${q(4).qi_id}"]`)).not.toBeVisible();
    await waitForQuestion(page, q(3).qi_id);
    await expect(page.locator('#current-question-number')).toHaveText('3');

    // q3 Number = 1 -> auto-advance to q4's slot -> q4 hidden -> q5
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');
    await waitForQuestion(page, q(5).qi_id);
    await expect(page.locator('#current-question-number')).toHaveText('5');

    // q5/q6 Range
    await setRange(page, q(5), '4');
    await waitForQuestion(page, q(6).qi_id);
    await setRange(page, q(6), '6');
    await waitForQuestion(page, q(7).qi_id);

    // q7 Text
    await page.fill(`textarea[name="response_${q(7).qi_id}"]`, 'feeling ok');
    await waitForQuestion(page, q(8).qi_id);

    // q8 Date via component boxes (explicit Next: dt parts do not
    // auto-advance until the component marks the answer complete)
    const q8 = q(8);
    await page.fill(`input[name="response_${q8.qi_id}_day"]`, '15');
    await page.fill(`input[name="response_${q8.qi_id}_month"]`, '03');
    await page.fill(`input[name="response_${q8.qi_id}_year"]`, '2026');
    await page.click(
      `.question-item[data-question-id="${q8.qi_id}"] .next-btn`);
    await waitForQuestion(page, q(9).qi_id);

    // q9 Time
    const q9 = q(9);
    await page.fill(`input[name="response_${q9.qi_id}_hour"]`, '08');
    await page.fill(`input[name="response_${q9.qi_id}_minute"]`, '30');
    await page.click(
      `.question-item[data-question-id="${q9.qi_id}"] .next-btn`);
    await waitForQuestion(page, q(10).qi_id);

    // q10 DateTime
    const q10 = q(10);
    await page.fill(`input[name="response_${q10.qi_id}_day"]`, '15');
    await page.fill(`input[name="response_${q10.qi_id}_month"]`, '03');
    await page.fill(`input[name="response_${q10.qi_id}_year"]`, '2026');
    await page.fill(`input[name="response_${q10.qi_id}_hour"]`, '09');
    await page.fill(`input[name="response_${q10.qi_id}_minute"]`, '15');
    await page.click(
      `.question-item[data-question-id="${q10.qi_id}"] .next-btn`);
    await waitForQuestion(page, q(11).qi_id);

    // q11 Media: no recording this run -> skip straight to submit
    await page.click(
      `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`);
    await expect(page.locator('#thank-you-section')).toBeVisible();

    // Final submit: fetch POST -> redirect to the list
    await Promise.all([
      page.waitForURL(`**${set.list_url}**`),
      page.click('#submit-btn'),
    ]);
    await expect(page.locator('text=Last answered')).toBeVisible();

    // ---- server-side truth ------------------------------------------------
    const pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.final_count).toBe(1);
    expect(pq.in_progress_count).toBe(0);
    const sub = dbQuery(['--submission', pq.latest_final_id]);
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
    expect(sub.scores.find(s => /Pain construct/.test(s.construct)).score)
      .toBe(fixture.expected.construct_a_q2_3);
    const scoreA = sub.scores.find(s => /Pain construct/.test(s.construct));
    expect(scoreA.items_answered).toBe(3);
    expect(scoreA.items_not_answered).toBe(1);
    expect(sub.scores.find(s => /Mood construct/.test(s.construct)).score)
      .toBe(fixture.expected.construct_b);
    expect(sub.composite[0].score).toBe(fixture.expected.composite);
  });
```

- [ ] **Step 2: Run**

Run: `bash scripts/browser-tests/run.sh`
Expected: spec 02 PASSES (specs 01 too). If a step stalls, the trace under
`test-results/` is the first thing to inspect; the assertions are the contract —
fix selectors/timing, not expectations.

- [ ] **Step 3: Commit**

```bash
git add scripts/browser-tests/tests/02-answer-flow.spec.js
git commit -m "test(browser): spec 02 — full 11-question UI answer flow with skip and exact DB/score assertions"
```

---

### Task 4: Spec 03 — skip logic visible in the UI (q2=Always shows q4)

**Files:**
- Create: `scripts/browser-tests/tests/03-skip-visible.spec.js`

**Interfaces:** Consumes Task 1; fixture set `skip`.

- [ ] **Step 1: Write the spec**

```js
const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.skip;
const q = (n) => set.questions.find(x => x.number === n);

test('q2=Always reveals q4; answering it stores 2.00 and A scores 2.33',
  async ({ page }) => {
    await login(page, set);
    await page.goto(set.answer_url);

    // q1 = Sometimes (2.00)
    await page.click(
      `.question-item[data-question-id="${q(1).qi_id}"] ` +
      'input[type="radio"][value="2.00"]');
    await waitForQuestion(page, q(2).qi_id);

    // q2 = Always (4.00) -> q4's rule passes -> q4 is the next visible question
    await page.click(
      `.question-item[data-question-id="${q(2).qi_id}"] ` +
      'input[type="radio"][value="4.00"]');
    await waitForQuestion(page, q(3).qi_id);
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');

    // q4 now visible (rule passed)
    await waitForQuestion(page, q(4).qi_id);
    await expect(page.locator(
      `.question-item[data-question-id="${q(4).qi_id}"]`)).toBeVisible();
    await expect(page.locator('#current-question-number')).toHaveText('4');
    // answer Yes (2.00)
    await page.click(
      `.question-item[data-question-id="${q(4).qi_id}"] ` +
      'input[type="radio"][value="2.00"]');
    await waitForQuestion(page, q(5).qi_id);

    // finish the minimum needed for scores, skip the rest
    await page.evaluate(([qi5, qi6]) => {
      for (const [qi, v] of [[qi5, '4'], [qi6, '6']]) {
        const el = document.querySelector(
          `.question-item[data-question-id="${qi}"] input[type="range"]`);
        el.value = v;
      }
    }, [q(5).qi_id, q(6).qi_id]);
    for (let n = 5; n <= 10; n++) {
      await page.click(
        `.question-item[data-question-id="${q(n).qi_id}"] .next-btn`);
    }
    await page.click(
      `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`);
    await Promise.all([
      page.waitForURL(`**${set.list_url}**`),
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
```

- [ ] **Step 2: Run**

Run: `bash scripts/browser-tests/run.sh`
Expected: PASS. (The range values set without a `change` event in the loop
above are irrelevant — only q1–q4 drive the assertions; q5/q6 are set via
direct value assignment before the skip loop, and the form reads the input
values on submit.)

- [ ] **Step 3: Commit**

```bash
git add scripts/browser-tests/tests/03-skip-visible.spec.js
git commit -m "test(browser): spec 03 — rule-revealed question answered through the UI (A=2.33)"
```

---

### Task 5: Spec 04 — autosave, draft resume, start-over, finalization

**Files:**
- Create: `scripts/browser-tests/tests/04-draft-resume.spec.js`

**Interfaces:** Consumes Task 1; fixture set `draft`.

- [ ] **Step 1: Write the spec**

```js
const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.draft;
const q = (n) => set.questions.find(x => x.number === n);

test('autosave creates an in-progress attempt; resume prefill; start-over; final',
  async ({ page }) => {
    // accept the start-over confirm() dialog everywhere
    page.on('dialog', d => d.accept());

    await login(page, set);
    await page.goto(set.answer_url);

    // Answer q1 only (Sometimes), let the 1.5 s debounce fire
    await page.click(
      `.question-item[data-question-id="${q(1).qi_id}"] ` +
      'input[type="radio"][value="2.00"]');
    await waitForQuestion(page, q(2).qi_id);
    await expect(page.locator('#draft-status'),
      'autosave lands: "Saving…" then "Auto-saved <time>"')
      .toContainText(/Auto-saved \d{1,2}:\d{2}/, { timeout: 15_000 });

    // server: one in-progress, no final, no scores
    let pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.in_progress_count).toBe(1);
    expect(pq.final_count).toBe(0);

    // list shows the In-progress state
    await page.goto(set.list_url);
    await expect(page.locator('text=In progress')).toBeVisible();
    await expect(page.locator('text=Resume answering')).toBeVisible();

    // resume -> lands on the LAST ANSWERED question (q1) pre-filled
    await page.click('text=Resume answering');
    await waitForQuestion(page, q(1).qi_id);
    await expect(page.locator(
      `.question-item[data-question-id="${q(1).qi_id}"] ` +
      'input[type="radio"][value="2.00"]')).toBeChecked();

    // start over (discard) -> fresh attempt, answer cleared. The button
    // lives in the form POSTing to .../draft/discard/; select it there so
    // the selector never collides with the note text.
    await page.goto(set.list_url);
    await page.locator('form[action*="discard"]').locator(
      'button[type="submit"], input[type="submit"]').click();
    await page.waitForURL(`**${set.answer_url}**`);
    await waitForQuestion(page, q(1).qi_id);
    await expect(page.locator(
      `.question-item[data-question-id="${q(1).qi_id}"] ` +
      'input[type="radio"][value="2.00"]')).not.toBeChecked();
    pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.in_progress_count).toBe(0);
    expect(pq.final_count).toBe(0);

    // answer the happy path and finalize
    await page.click(
      `.question-item[data-question-id="${q(1).qi_id}"] ` +
      'input[type="radio"][value="2.00"]');
    await waitForQuestion(page, q(2).qi_id);
    await page.click(
      `.question-item[data-question-id="${q(2).qi_id}"] ` +
      'input[type="radio"][value="3.00"]');
    await waitForQuestion(page, q(3).qi_id);
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');
    await waitForQuestion(page, q(5).qi_id);   // q4 hidden (q2=Often)
    for (const [n, v] of [[5, '4'], [6, '6']]) {
      await page.evaluate(([qi, val]) => {
        const el = document.querySelector(
          `.question-item[data-question-id="${qi}"] input[type="range"]`);
        el.value = val;
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }, [q(n).qi_id, v]);
      await page.click(
        `.question-item[data-question-id="${q(n).qi_id}"] .next-btn`);
    }
    for (let n = 7; n <= 10; n++) {
      await page.click(
        `.question-item[data-question-id="${q(n).qi_id}"] .next-btn`);
    }
    await page.click(
      `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`);
    await Promise.all([
      page.waitForURL(`**${set.list_url}**`),
      page.click('#submit-btn'),
    ]);

    // exactly ONE final; the discarded attempt is gone; A = 2.00
    pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.final_count).toBe(1);
    expect(pq.in_progress_count).toBe(0);
    const sub = dbQuery(['--submission', pq.latest_final_id]);
    expect(sub.responses[q(1).qi_id]).toBe('2.00');
    expect(sub.scores.find(s => /Pain construct/.test(s.construct)).score)
      .toBe(fixture.expected.construct_a_q2_3);
    expect(sub.scores.length).toBe(2);   // once-only scoring, both constructs
  });
```

- [ ] **Step 2: Run**

Run: `bash scripts/browser-tests/run.sh`
Expected: PASS. Timing note: if `#draft-status` flaps, raise the poll timeout
(don't shorten the debounce).

- [ ] **Step 3: Commit**

```bash
git add scripts/browser-tests/tests/04-draft-resume.spec.js
git commit -m "test(browser): spec 04 — autosave indicator, resume prefill, start-over, single final with scores"
```

---

### Task 6: Spec 05 — media recording with a fake device

**Files:**
- Create: `scripts/browser-tests/tests/05-media.spec.js`

**Interfaces:** Consumes Task 1; fixture set `media`; fake media device flags
from the Playwright config.

- [ ] **Step 1: Write the spec**

```js
const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.media;
const q = (n) => set.questions.find(x => x.number === n);

test('record a (fake) audio note on q11; it uploads with the submission',
  async ({ page, context }) => {
  await context.grantPermissions(
    ['microphone', 'camera'], { origin: fixture.base_url });
  await login(page, set);
  await page.goto(set.answer_url);

  // walk straight to the last question (unanswered items are fine)
  for (let n = 1; n <= 10; n++) {
    await waitForQuestion(page, q(n).qi_id);
    await page.click(
      `.question-item[data-question-id="${q(n).qi_id}"] .next-btn`);
  }
  await waitForQuestion(page, q(11).qi_id);

  const container = page.locator(
    `.media-recorder-container[data-question-id="${q(11).qi_id}"]`);
  await expect(container.locator('.record-btn')).toBeVisible();

  // record ~2 s of the synthetic stream, then stop
  await container.locator('.record-btn').click();
  await page.waitForTimeout(2_000);
  await container.locator('.stop-btn').click();

  // the hidden form input now carries a File (size > 0)
  const fileInput = container.locator('.media-file-input');
  await expect.poll(async () => (await fileInput.evaluate(el => {
    const f = el.files && el.files[0];
    return f ? f.size : 0;
  })), { timeout: 15_000 }).toBeGreaterThan(0);
  const size = await fileInput.evaluate(el => {
    const f = el.files && el.files[0];
    return f ? f.size : 0;
  });
  if (size === 0) {
    // Documented fallback: the fake audio stream produced an empty blob.
    // Attach a small file directly so the form/upload path is still tested.
    await fileInput.evaluate(el => {
      const file = new File([new Uint8Array(2048)], 'fallback.webm',
        { type: 'audio/webm' });
      const dt = new DataTransfer();
      dt.items.add(file);
      el.files = dt.files;
      el.dispatchEvent(new Event('change', { bubbles: true }));
    });
    console.log('browser-e2e: media fallback branch (empty fake-audio blob)');
  }

  // submit from the last question (skip-to-submit sits on the question
  // block, which contains the recorder container)
  await page.locator(
    `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`
  ).click();
  await Promise.all([
    page.waitForURL(`**${set.list_url}**`),
    page.click('#submit-btn'),
  ]);

  // server: the media file exists on disk and is linked to the row
  const pq = dbQuery(['--patient-questionnaire', set.pq_id]);
  expect(pq.final_count).toBe(1);
  const sub = dbQuery(['--submission', pq.latest_final_id]);
  const media = sub.media[q(11).qi_id];
  expect(media).toBeTruthy();
  expect(media.exists).toBe(true);
  expect(media.size).toBeGreaterThan(0);
  // only the media item was answered -> no construct can score
  const scoreA = sub.scores.find(s => /Pain construct/.test(s.construct));
  expect(scoreA.score).toBeNull();
});
```

- [ ] **Step 2: Run**

Run: `bash scripts/browser-tests/run.sh`
Expected: PASS. If the recorder UI surfaces a permission error in the page
(log it in the failure output), check the fake-device flags are in effect
(`context` permissions + launch args); the fallback branch must only run when
the blob is empty, and the run output must show which branch ran (add a
`console.log` in the fallback).

- [ ] **Step 3: Commit**

```bash
git add scripts/browser-tests/tests/05-media.spec.js
git commit -m "test(browser): spec 05 — media recorder (fake device) end-to-end through submission"
```

---

### Task 7: Spec 06 — interval lockout and portal response history

**Files:**
- Create: `scripts/browser-tests/tests/06-interval-portal.spec.js`

**Interfaces:** Consumes Task 1; fixture set `locked` (4-day interval).

- [ ] **Step 1: Write the spec**

```js
const { test, expect } = require('@playwright/test');
const { readFixture, login, dbQuery, waitForQuestion } = require('./helpers');

const fixture = readFixture();
const set = fixture.sets.locked;
const q = (n) => set.questions.find(x => x.number === n);

test('final submission locks the questionnaire; portal shows history',
  async ({ page }) => {
    await login(page, set);
    await page.goto(set.answer_url);

    // minimal answers for both constructs, then submit
    await page.click(
      `.question-item[data-question-id="${q(1).qi_id}"] ` +
      'input[type="radio"][value="2.00"]');
    await waitForQuestion(page, q(2).qi_id);
    await page.click(
      `.question-item[data-question-id="${q(2).qi_id}"] ` +
      'input[type="radio"][value="3.00"]');
    await waitForQuestion(page, q(3).qi_id);
    await page.fill(
      `input[type="number"][name="response_${q(3).qi_id}"]`, '1');
    await waitForQuestion(page, q(5).qi_id);
    for (const [n, v] of [[5, '4'], [6, '6']]) {
      await page.evaluate(([qi, val]) => {
        const el = document.querySelector(
          `.question-item[data-question-id="${qi}"] input[type="range"]`);
        el.value = val;
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }, [q(n).qi_id, v]);
      await page.click(
        `.question-item[data-question-id="${q(n).qi_id}"] .next-btn`);
    }
    for (let n = 7; n <= 10; n++) {
      await page.click(
        `.question-item[data-question-id="${q(n).qi_id}"] .next-btn`);
    }
    await page.click(
      `.question-item[data-question-id="${q(11).qi_id}"] .skip-to-submit-btn`);
    await Promise.all([
      page.waitForURL(`**${set.list_url}**`),
      page.click('#submit-btn'),
    ]);
    await expect(page.locator('text=Last answered')).toBeVisible();

    // locked: navigating back to the answer page bounces to the list
    await page.goto(set.answer_url);
    await expect(page).toHaveURL(`**${set.list_url}**`);
    await expect(page.locator('text=Not available')).toBeVisible();

    // portal: response history with the instrument
    await page.goto(set.portal_url);
    await expect(page.locator('text=Response History')).toBeVisible();
    await expect(page.locator('text=E2E browser instrument')).toBeVisible();

    // server state
    const pq = dbQuery(['--patient-questionnaire', set.pq_id]);
    expect(pq.final_count).toBe(1);
    const sub = dbQuery(['--submission', pq.latest_final_id]);
    expect(sub.scores.find(s => /Pain construct/.test(s.construct)).score)
      .toBe(fixture.expected.construct_a_q2_3);
    expect(sub.scores.find(s => /Mood construct/.test(s.construct)).score)
      .toBe(fixture.expected.construct_b);
    expect(sub.composite[0].score).toBe(fixture.expected.composite);
  });
```

- [ ] **Step 2: Run**

Run: `bash scripts/browser-tests/run.sh`
Expected: all six specs PASS.

- [ ] **Step 3: Commit**

```bash
git add scripts/browser-tests/tests/06-interval-portal.spec.js
git commit -m "test(browser): spec 06 — interval lockout redirect, Not available badge, portal history"
```

---

### Task 8: Full-suite stability, regression, docs

**Files:**
- Create: `scripts/browser-tests/README.md`
- Modify: `docs/source/developer/` (add a short "Browser E2E tests" section to
  the installation or a new page, mirroring the existing doc style)

**Interfaces:** Consumes everything.

- [ ] **Step 1: Run the whole browser suite twice (isolation)**

Run: `bash scripts/browser-tests/run.sh` twice, back to back.
Expected: both runs fully green (fresh DB per run; no leaked state; no port
collisions). If the second run complains the port is in use, the server from
run 1 was not reaped — fix the trap/kill in `run.sh`, do not work around it.

- [ ] **Step 2: Django regression**

Run: `venv/bin/python manage.py test promapp.tests patientapp.tests chaviprom`
Expected: 308 tests, all pass (the new management commands must not break the
Django suite or `manage.py check`).

- [ ] **Step 3: Write `scripts/browser-tests/README.md`**

Contents (concrete, matching reality):
- Purpose: real-browser E2E for the patient questionnaire submission UI
  (complements the Django test-client suite and the jsdom js-tests).
- One-time setup: `npm install --save-dev @playwright/test`,
  `npx playwright install chromium`.
- Run: `bash scripts/browser-tests/run.sh` (recreates `chaviprom_browser`
  DB, bootstraps, serves on :8765, runs specs).
- Spec inventory table (01 auth … 06 interval/portal, one line each).
- Troubleshooting: traces in `scripts/browser-tests/test-results/`
  (`npx playwright show-trace <file>`), server log
  `/tmp/chavi_browser_server.log`, fake-media fallback behaviour.
- Env: `E2E_BROWSER_PASSWORD` (default `e2e-browser-pw-1`, test-only DB).

- [ ] **Step 4: Add the developer-docs section**

A short page/section (e.g. `docs/source/developer/browser_e2e_tests.rst`,
linked from the developer toctree if one exists) with the same run
instructions, kept consistent with the README (README is source of truth;
the rst page points to it). Build check: `cd docs && venv/bin/python
-m sphinx -b html source build` (or the project's existing build command)
must stay clean.

- [ ] **Step 5: Final commit**

```bash
git add scripts/browser-tests/README.md docs/source/developer/
git commit -m "docs: browser E2E test suite (run guide + developer docs)"
```

---

## Notes for the executor

- **Why a dedicated DB + bootstrap command:** the specs need known credentials,
  known `qi_id`s and known expected scores; `reverse()` in the bootstrap keeps
  URLs locale-prefix-correct; a fresh DB per run makes the suite order-stable
  and safe to run repeatedly.
- **Why `e2e_browser_query` is a management command (not a test endpoint in
  production views):** no production surface area is added for testability;
  the command is read-only and lives in `promapp/management/commands/`
  alongside test tooling, never wired into `urls.py`.
- **Auto-advance vs explicit Next:** auto-advance fires on `change` with a
  non-empty value and is rule-aware; `.next-btn` is not. The specs use
  auto-advance for Likert/Number and explicit `.next-btn` for temporal boxes
  (the dt component controls when those advance) — this mirrors how a patient
  actually moves through the form.
- **`#current-question-number` reports DOM index+1, not the question number
  of the visible question** (they coincide until a rule hides a question;
  after q3 it shows 5 while the visible question is "5" — in this fixture
  question_number == DOM position, so the values match; assert on the qi_id
  visibility as the primary contract).
- **Likert values are stringified decimals** (`value="2.00"`) — see the Django
  suite's grounding; the UI posts exactly what the radios carry.
- **Composite/score semantics** (once-only scoring, stored-rounded composite
  inputs, missing=0) are pinned in the Django suite; the browser suite reuses
  the same expected values.
- **Do not change production code to make a test pass** unless the test
  reveals a genuine bug; if it does, fix production in a separate,
  clearly-labelled commit and say so in the commit message.

---

## Execution Findings (plan vs. reality, all corrections committed)

The suite was executed inline (commits `f797165` → `7a35e49` + spec 06). The
production code was never changed; the test code diverged from the plan where
the plan's assumptions were wrong:

1. **DB preparation** — `dropdb`/`createdb` CLIs prompted for a password the
   shell did not have. Replaced by `scripts/browser-tests/prepare_db.py`,
   which recreates `chaviprom_browser` with the same Postgres credentials
   Django itself uses (repo `.env` via `dotenv`; host=localhost, user=postgres).
   `run.sh` calls it instead of the CLIs.
2. **URL assertions** — Playwright's glob `**` cannot match zero path
   segments, so `**/en-gb/.../**` never matched the URL it described. All
   URL assertions use exact `base_url + path` strings; the start-over
   redirect (`answer_url?fresh=<nonce>`) uses a prefix match. Playwright
   1.65 passes a `URL` object (not string) to `waitForURL` predicates —
   use `String(url)`.
3. **Likert options** — the radio inputs are `sr-only` (visually hidden,
   `peer`-styled by the option card); clicking the hidden input is
   intercepted by the card and never lands. Click the visible card:
   `.option-content[data-value="<stringified decimal>"]` (inside the
   wrapping `<label>`, so the radio toggles natively and `change` fires).
4. **Date/time advancement** — the dt component auto-advances on its own:
   Date questions advance the moment the year box becomes complete and
   valid; Time/DateTime (seconds left blank) advance on `focusout` from
   the box group. Clicking `.next-btn` on a *valid-but-not-ready* time
   double-advances (focusout advance + click-handler advance). The specs
   therefore click the neutral `.question-number-display` badge (a
   no-handler element outside the dt container) to produce exactly one
   focusout. Unanswered dt questions are skipped with `.next-btn` safely
   (empty answers never trigger the focusout advance).
5. **List page controls** — "Resume answering" is an `<a>` (scoped
   selector `a:has-text(...)`) because the note paragraph also contains
   the phrase; the "Answer New Questionnaire" discard button is selected
   via its `form[action*="discard"]`. The confirm dialog is accepted with
   `page.on('dialog', d => d.accept())`.
6. **Media** — the fake Chromium audio stream produced a real non-empty
   webm; the documented DataTransfer fallback branch never ran (it stays
   in the spec as a guard).
7. **Media spec score assertion** — with only the media item answered,
   both constructs have zero valid values → `score=None` rows + a
   composite row at 0.00 (missing components treated as 0 — same
   behaviour the Django suite pins).

Result: 7 specs, 7 tests, green twice back-to-back in a fresh
`chaviprom_browser` DB (~1.8 min per full run); Django suite 308/308.
