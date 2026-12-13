# WCAG 2.2 Remediation — Verification Results (Task 23)

**Date:** 2026-12-13/14
**Companion plan:** `docs/superpowers/plans/2026-12-13-patient-pages-wcag-audit-and-remediation.md`
**Pass bar (per plan):** 0 critical/serious axe violations on the five pages; 0 horizontal overflow at 320 px (and 200 % zoom proxy); focus moved/retained on every keyboard journey.

## Tooling

| Tool | Version |
|------|---------|
| Playwright (Chromium) | 1.65.2 |
| axe-core (in-page, tags `wcag2a/wcag2aa, wcag21a/wcag21aa, wcag22a/wcag22aa`) | 4.14.1 |
| pa11y (runners: htmlcs + axe, standard WCAG2AA, session-cookie login) | 10.0.0 |
| Django | 6.1.4 |
| Node | 22.19.0 |
| Dev server | `127.0.0.1:8001` (dev DB, accounts `a11y_patient` / `a11y_staff`) |

Harnesses: `/tmp/a11y-audit-v2/{verify.js, pa11y-run.js, sr-journey.js}` (rebuilt for this run; raw outputs in `/tmp/a11y-audit-v2/{results.json, pa11y-summary.json, sr-journey.json}`). The original `/tmp/a11y-audit` harnesses from the prior audit had been wiped; these re-implement the same pass bar.

## 1. Unit suites (plan Step 1)

All a11y unit tests green after each task's commit; final state:

| Suite | Result |
|-------|--------|
| `chaviprom.tests_a11y` + `chaviprom.tests` | 25 passed (14 + 11) |
| `promapp.tests_a11y` | 23 passed |
| `patientapp.tests_a11y` | 12 passed |
| `patientapp` (full) | 169 passed |
| `promapp.tests` (full, incl. e2e) | 189 passed |

## 2. axe + reflow on the five pages (plan Step 2–3)

Final run (after all remediation + the three verification-time fixes in §5):

| Page | URL | axe violations | overflow @ 320 px | overflow @ 640 px (200 % proxy) |
|------|-----|----------------|-------------------|--------------------------------|
| Login | `/en-gb/account/login/` | 0 | 0 | 0 |
| My Questionnaires | `/en-gb/promapp/my-questionnaires/` | 0 | 0 | 0 |
| Response | `/en-gb/promapp/questionnaire/<pq>/response/` | 0 | 0 | 0 |
| Patient Portal | `/en-gb/patientapp/my-portal/` | 0 | 0 | 0 |
| Profile | `/en-gb/account/profile/` | 0 | 0 | 0 |

Specifically **0** of `html-has-lang`, `select-name`, `button-name`, `aria-required-parent`, `label`, `scrollable-region-focusable`, `color-contrast` — the pass-bar set from the plan.

### Before → after (findings register)

All 38 register findings are addressed by tasks 1–22 (commit per task); the table below shows the register's severity mix and the residual notes:

| Page | Findings (IDs) | Status |
|------|----------------|--------|
| Global chrome | G1–G5 (5) | All remediated (T1–T4, T7) |
| Login | L1–L5 (5) | All remediated (T5–T8) |
| My Questionnaires | Q1–Q2 (2) | All remediated (T9–T10) |
| Response | R1–R14 (14) | All remediated (T11–T17); R14 documented (mitigation, resolved by R2 focus management) |
| Portal | P1–P10 (10) | All remediated (T18–T21) |
| Profile/MFA | F1 (1) | Remediated (T22) |

## 3. pa11y cross-scan (plan Step 2)

| Page | errors | warnings |
|------|--------|----------|
| Login | 0 | 0 |
| My Questionnaires | 0 | 0 |
| Response | 0 | 0 |
| Patient Portal | 0 | 0 |
| Profile | 0 | 0 |

## 4. Keyboard journeys (plan Step 4)

All five journeys **PASS** (`sr-journey.json`):

1. **Login error focus** — wrong password → `role="alert"` error summary present and `document.activeElement` is inside it (3.3.1/4.1.3).
2. **Likert keyboard answer** — focus an unchecked option, `ArrowRight` selects; focus lands on the next question's `h2#question-heading-2`; focused option card shows a visible ring (2.1.1/2.4.3/2.4.7).
3. **Portal item filter** — Tab to `#item-filter-button` (Enter toggles `aria-expanded` false→true), options are real `aria-pressed` buttons (press flips false→true), Apply announces and returns focus to the filter button (2.1.1/4.1.2/4.1.3).
4. **Media enlarge dialog** — `button.media-enlarge` labelled "Enlarge Example Media Question image response"; Enter opens `role="dialog" aria-modal` with `aria-labelledby` title "Example Media Question — Image Response"; focus on Close; `Esc` removes the dialog and restores focus to the trigger (2.1.1/4.1.2).
5. **My Questionnaires tabs** — `ArrowRight` moves to the schedule tab (`aria-selected` swaps, panel shown), `ArrowLeft` returns (4.1.2/APG roving tabindex).

## 5. Regressions found *by* the verification run (fixed and committed)

The harness re-run did its job — it caught three real defects that the per-task unit tests had not:

1. **Tab bar overflow at 320 px** (`my_questionnaire_list.html`): the two-tab `tablist` was 52 px wider than a 320 px viewport (1.4.8). Fix: `flex-wrap` on the container + test guard.
2. **Bokeh `figure.aria_label` crash** (`patientapp/utils.py`, Task 20): Bokeh 3.10.2 raises `AttributeError: unexpected attribute 'aria_label' to figure` — setting ARIA attributes on figure objects crashes per-item plot generation and blanks the portal's plot section. Fix: attributes removed; the accessible plot name now lives entirely in the DOM (per-card `sr-only` caption naming the series + `aria-busy`/`aria-live="polite"` plot container). Test contract updated to assert the DOM-level pattern and the *absence* of the unsupported figure attributes.
3. **Selected-Likert contrast on restored drafts** (`questionnaire_response.html`, 1.4.3): `applyLikertHues()` writes an *inline* light-hue background on every option card; the green selected-state override only ran on `change` events, so a server-restored `checked` draft left white `peer-checked` text on a ~1.3:1 light-blue card. Fix: the selection reconciliation is extracted to `refreshHueSelection()` and run once on load in addition to on every change; regression test added.

Commit: `400bd4c` "a11y(verify): fix three regressions found by the Task 23 harness re-run".

## 6. Dev-DB fixtures used for this run (documented, non-source changes)

- Media card journey required an image response for `a11y_patient`: a 1×1 PNG (`a11y_test_image.png`) attached to a `QuestionnaireItemResponse` on a FINAL submission (submission `315b9c54` promoted `in_progress`→`final` with a `submission_date`, as the DB check constraint requires).
- Likert draft answers for "Did you have headache?" were set by the journeys (draft autosave).

## 7. Residual / out-of-scope notes

- **Bokeh data alternative:** plots are still graphics-only (no per-item data table). The accessible name + loading announcement are in place; a full data alternative (table of values) remains a follow-up, shared with the staff pages that use the same `patientapp/utils.py` figures.
- **AAA items deliberately not addressed** (justified in the audit): 1.3.6, 2.4.8, 2.4.12/13, 2.5.5/6, 3.1.3–3.1.6, 3.3.5/6.
- **Asset-level content:** captioning patient-uploaded video (1.2.2) and question-text simplification (3.1.5) are content-policy work, not code.
- **`window.confirm`/`alert()`** patterns: native and focusable; acceptable per the audit.
- **Final sign-off recommendation (unchanged from the prior audit):** a human pass with a real screen reader (NVDA/VoiceOver/Orca) on a display-capable machine — the automated harness covers axe/pa11y/reflow/zoom/keyboard-focus but not SR announcement quality.
