# Browser E2E tests (Playwright)

Real-browser end-to-end tests for the **patient questionnaire submission
UI** — the layer the Django test-client suite and the jsdom js-tests
cannot reach: the one-question-at-a-time flow, auto-advance, rule-based
question hiding, the 1.5 s debounced autosave indicator, draft resume /
start-over, and media recording (via Chromium fake media devices).

The specs log in through the real allauth login form, drive the real
pages, and assert server-side state (responses, scores, media files)
through the read-only `e2e_browser_query` management command.

## One-time setup

```sh
# from the repo root
npm install --save-dev @playwright/test
npx playwright install chromium
```

## Run

```sh
bash scripts/browser-tests/run.sh
```

`run.sh` is hermetic: it recreates the dedicated Postgres database
`chaviprom_browser` (via `prepare_db.py`, using the same credentials
Django itself reads from the repo `.env`), migrates, bootstraps the
fixture (`promapp/management/commands/e2e_browser_fixture.py` — five
patient sets, each with the 11-item instrument also used by
`promapp/tests/test_questionnaire_submission_e2e.py`), starts
`runserver` on `127.0.0.1:8765`, runs all specs, and tears the server
down. ~1.8 min per full run.

Run a single spec while a server + fixture already exist:

```sh
cd scripts/browser-tests && npx playwright test tests/02-answer-flow.spec.js
```

## Spec inventory

| Spec | Proves (UI-observable + DB-verified) |
|---|---|
| `01-auth.spec.js` | Real login: wrong password shows the field error and stays; valid credentials land on My Questionnaires |
| `02-answer-flow.spec.js` | Full 11-question answer flow — auto-advance, q4 skipped by rule (progress jumps 3→5), all response types, skip-to-submit → thank-you → submit; exact stored values, A=2.00, B=50.00, composite=26.00, once-only scoring |
| `03-skip-visible.spec.js` | q2=Always reveals q4 in the UI; answering it stores 2.00 and A=2.33 |
| `04-draft-resume.spec.js` | "Saving…" → "Auto-saved HH:MM" indicator, in-progress row (no final), "In progress" badge + Resume (lands on last answered, pre-checked), start-over (confirm dialog → `?fresh=` → cleared, draft deleted), finalization → one final with scores |
| `05-media.spec.js` | Real `MediaRecorder` with the fake Chromium audio device: record → stop → hidden input carries a File → upload with the submission → file on disk (fallback branch: attach a small file via DataTransfer if the fake blob is ever empty) |
| `06-interval-portal.spec.js` | Final submission under a 4-day interval → answer URL bounces to the list ("Not available"), portal shows Response History, exact scores |

## Troubleshooting

- **Failure traces:** `scripts/browser-tests/test-results/artifacts/`
  (playwright `retain-on-failure`); view with
  `npx playwright show-trace <trace.zip>`.
- **Server log:** `/tmp/chavi_browser_server.log`.
- **Media spec** prints `browser-e2e: media fallback branch ...` in the
  run output if the fake audio stream produced an empty blob — the test
  still passes (the upload path is exercised) but the MediaRecorder path
  was not; investigate the Chromium flags in `playwright.config.js`.
- **Port in use on the second run:** the previous server was not reaped —
  check `run.sh`'s trap/kill, do not work around it.

## Environment

- `E2E_BROWSER_PASSWORD` — fixture login password
  (default `e2e-browser-pw-1`; the `chaviprom_browser` DB is a
  throwaway test database, recreated on every run).
- `DJANGO_DATABASE_*` — from the repo `.env` (same Postgres Django uses).
