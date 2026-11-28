# Patient i18n Refresh + Patient Documentation Plan

Date: 2026-07-22 (post draft/autosave feature, post list-page redesign)

Goal:
1. Regenerate the i18n catalog(s) so **all patient-facing templates** are fully
   extracted.
2. **Check, correct, and add** the Bengali (`bn`), Hindi (`hi`), Nepali
   (`ne`), **and Dzongkha (`dz`)** translations for the patient-facing string
   set. Every **new or modified** translation is produced by a 3-subagent
   consensus (same model as the session); existing confirmed-correct
   translations are verified in place.
3. Update the **patient documentation** (`docs/source/patient/`) in
   **English only** to match the current UI (list/schedule redesign,
   autosave/draft/resume, preview/print).

---

## Findings (grounding audit)

### Locales and catalog state
- `locale/{bn,dz,hi,ne}/LC_MESSAGES/django.po` — **one shared catalog per
  locale** (staff + patient strings live in the same `django.po`).
- All four catalogs: **1,949 msgids**; approx. **247–249 empty msgstr**,
  **245–281 fuzzy** (stale auto-translations flagged for review).
- `django.mo` compiled files exist for all four; `msgfmt` is installed
  (`/usr/bin/msgfmt`), so `compilemessages` works.

### Patient-facing template set (in scope for translation QA)
41 files, ~500 `{% translate %}` tags, **~392 unique msgids**:

| Area | Files |
|---|---|
| Home page | `templates/index.html` (42 strings) |
| Base + nav | `templates/base.html`, `templates/navbar.html` (63), `templates/cotton/language_selector.html` |
| My questionnaires + schedule | `templates/promapp/my_questionnaire_list.html` (the consolidated schedule section is the "questionnaire schedule" page) |
| Preview / print | `templates/promapp/prom_review.html` (38), `prom_review_print.html` (29) |
| Questionnaire response | `templates/promapp/questionnaire_response.html` (61, incl. new autosave/resume strings), `response_fields.html`, `components/media_recorder.html` (8) |
| Patient portal | `templates/patientapp/patient_portal.html` (34), `partials/patient_portal_plots.html` (13), `partials/patient_portal_media_card.html` (13) |
| Account | all 17 `templates/account/*.html` (allauth: login, signup, password reset/change, email confirm, login-by-code, reauthenticate) |
| MFA | all `templates/mfa/**/*.html` (TOTP setup/activate/trust, recovery codes) |

Excluded (staff-only): everything under `templates/patientapp/` not listed
above, `templates/promapp/` admin/editorial templates, `templates/admin/`,
`cotton/` staff components, `global_schedule_calendar` (staff view).

### Why extraction must be whole-tree
`django.po` is shared. Running `makemessages` over only the patient files
would mark every staff string **obsolete**. Correct flow: extract the whole
project; translation work then focuses on the ~392 patient msgids.

### `makemessages` is currently broken
It crashes on `docs/build/html/_sources/developer/internationalization.rst.txt`
(Sphinx build artifact containing `{% load i18n %}`):
`SyntaxError: Translation blocks must not include other block tags`.
`docs/build` is **not** gitignored, and the project has no `setup.cfg`
`ignore_patterns`. Fix permanently with a `setup.cfg` (Django's makemessages
reads `[i18n] ignore_patterns`), fallback: CLI `-e` exclusion.

### Patient docs are stale
`docs/source/patient/` (5 files, 249 lines):
- `answering_questions.rst` describes the **old FullCalendar flow**
  ("a calendar will be shown", "yellow color shading") — the list page is now
  a consolidated schedule list; screenshots referenced are of the old UI.
  Missing: autosave, draft/resume, "In progress" badge, Start over,
  preview/print.
- `getting_started.rst` is mostly current but has typos
  ("Alterantively", "acccessed", "you caninstall").
- `patient_portal.rst`, `two-factor.rst`, `index.rst` — review pass, minor
  updates expected.
- Screenshots live in `docs/source/_static/images/`; **cannot be regenerated
  here** — text will be updated to match the UI and stale images flagged.

### Out of scope (deliberate)
- **Questionnaire item/question text**: DB-driven django-parler translations
  (Translations dashboard workflow) — separate system, untouched.
- **Staff-facing strings**: extracted, not reviewed/translated in this pass.
- **Docs translation**: English-only (user decision; Sphinx i18n is a
  separate pipeline).
- Rebuilding `docs/build` HTML (untracked build output; optional follow-up).

### Dzongkha caveat (user-approved)
`dz` joins the translation set, but Dzongkha output from an LLM is lower
confidence than bn/hi/ne. Mitigations: (a) the 3-subagent consensus still
applies, (b) the existing ~250 `dz` translations (added by a human in earlier
commits) are **verified, not replaced** — consensus translation is only used
for dz strings that are empty/fuzzy/incorrect, (c) the final report flags `dz`
for native-speaker review with higher priority than the other three.

### Consensus translation workflow (applies to every new/modified string)
- **Subagent model**: the session's own model
  (`dgx-sglang2-qwen-38-237B/RadixArk/Qwen3.8-27B-NVFP4-BF16-LMHead`),
  so all three candidates share the same capabilities/bias.
- **Batching**: worklists are split into batches (~40–60 msgids each, grouped
  by page area for context).
- **Per batch × locale**: one parallel subagent workflow with exactly 3
  tasks; each independently translates the batch (prompt: source msgid +
  surrounding UI context + existing-catalog style examples from that locale +
  "output strict JSON {msgid: translation}, no commentary") → 3 candidate
  files.
- **Merge (parent, scripted)**:
  - All 3 equal (after whitespace normalization) → adopt automatically.
  - 2 of 3 equal → adopt the majority.
  - All 3 differ → parent adjudicates (or blends) and records the choice;
    these divergent strings get an extra parent-side re-read in the target
    script before adoption.
- **Consensus scope**: new (empty/missing) and corrected (fuzzy/wrong)
  strings only. Existing translations that verify as correct are **not**
  re-generated — they stay byte-identical (no churn, respects the original
  human translators' style).
- Divergent/adjudicated counts are reported per locale.

---

## Task 1 — Fix the i18n tooling and re-extract

- Django 6.1's `makemessages` does **not** read `setup.cfg` `ignore_patterns`
  (verified in the vendored source — CLI `--ignore` only). The working
  command (documented here as canonical):
  ```bash
  venv/bin/python manage.py makemessages -l bn -l dz -l hi -l ne \
      -i "docs/build/*" -i "venv/*"
  ```
  **Both** ignores are required: `docs/build` (Sphinx `.txt` artifacts crash
  the template extractor) and `venv` (site-packages `.py` would pollute the
  catalogs with thousands of third-party msgids).
- Post-run sanity (verified):
  - 1,949 → 1,974 msgids (+25, all first-party patient/staff strings).
  - 0 obsolete entries.
  - Pre-existing `msgstr` values byte-preserved (spot-checked).
  - New draft strings present ("Resume answering", "In progress",
    "Your answers are saved automatically as you go", "Auto-saved",
    "Start over").
- **Commit 1**: `i18n: re-extract catalogs (exclude docs/build + venv) + plan`

## Task 2 — Audit script + per-locale worklists

- `venv/bin/pip install polib` (dev-only; add to `requirements` if the project
  tracks dev deps — check first).
- Throwaway script (not committed; kept in `/tmp/i18n_audit.py`):
  - Loads the 41-file patient template set; extracts literal msgids
    (properly, incl. `{% blocktrans %}` normalization).
  - For each of `bn`, `hi`, `ne`: classifies every patient msgid as
    **translated / fuzzy / empty / missing** and dumps a TSV
    (`locale, state, msgid, msgstr, source_file`).
  - Prints per-locale counts → the authoritative worklist.
- Expected starting point (from preliminary counts, to be confirmed):
  ~250 translated (to verify), ~25–30 fuzzy, ~25–30 empty per locale.

## Task 3 — Bengali (`bn`) check / correct / add

For every patient msgid in the `bn` worklist:
- **Empty/missing** → translate via 3-subagent consensus (workflow above).
- **Fuzzy** → verify against context; fix or confirm via consensus, then
  **un-fuzzy**.
- **Translated** → verify in place (rules below); only if wrong → re-translate
  via consensus.
  - placeholders/variables intact (`%s`, `%(name)s`, `{{ ... }}` are *not*
    inside msgids, but `%(...)s` from `blocktrans with` must survive);
  - no machine-translation errors, wrong case/verbosity, broken words;
  - numerals/units/brand names ("SATHI", "SAATHI", question names) handled
    consistently with existing catalog conventions;
  - HTML/`<br/>`/quotes intact where present.
- Edit `locale/bn/LC_MESSAGES/django.po` in batches; keep entry order stable.
- Re-run audit script → `bn` patient set must be **100 % non-empty, 0 fuzzy**.
- **Commit 2**: `i18n(bn): correct and complete patient-facing translations`

## Task 4 — Hindi (`hi`) — same procedure (consensus per string)

- **Commit 3**: `i18n(hi): correct and complete patient-facing translations`

## Task 5 — Nepali (`ne`) — same procedure (consensus per string)

- **Commit 4**: `i18n(ne): correct and complete patient-facing translations`

## Task 6 — Dzongkha (`dz`) — verify-first procedure

1. Verify existing `dz` translations in the patient set (most are human
   translations from earlier commits) — confirm, un-fuzzy where correct.
2. Empty/missing/incorrect strings → 3-subagent consensus, parent adjudication
   with extra care (lowest-confidence locale).
- **Commit 5**: `i18n(dz): verify existing + complete patient-facing translations`

## Task 7 — Compile + verification

- `venv/bin/python manage.py compilemessages` (msgfmt syntax-checks every
  catalog; a broken quote fails loudly).
- Coverage check (audit script): all **four** locales report 100 % patient
  msgids translated, zero fuzzy.
- Render smoke test (test client, language override):
  render in `bn`, `hi`, `ne`, `dz` and assert key translated strings appear
  (login page title, navbar labels, list-page labels, response-page autosave
  label, portal header, home hero).
- Full regression: existing suite — i18n must not break page rendering.
- Optional hardening: new test
  `promapp/tests/test_patient_i18n.py` — for ~8 canonical patient strings
  per locale, assert `translation.gettext` returns the expected value
  (guards against future catalog regressions).
- **Commit 6**: `test: patient i18n smoke coverage` (if added)

## Task 8 — Patient documentation updates (English source)

1. `answering_questions.rst` (primary):
   - Replace the stale calendar description with the current
     consolidated-schedule list (cards, status badges: Available now /
     Not available / In progress, "Answer Questionnaire" /
     "Resume answering" buttons).
   - New sections:
     - **Automatic saving** — answers save automatically as you go
       ("Saving… / Auto-saved" indicator); "Save & Continue".
     - **Resuming a questionnaire** — opening a partially answered
       questionnaire continues at your last question; works across devices;
       "In progress" badge on the list page.
     - **Starting over** — "Start over" discards the in-progress attempt
       (final submissions are never affected).
     - **Preview & print** — preview page and print view of a completed
       questionnaire.
   - Flag stale screenshots (list the image files needing re-shoot in a
     `.. note::` block; keep existing images rather than removing them).
2. `getting_started.rst`: fix typos ("Alterantively", "acccessed",
   "you caninstall"); verify registration/login/MFA sections still match.
3. `patient_portal.rst`, `two-factor.rst`, `index.rst`: review pass; minor
   corrections only.
- **Commit 7**: `docs(patient): update guides for schedule list, autosave,
  resume, preview/print`

## Task 9 — Final state

- `git diff --stat` over the whole feature: 7–8 commits.
- Working tree contains **only** the pre-existing user WIP (schedule-WIP
  hunks, `.gitignore`, `chaviprom/*`, staticfiles deletions, `docs/build`).
- Report: per-locale counts (added / corrected / confirmed / adjudicated),
  consensus statistics (auto-adopted vs adjudicated per locale),
  stale-screenshot list for the docs, and a note that native-speaker review
  is recommended before production rollout — **especially `dz`**.

---

## Resolved decisions (2026-07-22, user)

1. **Dzongkha**: included in the translation set (see caveat above).
2. **Docs**: English-only update.
3. **Account pages**: in scope (allauth + MFA).
4. **Commits**: one per locale (bn, hi, ne, dz) + tooling + docs.
5. **Translation method**: 3 subagents on the session's own model per batch,
   per-string consensus (unanimous/majority auto-adopt; divergence
   adjudicated by the parent).
