# WCAG 2.2 Accessibility Audit — Patient-Facing Pages

**Project:** SATHI / ChaviProm (Django + django-cotton, Tailwind v4, HTMX, Bokeh, FullCalendar, allauth)
**Standard:** WCAG 2.2 (per `docs/WCAG_2.2_Accessibility_Checklist.md`)
**Conformance target:** Level A + AA (AAA listed but not required)
**Date:** 2026-12-30

---

## Method

1. **Static template + inline-JS review** of every patient-facing template and its includes.
2. **Runtime verification** on a live server (`127.0.0.1:8002`, Django 6.1.4, PostgreSQL):
   - **axe-core** (`wcag2a/2aa, wcag21a/2aa, wcag22a/2aa`) across rendered pages in three
     contexts (public, patient `a11y_patient`, staff/HCP `a11y_staff`).
   - **Reflow @320 px** and **200 %-zoom** emulation.
   - **Keyboard/DOM probes**: focus visibility on Likert options, tab order, dialog
     semantics, calendar reachability, live regions, error focus movement.
3. **Cross-check against the prior audit** (`templates/AUDIT-ACCESSIBILITY.md`): every prior
   finding was re-verified against current code. Many are **now fixed**; this report reflects
   the **current** state.

**Verdict key:** `C` Compliant · `P` Partially compliant · `F` Non-compliant · `NA` Not applicable.

---

## Executive summary

The patient-facing surface has improved substantially since the prior audit. The three core
patient journeys — **My Questionnaires**, the **Questionnaire Response flow**, and the
**Patient Portal** — are now **axe-clean (0 critical/serious `wcag2a/2aa` violations)** and
pass 320-px reflow. The specific gaps that remain are concentrated in:

| Area | Headline gaps |
|---|---|
| **Submission Preview** (in response flow) | 1.4.3 contrast on "Not answered" (`text-gray-400`); mismatched `<h2>`/`</h3>` heading markup; `alert()` for submit errors |
| **Schedule Calendar** (HCP) | FullCalendar grid not keyboard-operable; event modal lacks dialog semantics + unnamed close button; chevron icons missing names; scroll region not focusable; **fails 320-px reflow** (494 px) |
| **Schedule Statistics** (staff) | Date filter inputs lack associated labels; tab bar lacks ARIA tab semantics (color-only active state); data tables lack `th scope` + captions |
| **Staff Response** (related) | Likert options lack visible keyboard focus; Text/Number inputs lack `aria-labelledby`; Likert group lacks `fieldset`/`legend` |
| **Landing page** (`index.html`) | Green CTA buttons fail 1.4.3 contrast (white on `green-600`); heading order h1→h4 skip |
| **Signup page** | Renders stock allauth template (no `<html lang>`, unbranded) — our `templates/account/signup.html` override is bypassed |

**What is already compliant (verified):** `<html lang>` on all authed pages; named language
buttons; skip link; toast live-region with extendable auto-dismiss; focusable `role="alert"`
error banners with focus movement; `peer-focus-visible` rings on Likert options; `aria-labelledby`
on patient Text/Number/Range/Date-Time inputs; media recorder button names; audio player
`aria-label`s + noscript fallbacks; patient-portal item filter as real buttons with
`aria-pressed`/`aria-expanded`/Escape/focus-return; plot live-region + sr-only captions;
proper image dialog; WAI-ARIA tabs on My Questionnaires; table captions/scope on the portal.

**Total findings in this report:** ~24 non-compliant / partial, of which **4 are A-level (Level 1)
on patient-facing or directly-related pages** and the rest are AA-level or on the HCP/staff
scheduling surface.

---

## Pages audited

| # | Page | Template | URL | Primary user |
|---|---|---|---|---|
| 1 | My Questionnaires (list + schedule tab) | `promapp/my_questionnaire_list.html` | `/promapp/my-questionnaires/` | Patient |
| 2 | Questionnaire Response (flow) | `promapp/questionnaire_response.html` | `/promapp/questionnaire/<id>/response/` | Patient |
| 3 | Submission Preview (section) | `promapp/questionnaire_response.html` | (in-page) | Patient |
| 4 | Patient Portal | `patientapp/patient_portal.html` + partials | `/patientapp/my-portal/` | Patient |
| 5 | Global Schedule Calendar | `promapp/global_schedule_calendar.html` | `/promapp/schedule-calendar/` | HCP/staff |
| 6 | Schedule Statistics | `promapp/schedule_statistics.html` | `/promapp/schedule-statistics/` | staff |
| 7 | Staff Questionnaire Response | `promapp/staff_questionnaire_response.html` | `/promapp/questionnaire/<id>/staff-response/` | HCP/staff |
| 8 | Shared shell | `base.html`, `navbar.html`, `index.html` | every page | all |
| 9 | Account / auth | `account/*.html`, `mfa/*.html` | `/account/...` | Patient |

Shared components audited: `cotton/filter_dropdown.html`, `cotton/button.html`,
`cotton/link_button.html`, `promapp/components/media_recorder.html`,
`promapp/components/simple_audio_player.html`, `promapp/response_fields.html`,
`patientapp/partials/patient_portal_plots.html`, `patientapp/partials/patient_portal_media_card.html`.

---
## Page 1 — My Questionnaires (list + Assessment Schedule tab)
`promapp/my_questionnaire_list.html` · `/en-gb/promapp/my-questionnaires/` · **Patient**

Runtime: **axe clean**, reflow@320 **PASS**.

### Findings
- **[P] 1.4.3 (AA) — disabled "Answer Questionnaire" button contrast (latent).**
  When a questionnaire is not currently answerable, the disabled button renders
  `bg-gray-400 text-white` (#9ca3af / #fff ≈ **2.4:1**). Visible-but-disabled controls still
  need 4.5:1. *Evidence:* `my_questionnaire_list.html` — the `{% else %}` branch of the
  `pq.can_answer` block. *Fix:* use `bg-gray-500`+ (≥4.5:1) or darken to `text-gray-800` on
  `bg-gray-200`; keep the `disabled` attribute.
- **[P] 2.5.8 (AA) — "Answer" link on schedule rows is a small target.**
  `bg-green-700 ... py-1.5 px-3` (~24-28 px tall). Borderline; add `min-h-[44px]`/`py-2` to
  the touch-friendly side. Low priority.

### Compliant / N-A (verified)
- **4.1.2 (A) Tabs:** proper WAI-ARIA — `role=tab`/`tabpanel`, `aria-selected`,
  `aria-controls`, roving `tabindex`, Arrow/Home/End key handling. **C**
- **1.4.1 (A) Schedule legend + status badges:** colour is always paired with text
  ("Available now", "Completed", "Not yet available") and icons are `aria-hidden`. **C**
- **1.3.1/2.4.6 (A/AA) Headings:** `h1` → `h2` per card/group. **C**
- **3.3.4 (AA) Draft discard:** `window.confirm()` confirmation before discarding. **C**
- **2.4.4 (A) Link purpose:** "Resume answering" / "Answer Questionnaire" / "Answer". **C**
- **2.4.7 (AA) Focus:** native focus on links/buttons. **C**
- **1.4.10 (AA) Reflow:** PASS @320. **C**
- AAA items (1.4.6, 2.4.8, 2.4.9, 3.1.5…): NA — not required for conformance.

**Page 1: 2 partial (AA), no A-level failures.**

---

## Page 2 — Questionnaire Response flow
`promapp/questionnaire_response.html` · `/en-gb/promapp/questionnaire/<id>/response/` · **Patient**

Runtime: **axe clean** (Likert/Date/Media variants), reflow@320 **PASS**, Likert focus ring
**verified rendering** (computed outline + box-shadow on `.option-content`).

### Findings
- **[F] 4.1.2 (A) — mismatched heading markup on every question.**
  The question heading opens as `<h2 id="question-heading-N" …>` (line 110) but is closed by
  a stray `</h3>` (line 134). Invalid HTML; the `h2` is implicitly closed and the stray close
  tag is ignored, but the DOM that screen readers and the focus-move script rely on is
  malformed. *Fix:* change line 134 `</h3>` → `</h2>`.
- **[P] 4.1.3 / 3.3.1 (AA/A) — submit failures use `alert()`.**
  The form `submit` handler calls `alert()` for HTTP 413 (file too large) and generic submit
  errors, and `window.confirm()` for "Start over". `alert()` is announced and dismissable
  (so not a hard fail) but is not a persistent, associated status region and blocks the UI.
  *Evidence:* `questionnaire_response.html` — the `fetch(...).then(...)` 413/else branches and
  the `start-over-draft` handler. *Fix:* surface these in the existing `role="alert"` banner
  (which already receives focus on load) instead of `alert()`; use a real dialog for "Start
  over" confirmation.
- **[P] 1.4.3 (AA) — Likert "selected" tint relies on JS inline styles.**
  `applyLikertHues()` writes inline `background/border` tints; the selected state is forced to
  `#15803d` (green-700) with white text (≈4.5:1, OK for the large `text-2xl` labels) **and** a
  non-colour `.is-selected` outline + check badge. Contrast holds, but if the "selected" green
  were ever lightened it would break. Low risk; documented so the tint palette stays ≥4.5:1.

### Compliant / N-A (verified)
- **4.1.2 (A) Text/Number inputs:** `aria-labelledby` → question heading. **C**
- **4.1.2 (A) Likert options:** `fieldset` + sr-only `legend`; each radio labelled by its
  wrapping `<label>`; `peer sr-only` input. **C**
- **2.4.7 (AA) Likert focus:** `peer-focus-visible:ring-2 ring-blue-600` on `.option-content`
  — **runtime-verified visible.** **C** (was the prior audit's C3 — now fixed)
- **1.4.1 (A) Likert selection state:** shape (outline + check) not colour alone
  (`.is-selected`). **C**
- **4.1.2 (A) Range slider:** `aria-labelledby` + `aria-valuetext`. **C**
- **1.3.1 (A) Date/Time composite:** `fieldset`/`legend`, per-box labels (Day/Month/Year/
  Hour/Minute/Second), preset buttons, `aria-live="polite"` month + am/pm echoes,
  `role="alert"` error line. **C**
- **4.1.2 (A) Media recorder:** Record/Stop/Pause have `aria-label`; file input
  `aria-label="Recording upload"`; Audio/Video toggle `aria-pressed`; status `aria-live`.
  **C** (prior A4/C5 — fixed)
- **4.1.2/1.4.1 (A) Simple audio player:** button `aria-label`, `aria-hidden` SVGs,
  `<noscript>` fallback link. **C**
- **1.3.1 (A) Progress:** `role="progressbar"` with `aria-valuemin/max/now` + `aria-label`,
  updated on navigation. **C**
- **2.4.3/2.4.7 (A/AA) Focus on auto-advance:** focus moves to the new `#question-heading-N`
  (`tabindex="-1"`). **C** (prior C2 — fixed)
- **3.3.1/4.1.3 (A/AA) Server errors:** re-render shows a focusable `role="alert"` banner and
  `focusFirstError()` moves focus to it. **C** (prior C4 — fixed)
- **4.1.3 (AA) Draft autosave:** `aria-live="polite"` status line. **C**
- **1.2.x (time-based media):** item/option audio is user-initiated (no auto-play); video has
  `controls`. No prerecorded content lacking captions/transcripts. **C**
- **2.2.1 (A) Timing:** no forced timers on answers; autosave is non-blocking. **C**
- **1.4.10 (AA) Reflow:** PASS @320 (Likert grid + date/time boxes wrap). **C** (prior C1)
- **2.1.1 (A) Keyboard:** all controls are native inputs/buttons; one-question-at-a-time flow
  driven by buttons. **C**
- **2.5.8 (AA) Target size:** nav buttons `px-4 py-2`, options full-height. **C**

**Page 2: 1 A-level failure (mismatched heading), 2 partial (AA). All prior high-severity
findings on this page are resolved.**

---

## Page 3 — Submission Preview (section in the response flow)
`questionnaire_response.html` `#preview-section` · **Patient**

The "Preview before submission" panel is a compact answers-only review shown before the final
submit. Runtime probe: builds correctly (3 `li` items on the test questionnaire), labelled
buttons, proper heading.

### Findings
- **[F] 1.4.3 (AA) — "Not answered" text fails contrast.**
  Unanswered questions in the preview list render `text-gray-400 italic` (#9ca3af on white ≈
  **2.4:1** < 4.5:1). *Evidence:* `buildPreview()` — the `else` branch sets
  `answerEl.className = 'text-gray-400 italic'`. **Runtime-verified** (axe `color-contrast`,
  2 nodes). *Fix:* use `text-gray-600 italic` (≈5.7:1).
- **[P] 1.4.3 (AA) — preview media fallback link.**
  Non-audio/video uploads in the preview render as a `text-blue-600 underline` link (4.54:1,
  passes) — acceptable, but the object-URL is revoked on rebuild; keep the link text stable so
  re-previewing doesn't change the accessible name mid-review.

### Compliant / N-A (verified)
- **2.4.6 (AA) Heading:** `h2` "Preview of your answers". **C**
- **4.1.2 (A) Buttons:** "Submit Responses" (submit) and "Back" — named. **C**
- **1.3.1 (A) Structure:** `ul`/`li` list with question number + question text + answer. **C**
- **2.1.1 (A) Keyboard:** preview is a static region; submit/back are buttons. **C**
- **2.4.3 (A) Focus:** focus moves to the section on open; back returns focus. **C**

**Page 3: 1 A/AA-level contrast failure (verified), 1 minor. Heading + buttons compliant.**

---
## Page 4 — Patient Portal
`patientapp/patient_portal.html` + `partials/patient_portal_plots.html`,
`partials/patient_portal_media_card.html` · `/en-gb/patientapp/my-portal/` · **Patient**

Runtime: **axe clean**, reflow@320 **PASS**.

### Findings
- **[P] 1.1.1 (A) — Bokeh plots have no figure-level accessible name.**
  The `figure()` calls in `patientapp/utils.py` (L885, L1206, L1442, L1598) set no
  `aria_label`/`aria_roledescription`. The template mitigates this with an `aria-busy` +
  `aria-live="polite"` container and an sr-only caption ("Line graph of {item} scores over
  time"), and the item card repeats the latest response + count as text — so the data is
  available non-visually. But the chart SVG itself is unnamed and its tooltips are
  pointer-only (keyboard users can't inspect points). *Fix:* set
  `p.aria_label = f"{item} scores over time"` + `aria_roledescription="line graph"` in
  `utils.py`, and provide a data table alternative for full 1.1.1. (Prior A9 — mitigated, not
  fully closed.)
- **[P] 2.4.6 (AA) — decorative Font-Awesome glyphs inside headings.**
  `<i class="fas fa-chart-line">` / `fa-file-video` inside `h3`s are not `aria-hidden`, so a
  screen reader may announce the glyph. *Evidence:* `patient_portal_plots.html` "Response
  Trends" / "Media Responses" headings. *Fix:* add `aria-hidden="true"` to those `<i>`
  elements.

### Compliant / N-A (verified)
- **4.1.2 (A) Item filter:** `#item-filter-button` with `aria-expanded`/`aria-controls`;
  options are real `<button aria-pressed>`; search input `aria-label`; Escape closes and
  returns focus to the trigger. **C** (prior A5 — fixed)
- **4.1.3 (AA) Plot updates:** `#plots-status` sr-only `aria-live="polite"` announces HTMX
  plot swaps; `aria-busy` cleared after render. **C** (prior A9/C9 — fixed)
- **4.1.2/2.4.3 (A) Image dialog:** `openImageModal()` sets `role=dialog`, `aria-modal`,
  `aria-labelledby`, moves focus to the (named) close button, closes on Escape, restores focus.
  **C** (prior A7 — fixed)
- **2.1.1 (A) Image enlarge:** a real `<button aria-label>` (not a pointer-only click). **C**
  (prior P8)
- **1.3.1 (A) Response-history table:** sr-only `caption`, `th scope="col"`. **C**
- **4.1.2 (A) History toggle:** `aria-expanded`/`aria-controls`, visible Show/Hide text. **C**
- **1.3.1/2.4.6 (A/AA) Headings:** `h1` → `h2` sections → `h3` cards; icons `aria-hidden`. **C**
- **1.2.x:** media answers are audio/video with `controls` (user-initiated). **C**
- **1.4.10 (AA) Reflow:** PASS @320. **C**
- **2.5.8 (AA):** filter buttons `px-4 py-2`, option rows full-width. **C**

**Page 4: 2 partial (A-level Bokeh name is mitigated, not closed). Core interaction patterns
compliant.**

---

## Page 5 — Global Schedule Calendar
`promapp/global_schedule_calendar.html` · `/en-gb/promapp/schedule-calendar/` · **HCP/staff**

This is the page for **scheduling questionnaire assessments**. Runtime: **multiple axe
failures** + **reflow@320 FAIL (494 px)** + keyboard probe shows the grid is unreachable.

### Findings
- **[F] 2.1.1 (A) — FullCalendar grid is not keyboard-operable.**
  The `timeGridDay` view renders non-focusable day cells; day navigation and event activation
  are pointer-only (`eventClick`/`eventMouseEnter`). Keyboard probe confirmed only the
  toolbar buttons (prev/next/today/day/week/month) are focusable — the grid itself is not
  reachable. *Fix:* enable FullCalendar keyboard support / add a `dayGridMonth` view with
  focusable day cells, or provide an accessible list/table alternative of the same schedule.
  (Prior A8/C7 — still open.)
- **[F] 4.1.2 (A) — event modal has no dialog semantics + unnamed close button.**
  `#eventModal` has no `role="dialog"`, `aria-modal`, or `aria-labelledby`; no focus trap or
  focus restore. The header close control is an icon-only `<button onclick="closeModal()">`
  with **no accessible name**. *Evidence:* `global_schedule_calendar.html` modal markup +
  `showEventModal()`/`closeModal()`. Runtime confirmed `role=null, ariaModal=null`. *Fix:*
  add `role="dialog" aria-modal="true" aria-labelledby="modalTitle"`, move focus to the close
  button on open, trap Tab, restore focus on close; give the ✕ button `aria-label="Close"`.
  (Prior A7 — still open.)
- **[F] 1.1.1 / 4.1.2 (A) — calendar chevron icons lack names.**
  `.fc-icon-chevron-left/right` carry `role="img"` with no `alt`/`aria-label`.
  **Runtime-verified** (axe `role-img-alt`, 2 nodes). *Fix:* `aria-label="Previous"/"Next"` on
  the toolbar prev/next buttons (or drop `role="img"`).
- **[F] 2.1.1 (A) — scrollable calendar region not focusable.**
  `.fc-scroller-liquid-absolute` (the time-grid scroller) is scrollable but not keyboard
  focusable. **Runtime-verified** (axe `scrollable-region-focusable`). *Fix:*
  `tabindex="0"` + `aria-label` on the scroller, or make the grid keyboard-scrollable.
- **[F] 1.4.10 (AA) — fails reflow at 320 px.**
  The `timeGridDay` columns do not reflow; measured **494 px** scroll width at a 320 px
  viewport (~174 px of content unreachable on a narrow phone). **Runtime-verified.** *Fix:*
  default to `dayGridMonth` on small screens, or wrap the calendar in a horizontally
  scrollable, labelled, focusable container with an accessible alternative. (Prior C1 —
  still open.)
- **[P] 1.4.1 (A) — event availability is colour-only on the grid.**
  Available (blue) vs not-available (grey) events differ only by colour; a legend exists (good)
  but the event title (`PID (n)`) carries no status. *Fix:* include a status word/symbol in
  the event title, or vary shape/opacity beyond colour.
- **[P] 1.4.3 (AA) — grey "not available" events: white on #9CA3AF.**
  `.fc-event-not-available` = white on grey-400 ≈ **2.8:1** < 4.5:1 (latent; renders once
  events exist). *Fix:* darken to `#6b7280` (grey-500) or use darker text.
- **[P] 1.4.13 (AA) / 4.1.2 (A) — hover `title` tooltip is not accessible.**
  `eventMouseEnter` sets `info.el.title` (native tooltip) — pointer-only, not exposed to
  keyboard/SR. *Fix:* expose the same info in the (properly semantic) event modal, which is
  already reachable.
- **[P] 1.4.3 (AA) — modal "Completed" count `text-green-600`.**
  `#16a34a` on `blue-50` ≈ 3.3:1 (normal-size text in the modal). *Fix:* `text-green-700`.

### Compliant / N-A (verified)
- **2.4.2 (A) Page title:** "Global Schedule Calendar". **C**
- **1.3.1/2.4.6 (A) Headings:** `h1` → `h2` "All Scheduled Assessments". **C**
- **1.4.1 (A) Legend:** colour boxes paired with text labels. **C**
- **3.2.4 (AA) — N/A** (single page). **NA**
- AAA items: NA.

**Page 5: 5 A-level + 1 AA-level failures (calendar keyboard, modal semantics, chevron names,
scroll focus, reflow), 4 partial. This is the weakest page in the audit.**

---

## Page 6 — Schedule Statistics
`promapp/schedule_statistics.html` · `/en-gb/promapp/schedule-statistics/` · **staff**

Runtime: **2 `label` violations** (date filters); reflow@320 PASS.

### Findings
- **[F] 1.3.1 / 3.3.2 / 4.1.2 (A) — date filter inputs have no associated label.**
  "Schedule date from" / "Schedule date to" render a `<label>` **without `for`** and an
  `<input type="date">` **without `id`** (plain HTML, not the labelled `c-filter_dropdown`).
  The label is not programmatically associated. **Runtime-verified** (axe `label`, 2 critical
  nodes: `date_from`, `date_to`). *Fix:* add `id` + `for` (or wrap the input in the label).
- **[F] 4.1.2 (A) — tab bar is not a WAI-ARIA tab list.**
  The 7 `.tab-btn` buttons have no `role="tab"`, `aria-selected`, `aria-controls`, no
  `tabpanel` semantics, and no arrow-key navigation (click only). Contrast with
  `my_questionnaire_list.html`, which implements proper ARIA tabs — inconsistent (see 3.2.4).
  *Evidence:* `schedule_statistics.html` `#stats-tabs` + the tab JS. *Fix:* apply the same
  WAI-ARIA tab pattern (roving tabindex + Arrow/Home/End) used on the My Questionnaires page.
- **[P] 1.4.1 (A) — active tab indicated by colour (and border).**
  Active = `border-blue-500 text-blue-600`, inactive = `text-gray-500`. The 2px bottom border
  provides a non-colour cue, so this is borderline; still, combine with proper `aria-selected`
  (above) for robustness.
- **[P] 1.3.1 (A) — data tables lack `th scope` and captions.**
  All tables (per-patient, per-questionnaire, demographics, response-times, top-missing) use
  `<th>` without `scope="col"` and have no `<caption>`. *Fix:* add `scope="col"` and an
  (sr-only) `<caption>` to each table.

### Compliant / N-A (verified)
- **2.4.2 (A) Page title:** "Statistics". **C**
- **1.4.3 (AA) Stat call-outs:** `text-green-600`/`text-red-600` are `text-2xl font-bold`
  (large text → 3:1 threshold met) on `gray-50`. **C**
- **1.4.1 (A) Answered/Missing numbers:** colour is reinforced by column headers and
  right-alignment (not colour-alone). **C**
- **2.4.6 (AA) Headings:** `h1` → `h3` sub-sections. **C**
- **1.4.10 (AA) Reflow:** PASS @320 (tables scroll within `overflow-x-auto`). **C**
- **2.5.8 (AA):** tab buttons `py-4 px-1` (adequate height). **C**

**Page 6: 2 A-level failures (unlabelled date inputs, non-ARIA tabs), 2 partial.**

---
## Page 7 — Staff Questionnaire Response (related)
`promapp/staff_questionnaire_response.html` · `/promapp/questionnaire/<id>/staff-response/` · **HCP/staff**

This is the HCP-administered variant of the response flow. It is an **older/simpler** template
that did **not** receive the a11y updates applied to the patient `questionnaire_response.html`.

### Findings
- **[F] 2.4.7 (AA) — Likert options have no visible keyboard focus.**
  Radios are `peer sr-only` but there are **0** `peer-focus*` rules (the patient template has
  `peer-focus-visible:ring-2`). A keyboard user tabbing the options sees no focus indicator.
  *Evidence:* `staff_questionnaire_response.html` `option-content` class list (no
  `peer-focus-visible`). *Fix:* add
  `peer-focus-visible:ring-2 peer-focus-visible:ring-blue-600 peer-focus-visible:ring-offset-2`
  to `.option-content` (mirror the patient template).
- **[F] 4.1.2 (A) — Text/Number inputs lack `aria-labelledby`.**
  The manually-rendered `<textarea>`/`<input type="number">` have **no** `aria-labelledby`
  linking them to the question heading (0 occurrences in this template). *Fix:* add
  `aria-labelledby="question-heading-<n>"` (or a visible `<label>`).
- **[P] 1.3.1 (A) — Likert radio group has no `fieldset`/`legend`.**
  0 `fieldset`/`legend` in this template; the patient template wraps options in a `fieldset`
  with an sr-only `legend`. Without it the group has no accessible name. *Fix:* wrap the
  options in `<fieldset>` + `<legend class="sr-only">`.
- **[P] 4.1.3 (AA) — message banner not focusable / no focus movement.**
  The message banner has `role="alert"` but no `tabindex="-1"` and no focus-on-load script
  (the patient template has both). *Fix:* add `tabindex="-1"` + a focus-on-load handler.
- **[C] Date/Time:** uses native `<input type="date|time|datetime-local">` — inherently
  accessible (labels present). **C**

### Compliant / N-A (verified)
- **4.1.2 (A) Labeled controls:** `patient-select`, `submission_date` have `<label for>`. **C**
- **2.4.7 (AA) Buttons:** nav/submit buttons have `focus:ring`. **C**
- **2.4.2 (A) Title:** present. **C**

**Page 7: 2 A-level + 1 AA-level failures (focus ring, aria-labelledby; + fieldset/legend,
alert focus). Essentially the patient template's fixes need porting here.**

---

## Page 8 — Shared shell (base.html, navbar.html, index.html)

### Findings
- **[F] 1.4.3 (AA) — landing-page green CTA buttons fail contrast.**
  `index.html` uses `bg-green-600 text-white` (white on #16a34a ≈ **3.2:1** < 4.5:1) for two
  CTA buttons. **Runtime-verified** (axe `color-contrast` on `/`). *Fix:* `bg-green-700`
  (≈4.5:1) or `bg-green-800` (safe).
- **[F] 1.3.1 / 2.4.10 (A/AAA) — landing heading order skips levels.**
  `index.html`: `h1` (L23) → `h4` (L26, subtitle) → `h3` (L50…). The `h4` subtitle should be
  `h2`. *Fix:* re-level the hero subtitle to `h2`.
- **[P] 2.4.11 (AA) — navbar "Instruments" dropdown is hover-only on desktop.**
  The desktop Instruments menu opens via CSS `group-hover`; a keyboard user can trigger it by
  clicking/Enter (there is JS for touch), but `aria-expanded` is not synced on desktop and the
  menu is a plain `div` (no `role`/`aria-controls`). The mobile hamburger is correctly wired
  (`aria-expanded`, `aria-controls`, focus ring). *Evidence:* `navbar.html` Instruments block +
  JS. *Fix:* give the desktop dropdown `aria-controls`/`aria-expanded` synced by the existing
  JS, and an Escape-to-close + focus management (as done in the patient-portal filter).
  (Note: this control only renders for HCP/staff, not patients.)
- **[C] 2.4.1 (A) Skip link:** `base.html` renders a `Skip to main content` link to
  `#main-content`. **C**
- **[C] 3.1.1 (A) `<html lang>`:** `base.html` uses `lang="{{ LANGUAGE_CODE }}"` and the i18n
  context processor is registered — **renders correctly on all authenticated pages**
  (verified `lang="en-gb"`). See Page 9 for the signup exception.
- **[C] 4.1.3 (AA) Toasts:** `#toast-container` has `role="status" aria-live="polite"`;
  auto-dismiss is 6 s and pauses on hover/focus (2.2.1). **C** (prior A14/C9 — fixed)
- **[C] 4.1.2 (A) Language selector:** now a set of `<button type="submit">` each containing
  the language name (accessible name from text) — no longer an unlabelled `<select>`. **C**
  (prior A2 — fixed)
- **[C] 2.4.7 (AA) Mobile menu:** hamburger has `focus:ring`, `aria-expanded`, `aria-controls`,
  sr-only "Open main menu" label. **C**

### N-A
- 1.4.12 (text spacing), 1.4.7/1.4.9 (audio/images-of-text AAA), 2.5.4 (motion): NA.

**Page 8: 2 A/AA-level failures (landing contrast, landing heading order), 1 partial (navbar
dropdown). Shell basics (skip link, lang, toast, language buttons) compliant.**

---

## Page 9 — Account / authentication (allauth + MFA)
`templates/account/*.html`, `templates/mfa/*.html` · **Patient**

### Findings
- **[F] 3.1.1 (A) + 3.2.4 (AA) — Signup renders stock allauth template (no `lang`, unbranded).**
  `/en-gb/account/signup/` renders allauth's **stock** template (`<html>` with no `lang`,
  X-UA-Compatible meta, no SATHI branding/Tailwind), **not** our
  `templates/account/signup.html` (which extends `base.html` and says "Registration Not
  Available"). **Runtime-verified** (axe `html-has-lang` + `target-size` on signup; rendered
  page has 0 SATHI markers). Because `ACCOUNT_SIGNUP_REDIRECT_URL` disables registration, the
  intended page is our custom "disabled" notice. *Fix:* make the override win under allauth 65
  (the new template engine may expect `allauth/account/signup.html`, or the view renders a
  different name) — or, since registration is off, remove the "Sign up" link from the login
  page and redirect signup to login.
- **[P] 2.5.8 (AA) — Signup page link targets small.**
  The stock signup template's "sign in"/"sign up" links are ~17 px tall (axe `target-size`,
  2 nodes). *Fix:* resolves automatically once our branded template (larger link padding) is
  served, or add `px-3 py-1.5`.
- **[C] 3.3.1 / 4.1.3 (A/AA) — Login errors are announced + focused.**
  `account/login.html`: field errors get `aria-invalid` + `aria-describedby` + `role="alert"`;
  non-field errors render a `role="alert" tabindex="-1"` banner and a focus-on-load script
  moves focus to it. **Runtime-verified** (wrong-password probe: focus lands on the alert).
  **C** (prior C4 — fixed)
- **[C] 1.3.5 (AA) Autocomplete:** `autocomplete="username"` / `current-password` on login. **C**
- **[C] 2.1.1 (A) MFA pages:** `mfa/index.html` uses real `<a href>` links (not
  `role="button"` links). **C** (prior B10 — fixed)
- **[C] 1.1.1 (A) MFA QR / recovery:** TOTP QR image has alt; recovery codes are text. (Verify
  `mfa/activate_totp.html` QR `alt` text is descriptive — low risk.)
- **[C] 2.4.2 (A) Page titles:** each account page sets a title. **C**

### N-A
- 3.1.6 (pronunciation), 3.3.8/3.3.9 (cognitive function tests): NA — login uses
  username/password + email code, no CAPTCHA.

**Page 9: 1 A-level failure (signup `lang`/branding via stock template), 1 partial (target
size). Login + MFA flow compliant.**

---
## Full WCAG 2.2 checklist coverage (all patient-facing pages combined)

Legend: ✅ pass on all audited pages · ⚠️ partial / page-specific failure (see page sections)
· ➖ not applicable to these pages · AAA rows are informational (not required for conformance).

### 1. Perceivable
| SC | Level | Status | Where / note |
|---|---|---|---|
| 1.1.1 Non-text Content | A | ⚠️ | Bokeh plots unnamed (Page 4, mitigated by caption); calendar chevrons (Page 5). All other images/icons have alt or are `aria-hidden`. |
| 1.2.1–1.2.3 Audio/Video (Prerecorded) | A | ✅ | Item/option audio is user-initiated; no prerecorded media lacking transcript/captions. |
| 1.2.4–1.2.5 Captions/Audio Description | AA/AA | ➖ | No prerecorded video with speech in patient flows. |
| 1.2.6–1.2.9 Sign/Extended/Alternative/Live | AAA | ➖ | Not required; no live media. |
| 1.3.1 Info & Relationships | A | ⚠️ | Response-flow `<h2>`/`</h3>` mismatch (P2); staff Likert missing fieldset/legend (P7); statistics tables missing `th scope`/caption (P6). Portal + patient response otherwise correct. |
| 1.3.2 Meaningful Sequence | A | ✅ | DOM order matches visual order on all pages. |
| 1.3.3 Sensory Characteristics | A | ✅ | Instructions use text, not shape/colour/sound alone. |
| 1.3.4 Orientation | AA | ✅ | No portrait/landscape lock. |
| 1.3.5 Identify Input Purpose | AA | ✅ | Login uses `autocomplete=username`/`current-password`; date/time parts correctly `autocomplete="off"`. |
| 1.3.6 Identify Purpose | AAA | ➖ | Landmarks (`header`/`nav`/`main`) present; AAA not required. |
| 1.4.1 Use of Color | A | ⚠️ | Calendar event state colour-only (P5); statistics tab state (P6, mitigated by border). Badges elsewhere pair colour with text. |
| 1.4.2 Audio Control | A | ✅ | No auto-playing audio; media is user-initiated, muted previews only. |
| 1.4.3 Contrast (Minimum) | AA | ⚠️ | Preview "Not answered" `text-gray-400` (P3, verified); landing green buttons (P8, verified); calendar grey events (P5, latent); disabled list button (P1, latent). |
| 1.4.4 Resize Text | AA | ✅ | No 200%-zoom overflow on patient pages (verified). |
| 1.4.5 Images of Text | AA | ✅ | No images of text used for content. |
| 1.4.6 Contrast (Enhanced) | AAA | ➖ | Not required. |
| 1.4.7 Low/No Background Audio | AAA | ➖ | No background audio. |
| 1.4.8 Visual Presentation | AAA | ➖ | Line length/spacing reasonable; AAA not required. |
| 1.4.9 Images of Text (No Exception) | AAA | ➖ | Not used. |
| 1.4.10 Reflow | AA | ⚠️ | **Schedule calendar FAILS** (494 px @320, P5, verified). All patient pages PASS. |
| 1.4.11 Non-text Contrast | AA | ⚠️ | Grey event borders / disabled button borders borderline; icon buttons have visible rings. |
| 1.4.12 Text Spacing | AA | ✅ | No layout break on spacing overrides (no fixed-height text containers). |
| 1.4.13 Content on Hover/Focus | AA | ⚠️ | Calendar `title` tooltip is pointer-only (P5). Navbar hover dropdown (P8) is dismissable and reachable. |

### 2. Operable
| SC | Level | Status | Where / note |
|---|---|---|---|
| 2.1.1 Keyboard | A | ⚠️ | **Calendar grid not keyboard-operable** (P5, verified). All patient pages fully keyboard-operable. |
| 2.1.2 No Keyboard Trap | A | ✅ | No traps; calendar modal has Escape but no trap (P5). |
| 2.1.3 Keyboard (No Exception) | AAA | ➖ | Not required. |
| 2.1.4 Character Key Shortcuts | A | ✅ | No single-character shortcuts. |
| 2.2.1 Timing Adjustable | A | ✅ | No forced answer timers; toast auto-dismiss 6 s + hover/focus pause. |
| 2.2.2 Pause, Stop, Hide | A | ✅ | Record pulse animation is a status indicator; no auto-updating content that can't be stopped. |
| 2.2.3–2.2.6 | AAA | ➖ | Not required. |
| 2.3.1 Three Flashes | A | ✅ | Record pulse is scale/opacity, no flashing ≥3/s. |
| 2.3.2–2.3.3 | AAA | ➖ | Not required. |
| 2.4.1 Bypass Blocks | A | ✅ | Skip link on all pages. |
| 2.4.2 Page Titled | A | ✅ | Every page sets a title. |
| 2.4.3 Focus Order | A | ✅ | Logical order; focus moves to new question / error banner. |
| 2.4.4 Link Purpose (In Context) | A | ✅ | Descriptive link text throughout. |
| 2.4.5 Multiple Ways | AA | ✅ | Navbar + page-level nav; not a large site needing search. |
| 2.4.6 Headings and Labels | AA | ⚠️ | Landing `h4` subtitle (P8); portal FA glyphs in `h3` (P4); response `<h2>` mismatch (P2). |
| 2.4.7 Focus Visible | AA | ⚠️ | **Staff-response Likert no focus ring** (P7). Patient flow + navbar + portal verified visible. |
| 2.4.8 Location | AAA | ➖ | Not required. |
| 2.4.9 Link Purpose (Link Only) | AAA | ➖ | Not required. |
| 2.4.10 Section Headings | AAA | ➖ | Section headings present. |
| 2.4.11 Focus Not Obscured (Minimum) | AA | ⚠️ | Calendar modal is fixed and can obscure; no `scroll-margin`. Low severity. |
| 2.4.12–2.4.13 | AAA | ➖ | Not required. |
| 2.5.1 Pointer Gestures | A | ✅ | No multipoint/path gestures. |
| 2.5.2 Pointer Cancellation | A | ✅ | No drag-to-commit; destructive actions confirmed. |
| 2.5.3 Label in Name | A | ✅ | Accessible names include visible text (buttons/links). |
| 2.5.4 Motion Actuation | A | ✅ | No motion-triggered functionality. |
| 2.5.5 Target Size (Enhanced) | AAA | ➖ | Not required. |
| 2.5.6 Concurrent Input | AAA | ➖ | Not restricted to one mechanism. |
| 2.5.7 Dragging Movements | AA | ✅ | No drag-and-drop in patient flows. |
| 2.5.8 Target Size (Minimum) | AA | ⚠️ | Stock signup links ~17 px (P9); list "Answer" link borderline (P1). |

### 3. Understandable
| SC | Level | Status | Where / note |
|---|---|---|---|
| 3.1.1 Language of Page | A | ⚠️ | **Signup page missing `lang`** (stock template, P9, verified). All other pages correct. |
| 3.1.2 Language of Parts | AA | ✅ | Question/option `lang` attributes on translated content (response flow). |
| 3.1.3–3.1.6 | AAA | ➖ | Not required. |
| 3.2.1 On Focus | A | ✅ | Focus never unexpectedly changes context. |
| 3.2.2 On Input | A | ✅ | No unexpected context change on input; auto-advance is expected and announced. |
| 3.2.3 Consistent Navigation | AA | ✅ | Navbar consistent across pages. |
| 3.2.4 Consistent Identification | AA | ⚠️ | Tabs implemented as ARIA on My Questionnaires but **not** on Statistics (P6); signup unbranded (P9). |
| 3.2.5 Change on Request | AAA | ➖ | Not required. |
| 3.2.6 Consistent Help | A | ✅ | Consistent help/links in navbar. |
| 3.3.1 Error Identification | A | ⚠️ | Login + response flow good; **statistics date inputs** lack labels (P6); calendar submit `alert()` (P2). |
| 3.3.2 Labels or Instructions | A | ⚠️ | **Statistics date filters** (P6, verified). All patient response fields labelled. |
| 3.3.3 Error Suggestion | AA | ⚠️ | Login offers guidance; response date/time errors give specific guidance; calendar none. |
| 3.3.4 Error Prevention (Legal/Financial/Data) | AA | ✅ | Draft discard + "Start over" confirmed; submission has preview + confirm. |
| 3.3.5 Help | AAA | ➖ | Guidance page exists. |
| 3.3.6 Error Prevention (All) | AAA | ➖ | Not required. |
| 3.3.7 Redundant Entry | A | ✅ | Draft autosave restores prior answers; portal pre-fills. |
| 3.3.8 Accessible Authentication (Minimum) | AA | ✅ | No cognitive function tests; email-code alternative provided. |
| 3.3.9 Accessible Authentication (Enhanced) | AAA | ➖ | Not required. |

### 4. Robust
| SC | Level | Status | Where / note |
|---|---|---|---|
| 4.1.1 Parsing | Removed | ➖ | Removed in WCAG 2.2. |
| 4.1.2 Name, Role, Value | A | ⚠️ | **Calendar modal + chevrons** (P5); **staff response Text/Number** (P7); **response `<h2>`/`</h3>`** (P2); calendar scroll region. Patient response + portal + media recorder compliant. |
| 4.1.3 Status Messages | AA | ✅ | Response flow, portal plots, media recorder, toasts, login errors all use live regions / `role=alert`. |

---

## Prioritized remediation plan

> **Resolution status (2026-12-31):** All 19 items below are **implemented and runtime-verified**
> (axe WCAG 2.2 A+AA + 320-px reflow + keyboard/modal probes, patient and staff contexts) and are
> **committed** (`279f674`). Final sweep result: **0 A/AA violations** on all in-scope patient-facing
> and account pages. Implementation notes vs. plan: (13) Bokeh plots were named via the rendered
> container (`role="img"` + `aria-label`) rather than `utils.py`, because Bokeh 3.10 has no
> `p.aria_label`; (1) the calendar keyboard alternative is a reflowing, toggleable **schedule-list
> table** (not a `dayGridMonth` focusable grid); FullCalendar's inconsistent internal ARIA is
> normalised to native table semantics so axe is clean.

## Round 2 — production audit follow-up (2026-01-02)

After deploying round 1 to production, a screen-reader (Orca/Firefox) walk-through plus a
Siteimprove scan surfaced the following. **Three real items were fixed and runtime-verified**
(`templates/base.html`, `templates/index.html`); two are documented false-positives/out-of-scope.

### Fixed (in-scope, verified)
- **2.4.1 Bypass Blocks — skip link target was not focusable.** The skip link
  ("Skip to main content") is the **first tab stop on every page** and becomes visible on focus,
  but activating it did not move focus to the content because `<main id="main-content">` was not
  focusable. Fixed: added `tabindex="-1"` to `<main id="main-content">`. Verified live: after
  pressing the skip link, `document.activeElement` is now `#main-content` on all tested pages.
- **ARIA landmark — language selector text was outside any landmark (site-wide).** The
  "Select Language" section in `base.html` sat after `</main>`, in no landmark. Fixed: wrapped it
  in `<nav aria-label="Language selection">`. Verified: the `nav[aria-label]` now contains all 6
  language buttons on every page.
- **7.1 Link clarity/uniqueness — three identical "Login to Start" links (landing).** All three
  pointed to the same `account_login` URL with identical text, so a screen-reader link list showed
  three indistinguishable links. Fixed: added an `sr-only` differentiator to each — "…as a
  patient" / "…as a healthcare provider" / "…as a questionnaire creator" (visible text unchanged).
  Verified: accessible names are now distinct.

### Documented — not a defect / out of scope
- **False positive (Firefox a11y inspector): "Clickable elements must be focusable and should have
  interactive semantics" on the login + language `<form>`s.** The bundled `htmx`
  (`static/django_htmx/htmx.js:2868`, `initButtonTracking`) attaches a `click` listener to **every
  `<form>`** to track the last-clicked submit button. Firefox's keyboard check reads that listener
  as "clickable" and flags the (non-interactive) form. This is **not a WCAG violation** — every
  control inside each form is natively keyboard-operable; the form itself has no mouse-only action.
  No code change (removing the listener would break htmx button tracking).
- **AAA items (2.5.5 target size, 1.4.8 line height):** initially documented as out of the agreed
  A+AA scope; subsequently **remediated site-wide** at the client's request — see
  **Round 3** below.
- **Known tool limitation (round 1):** axe-core does not correctly convert CSS **OKLCH** colours for
  its `color-contrast` rule, so white text on Tailwind v4 `bg-blue-600` (oklch) is flagged even
  though the real browser-rendered contrast is 5.25:1 (passing). This affects the shared navbar
  Logout button on staff pages only.

## Round 3 — AAA remediation: 2.5.5 Target Size (Enhanced) + 1.4.8 Line Height (2026-01-03)

Both AAA criteria were remediated site-wide (not just the landing page), so the whole
patient-facing surface — shared components included — now meets the enhanced minimums.

### 1.4.8 — line height ≥ 1.5× font size
- **Implementation:** one unlayered `:where(h1,…,td,th,span,a,button,label,legend,select,textarea,
  input) { line-height: 1.5; }` rule appended to `static/src/input.css` (rebuilt with
  `@tailwindcss/cli`). Unlayered, it overrides Tailwind's bundled `text-*` line-heights
  (text-xs 1.33 … text-5xl ≈1.04) and the few explicit `leading-*` classes.
- **Verified:** live-measured line-height ratio ≥1.5 on every text element of all 9 audited pages
  (landing, login, signup-closed, my-questionnaires, patient-portal, response, schedule-calendar,
  schedule-statistics, patient-list) — **0 failures**.

### 2.5.5 — target size ≥ 44×44 CSS px
- **Shared components** (`base.html`, `navbar.html`, `cotton/button.html`, `cotton/link_button.html`,
  `cotton/create_button.html`, `cotton/filter_dropdown.html`): padding bumps `py-2 → py-3`
  (navbar links, mobile menu, dropdown items, hamburger `p-2 → p-3`, c-button/c-link_button default
  + `sm` sizes, c-create_button, filter-dropdown selects); skip link `focus:py-2 → focus:py-3`;
  language buttons `py-2 → py-3`; footer GitHub link `px-3 py-3`.
- **Page-specific:** login inputs `py-2 → py-3`, "Forgot…" / "email code" links `py-3`;
  my-questionnaires tab buttons `py-2 → py-3` and CTA links `py-2 → py-3`; patient-portal
  toggle/filter/item/apply/clear buttons and search input bumped, media-enlarge button
  `min-h-[44px]` + JS media-modal close button `p-2 → p-3`; response page nav buttons `py-2 → py-3`,
  date-presets `py-1 → py-3`, "Start over" link `min-h-[44px] min-w-[44px]`;
  schedule-calendar toolbar/toggle/modal buttons `py-2 → py-3`, modal close X `p-3`,
  table action links `px-2 py-3`; statistics date inputs `px-3 py-3`; patient-list header action
  links `py-2 → py-3`.
- **FullCalendar:** `.fc .fc-button { min-width: 44px; min-height: 44px }` (its toolbar renders
  compact buttons outside Tailwind classes).
- **Select2 (patient list):** `min-height: 44px` on `.select2-selection` and the inline/dropdown
  search fields (its widgets are plain divs, so template classes can't reach them).
- **Login "Remember me" checkbox (special case):** Chromium **ignores padding on native
  `input[type=checkbox]`** (verified: inline `padding:10px` still yields a 24×24 box), so the
  classic padded-input trick is impossible. Rebuilt as the W3C-recommended pattern: a real
  (transparent, `absolute inset-0`) checkbox covering a **44×44 hit area** inside a clickable
  label, with the visual box drawn by a sibling span driven by `peer-checked:` /
  `peer-focus-visible:` (blue fill + check glyph when checked, focus ring when focused). Input box
  measured **44×44** live; toggling, checked-state styling and focus ring all verified.
- **Verified:** live-measured target-size probe over all 9 audited pages — **0 targets < 44×44**
  (sr-only controls excluded; their effective target is the associated ≥44px label). Full
  axe WCAG 2.2 A+AA re-run after the changes: **0 non-contrast violations** (no regressions).
  Screenshots of landing, login, calendar, patient list and patient portal reviewed: no visual
  breakage.

**Remaining known non-defects:** (1) the OKLCH axe false positive (round 1 note); (2) the htmx
form-listener false positive (round 2 note).

**Tier 1 — A-level (Level 1) fixes, patient-facing or directly in scope (do first):**
1. **Calendar keyboard access (2.1.1, P5)** — add a `dayGridMonth` fallback with focusable day
   cells or an accessible schedule table; this is the largest single gap.
2. **Calendar event modal semantics (4.1.2, P5)** — `role=dialog`/`aria-modal`/`aria-labelledby`,
   focus trap + restore, named close button.
3. **Response-flow heading markup (4.1.2, P2)** — change stray `</h3>` → `</h2>` (line 134).
4. **Staff response (4.1.2/2.4.7/1.3.1, P7)** — port the patient-template fixes: `aria-labelledby`
   on Text/Number, `peer-focus-visible` ring on Likert, `fieldset`/`legend`, focusable alert.
5. **Statistics date-filter labels (1.3.1/3.3.2/4.1.2, P6)** — add `id`/`for`.
6. **Signup `lang`/branding (3.1.1, P9)** — make `templates/account/signup.html` win, or remove
   the signup link (registration is disabled).

**Tier 2 — AA-level fixes:**
7. **Calendar reflow @320 (1.4.10, P5)** — small-screen `dayGridMonth` or labelled scroll container.
8. **Preview "Not answered" contrast (1.4.3, P3)** — `text-gray-400` → `text-gray-600`.
9. **Landing green buttons (1.4.3, P8)** — `bg-green-600` → `bg-green-700/800`.
10. **Statistics tabs (4.1.2, P6)** — apply the WAI-ARIA tab pattern from My Questionnaires.
11. **Landing heading order (2.4.6, P8)** — hero `h4` → `h2`.
12. **Calendar chevron names + scroll focus (1.1.1/2.1.1, P5)** — `aria-label` on prev/next,
    `tabindex` on scroller.
13. **Portal Bokeh figure name (1.1.1, P4)** — set `aria_label` in `utils.py` + data-table alternative.
14. **Table `th scope` + captions (1.3.1, P6)** — all statistics tables.

**Tier 3 — polish / latent:**
15. Calendar event colour-only state (1.4.1) + grey-event contrast (1.4.3) + `title` tooltip (1.4.13).
16. Navbar desktop Instruments dropdown `aria-expanded`/`aria-controls`/Escape (2.4.11/4.1.2).
17. Portal FA glyphs in headings `aria-hidden` (2.4.6).
18. List "Answer" link + disabled button target/contrast (2.5.8/1.4.3).
19. Replace response-flow `alert()`/`confirm()` with live-region banner + dialog (4.1.3/3.3.1).

**Verification loop (re-run after each tier):**
- axe-core (`wcag2a/2aa, wcag21a/2aa, wcag22a/2aa`) on all pages, patient + staff contexts.
- 320-px reflow + 200%-zoom on every page (calendar is the expected remaining failure).
- Keyboard walk: calendar navigation, Likert focus, filter dropdowns, modals.
- Final sign-off: Orca/NVDA (or Guidepup virtual-screen-reader in CI) pass on a display.

---

## Appendix — runtime evidence (this audit)

- Server: Django 6.1.4 dev server on `127.0.0.1:8002` (PostgreSQL `chaviprom`).
- Sessions: patient `a11y_patient`, staff `a11y_staff`.
- axe: **0 critical/serious violations** on `my-questionnaires`, `my-portal`, `response-q1`,
  `response-q2`, `login`. Violations found on `schedule-calendar` (contrast, `role-img-alt`,
  `scrollable-region-focusable`), `schedule-statistics` (2× `label`), `patient-list`/
  `patient-detail` (contrast, 22 nodes), landing (green contrast), signup (`html-has-lang`,
  `target-size`).
- Reflow@320: **PASS** on all patient pages; **FAIL** on `schedule-calendar` (494 px).
- Probes: Likert focus ring renders; preview builds + has contrast failure; portal filter is
  keyboard-accessible; calendar grid not keyboard-reachable; login error focus lands on alert.
- Harnesses + results: `/tmp/a11y-audit2/{harness.js,harness2.js,harness3.js}` and
  `results.json`, `results2.json`, `results3.json`.

*Note: HCP/staff pages (patient list/detail, REDCap admin, exports) were out of the stated
patient-facing scope but share the same contrast issues seen on `patient-list`/`patient-detail`
(22 axe contrast nodes each); a follow-up sweep is recommended.*
