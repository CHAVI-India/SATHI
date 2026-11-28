# Accessibility Audit Report — `templates/` + Rendered-Page Verification

**Scope:** 190 HTML templates (Django + django-cotton, Tailwind CSS v4, HTMX, Bokeh, FullCalendar v6, select2, allauth)
**Standard:** WCAG 2.x (per https://www.w3.org/WAI/standards-guidelines/wcag/)
**Method:**
1. Static template + inline-JS code review (Phase 1)
2. **Runtime verification** (Phase 2): live server (Django 6.1.3, `127.0.0.1:8001`), Playwright 1.65 + axe-core (`wcag2a/2aa, wcag21a/2aa, wcag22a/2aa`) across **25 rendered pages** in three contexts (unauthenticated, staff/HCP, patient), plus targeted keyboard/DOM probes (focus visibility, tab order, dialog semantics, library-rendered UIs).
3. **Supplementary tooling** (Phase 3): Playwright reflow@320 px / 200 %-zoom emulation, HTMX-after-swap axe re-runs, **pa11y 10** (htmlcs + axe engines, scripted login) across 22 pages, and a **screen-reader walker journey** (real Tab presses + Chromium a11y-tree + live-region monitoring). `@guidepup/virtual-screen-reader` installed for CI; full Orca/NVDA pass needs a display.

**Test accounts created (dedicated, in `chaviprom` DB):**
- `a11y_patient` / `A11yPatient!2026` — Patient profile (A11Y-001), "Patient Group" perms, 2 assigned questionnaires (Likert+Media, and Date/Time/DateTime)
- `a11y_staff` / `A11yStaff!2026` — superuser + Provider profile (institution-scoped access)

**Summary: 29 findings — 9 verified at runtime as Critical/High in Phase 2, plus 5 more surfaced in Phase 3 (reflow failures, focus loss after every state change, calendar keyboard-unreachability, extra contrast hits, unlabeled portal inputs). The runtime + cross-tool passes confirmed most static findings and corrected a few (Likert radios *are* correctly labelled; the gap is the missing focus ring).**

| Severity | Count | Examples |
|---|---|---|
| Critical (A) | 9 | Empty `lang` on every page, unnamed navbar select on every page, 75 contrast failures, keyboard-only-dead widgets, unnamed record button |
| High (A/B/C) | 11 | Invisible focus (Likert — **no `peer-focus*` rule, C3**), 5 dialogs without dialog semantics, no skip link, FullCalendar keyboard-unreachable + ARIA-broken (C7), Bokeh non-accessible, **320 px reflow failures (C1)**, **focus dropped to `body` on every state change (C2)** |
| Medium | 7 | Toasts un-announced, no status live-regions (C9), table/heading semantics, redundant roles, **unlabeled portal/modal/file inputs (C6)** |
| Low | 2 | `alert()` usage, button-navigation anti-pattern, **contrast hits beyond axe's 75 nodes (C10)** |

---

## PART A — RUNTIME-VERIFIED FINDINGS (axe + DOM probes)

### A1. `<html lang="">` on ALL 25 pages — **WCAG 3.1.1 Language of Page (A)** — *NEW, site-wide*

`axe html-has-lang` fails on **every** page (serious). Root cause found: `chaviprom/settings.py` L115-124 omits `django.template.context_processors.i18n` from `TEMPLATES[0]['OPTIONS']['context_processors']`, so `{{ LANGUAGE_CODE }}` in `templates/base.html` L5 renders **empty**. The custom `language_fonts` processor provides fonts only.
**Fix (1 line):** add `'django.template.context_processors.i18n',` to the context_processors list.

### A2. Language `<select>` has no accessible name — **WCAG 4.1.2 (A)** — *verified critical*

`axe select-name` (critical impact) on **24 of 25 pages** — the desktop navbar language selector (`navbar.html` L122; mobile L319 is inside `lg:hidden` so desktop DOM only). Confirms static finding C2; this one alone makes every page non-conformant.
**Fix:** `<label class="sr-only" for="...">Language</label>` + `id`, or `aria-label="{% translate 'Language' %}"`.

### A3. Color-contrast failures — **WCAG 1.4.3 (AA)** — *verified, 75 nodes across 15 pages*

Measured ratios from axe on rendered pages:

| Element | Colors | Ratio | Needed |
|---|---|---|---|
| `text-gray-400` ID lines (`construct_scale_list_table`, `likert_scale_list_table`, `range_scale_list_table`, `item_list_table`, patient cards) | #99a1af / #fff | **2.6:1** | 4.5:1 |
| `text-gray-300 italic` "unmapped" text (redcap patient-ids) | #d1d5dc / #fff | **1.47:1** | 4.5:1 |
| White on green success buttons/badges (`c-button variant=success`, patient-detail link, next-btn) | #fff / #00a63e | **3.21:1** | 4.5:1 |
| select2 placeholder "Search for a patient…" (staff-response, patient-list) | #999999 / #fff | **2.84:1** | 4.5:1 |
| "Phase 1/3" / elapsed timer (prom-review, `text-gray-400`) | #99a1af / #fff | 2.6:1 | 4.5:1 |
| "Audio Recording Area" (media_recorder, `text-gray-500` over custom bg) | — | <4.5 | 4.5:1 |
| `.text-blue-500` "Details load with plots" (prom-review) | blue-500 / white | <4.5 | 4.5:1 |
| `#6a7282` on `#eff6ff` (redcap filter chip) | — | 4.44:1 | 4.5:1 |

Plus **21 incomplete** contrast checks axe cannot resolve (manual review needed).
**Fix:** sweep `text-gray-400→gray-600`, `text-gray-300→gray-500` for active content, `text-red-500→red-700` for errors, darken the success green or use darker text; re-run axe to confirm.

### A4. Unnamed Record button in media recorder — **WCAG 4.1.2 (A)** — *verified critical*

`axe button-name` on staff-response page: `.record-btn` (`promapp/components/media_recorder.html` L57) — round red button, icon-only, no `aria-label`. Stop (L63) and Pause (L69) are hidden in the initial state (axe can't see them; same defect when visible). This component is on the **patient** response path (Media questions) and on staff-response.
**Fix:** `aria-label="Record"` / `"Stop recording"` / `"Pause recording"` + `sr-only` span.

### A5. Item-filter options not keyboard accessible — **WCAG 2.1.1 (A)** — *verified by tab-walk*

`patientapp/patient_portal.html`: 6 `.item-option` rows are plain `<div>`s (no `tabindex`, no `role`, no button semantics). Tab-walk from the (now-open) filter panel lands on: search input → **scrollable region (non-focusable)** → Apply → Clear → out of panel. **Keyboard users cannot select any item filter.**
**Fix:** make each option a `<button aria-pressed>` (or `<input type="checkbox">` inside `<label>`); add `aria-expanded`/`aria-controls`/Escape handling to `#item-filter-button`.

### A6. No visible keyboard focus on key controls — **WCAG 2.4.7 (A)** — *verified by computed-style probe*

Focused each control and measured the computed `outline`:
- **Likert radio options** (`questionnaire_response.html` / `staff_questionnaire_response.html`): input is `class="peer sr-only"`; **zero `peer-focus` styles exist** (0 occurrences in templates). Focus ring appears on the off-screen input only → invisible. 8 options on the tested question. This is the primary answer control for patients.
- **Navbar hamburger** ("Open main menu"): computed `outline: 3px none …` → invisible.
- **"Sign Out", "Previous Question", "Next Question"** buttons: outline suppressed, no ring delta → invisible.

**Fix:** add `peer-focus-visible:ring-2 … peer-focus-visible:ring-offset-2` to `.option-content`; add `focus:ring-2 focus:ring-white` (or similar) to the hamburger and the nav/question buttons (pattern already used correctly by `c-button`).

### A7. Five dialogs without dialog semantics / focus management — **WCAG 4.1.2 (A), 2.4.3 (A)** — *verified*

DOM probe of rendered modals:

| Modal | `role="dialog"` | `aria-modal` | `aria-labelledby` | Close button name |
|---|---|---|---|---|
| `#rc-modal` (redcap) | — | — | — | **none** (✕ icon only) |
| `#bulk-save-modal` (redcap) | — | — | — | **none** |
| `#eventModal` (calendar) | — | — | — | **none** |
| `#modal-container` (global HTMX shell, base.html) | — | — | — | — (shell has no close button) |
| `openImageModal()` JS-built (prom_review/patient_portal) | — | — | — | **pointer-only close** (backdrop click) |

No focus-trap or focus-restore code found in any template/JS; only the calendar modal has an Esc handler.
**Fix:** shared dialog JS (move focus in, trap Tab, Esc close, restore focus) + `role="dialog" aria-modal="true" aria-labelledby` on each container. `treatment_confirm_delete.html` shows the correct markup pattern to reuse.

### A8. FullCalendar gaps — **WCAG 1.1.1 / 4.1.2 (A), 2.1.1 (A)** — *verified on schedule-calendar*

- `.fc-icon-chevron-left/right` have `role="img"` with **no alt** (`axe role-img-alt`).
- `.fc-scroller-liquid-absolute` scrollable region **not focusable** (`axe scrollable-region-focusable`).
- **0 focusable cells** in the rendered timegrid — day navigation is pointer-only (FullCalendar v6 exposes `tabindex` on day cells only in the dayGrid view; the timeGrid day view leaves cells non-focusable).
- No `<nav aria-label>` wrapper around the calendar.
**Fix:** `aria-label` on the two chevron icons (or drop `role="img"`), wrap calendar in labelled `nav`, enable FullCalendar `nav`/keyboard options or provide a day-grid view toggle.

### A9. Bokeh plots: no accessible name, no data alternative, no keyboard access — **WCAG 1.1.1 / 2.1.1 / 4.1.2 (A)** — *verified in code + rendered DOM*

All 4 `figure()` calls in `patientapp/utils.py` (L885, L1206, L1442, L1598) pass only `width/height/tools/axis` — **no figure `title`, no `aria_label`/`aria_roledescription`** (Bokeh ≥3.4 AriaMixin), no non-visual data table. The rendered plot containers (`#plot-*`) contain "Queued for loading…" with **no `aria-live`/`aria-busy`**, so screen-reader users get neither load state nor plot content. (Plot dispatch needs the Celery worker; charts are supplementary since item cards repeat the data, but the trend is only visible in the plot.)
**Fix:** set `p.aria_label = f"{construct} scores over time"` (+ `aria_roledescription="line graph"`), and add `aria-busy="true"` + `aria-live="polite"` to the plot container while loading.

### A10. `target-size` (WCAG 2.5.8, AA) — **Sign In / Sign Up links 17px tall** on the signup page (axe: 46.7×17, 52.9×17; min 24×24). Low-traffic but trivial: add `px-3 py-1.5` to those links.

### A11. Heading order on rendered landing page — **1→4 skip confirmed** (`h1 SATHI` → `h4` subtitle → `h3` cards). `axe heading-order` not in the default WCAG tags but a 1.3.1 smell; fix `index.html` levels to `h2/h3`.

### A12. No skip-to-content link on any rendered page — **WCAG 2.4.1 (A)** — *verified (`skipLink: found:false`)*.

### A13. Modals/panels expose no expanded state — **WCAG 4.1.2 (A)** — *verified*: navbar "Instruments" trigger has `aria-haspopup="true"` but **no `aria-expanded`** and none is ever updated by the dropdown JS; item-filter button same; media-recorder Audio/Video toggle buttons have no `aria-pressed`; `#toggle-response-history` relies on Show/Hide text only.

### A14. Static findings confirmed unchanged at runtime
- `role="button"` links in `mfa/index.html` (7×).
- Toast container in `base.html` has **no `role="status"`/`aria-live`** (and login-failure produced no toast at all — allauth re-renders errors inline, so the toast path is rarely exercised; when it is, it announces nothing and auto-dismisses in 2 s — WCAG 2.2.1 + 4.1.3).
- `redcap/patient-ids` page took >20 s to first-render (external REDCap call on page load) — not an a11y SC per se, but the long un-communicated wait interacts with 2.2.2/1.4.13; add a visible "Loading…" indicator.
- Tables: `th` without `scope` renders but screen readers fall back to column-1 assumption — still add `scope="col"` (static finding H4 stands).

---

## PART B — STATIC-ONLY FINDINGS (template review; not exercised in rendered test data)

### B1. Unlabeled response inputs on the **Text/Number** code path — `promapp/questionnaire_response.html` L204-213 (and staff L182-188)
The manually-rendered `<textarea>`/`<input type="number">` for `response_type == 'Text'/'Number'` have **only a placeholder** — no `<label>`/`aria-labelledby` to the question `<h3>`. **Not currently rendered** (test data contains only Likert/Date/Time/DateTime/Media items — those *do* have proper labels: Likert via wrapping `<label>`, Date/Time via Django split widgets with labels). **Latent A-level failure** that activates as soon as a Text/Number item is created. Fix: `aria-labelledby` pointing at the question heading id.

### B2. Unlabeled selects (static list, ~14) — navbar ×2 (verified A2), `cotton/language_selector.html`, `patientapp/partials/diagnosis_block.html`, `patientapp/redcap/*` (6×), `redcap/wizard/step3_form_mapping.html` ×2. None of these pages' variants were all rendered in Phase 2, but the pattern is identical to the verified navbar one.

### B3. Unlabeled inputs (static list) — `likert_option_row.html` ×4 (order/value/text/emoji), `likert_scale_form.html` emoji field, `patientapp/redcap/redcap_patient_ids.html` modal ID + search, `redcap_match_submissions.html`, `redcap_field_mappings.html` filter. (The modal/search ones sit inside non-rendered dropdowns; axe skips `display:none` subtrees — they will fail when opened.)

### B4. 9 icon-only buttons (static) — Record/Stop/Pause verified (A4). Remaining 6: `cotton/hcp_results/construct_fieldset.html` L12 (fieldset toggle — used via `promapp/partials/results_container.html`), `global_schedule_calendar.html` L163 + `redcap_patient_ids.html` L302/377 (close ✕ — verified nameless in A7), `likert_option_row.html` L61 (delete), `search_form.html` L83 (clear ✕).

### B5. Form errors not associated — **0 `aria-invalid` / 0 `aria-describedby`** in all 190 templates (3.3.1/4.1.2).

### B6. Contrast class sweep (static) — `text-red-500` error text ≈2.9:1 (`item_create.html` L139/156/165, `cotton/form_dropdown.html` L73), `text-orange-500`/`text-red-500` icons (1.4.11 non-text 3:1), `text-gray-400` active text (verified in A3).

### B7. Color-only information (partially mitigated) — calendar event availability (blue/gray + legend); `✓/⚠` threshold glyphs in `topline_vertical_tabs.html` (add `aria-hidden` + sr-only text).

### B8. `construct_equation_form.html` L310 — item cards are `onclick` divs + drag-and-drop only (2.1.1). Not exercised in Phase 2 (requires a composite construct scale with items); static evidence is conclusive.

### B9. Heading hygiene — `index.html` verified (A11); `base.html` language-selector `<h3>`; hcp_results cards jump h4/h5 inside host sections; decorative SVGs in headings not `aria-hidden` (e.g. `patient_portal.html` L43/88).

### B10. `alert()` dialogs (10+ call sites) and `<button onclick=window.location>` navigation pattern in `cotton/button.html`; `cotton/link_button.html` defaults `href="#"`.

---

## PART C — SUPPLEMENTARY TOOLING (Phase 3): extended harness, pa11y cross-scan, SR-walker journeys

Tools added on top of axe-core: **Playwright reflow/zoom emulation**, **HTMX-after-swap axe re-runs**, **pa11y 10 (htmlcs + axe engines)** with scripted login, and a **screen-reader walker journey** (real Tab key presses + Chromium a11y-tree inspection + live-region monitoring). `@guidepup/virtual-screen-reader` is installed and available for CI (jsdom-based, no machine setup); the full Guidepup Orca/NVDA pass needs a display and is recommended as the final sign-off.

### C1. Reflow failures at 320 px (WCAG 1.4.8) — axe does not test this
| Page | 320 px viewport scrollWidth | Status |
|---|---|---|
| `schedule-calendar` | **498 px** | **FAIL** — FullCalendar time-grid columns don't reflow; ~178 px of content unreachable on a narrow phone |
| `response-q1` | **348 px** | **FAIL** — Likert option row / media overflows by 28 px |
| index, login, patient-list, patient-detail, prom-review, questionnaire-list, redcap-patient-ids, patient-portal, my-questionnaires | 320 px | PASS |

**200 % zoom (1.4.4 proxy, 720 px viewport):** response-q1, patient-portal, my-questionnaires — no horizontal overflow. PASS.

### C2. Focus loss after every state change (WCAG 2.4.3) — new, runtime-verified
Four flows were walked with a real keyboard after each mutation:
| Flow | Focus after | Verdict |
|---|---|---|
| Login submit with wrong password | `body` | FAIL — error text appears at form bottom, unassociated, never focused |
| Answer Likert option → auto-advance to next question | `body` | FAIL — SR/keyboard user loses position on every answer |
| Patient portal: apply item filter (`htmx.ajax` plot reload) | `body` | FAIL |
| PRO Review: click second topline tab | stays on tab button | PASS (`aria-selected` also updates correctly) |

### C3. No visible focus indicator on Likert options (WCAG 2.4.7) — new, undetectable by axe
The Likert radio is `sr-only` (`position:absolute`, visually hidden) and the visible card is styled only with `peer-checked:*`. There is **no `peer-focus*` rule anywhere** in the template. Computed-style comparison of focused vs unfocused cards: identical (`outline: 3px none`, same border color, `box-shadow: none`). Screenshot: `phase3/likert-focused.png`. A keyboard user pressing Tab through options gets zero visual indication of position. Fix: add `peer-focus-visible:ring-2 peer-focus-visible:ring-blue-500 peer-focus-visible:ring-offset-2` (or equivalent) to `.option-content`.

### C4. Login / form errors: no announcement, no association (WCAG 3.3.1, 4.1.3) — runtime-verified B5
Allauth's error ("The username and/or password you specified are not correct") renders **below the submit button** as plain red text: 0 `aria-live`/`role=alert` regions on the page before or after submit, 0 `aria-invalid`/`aria-describedby` on the inputs, focus stays on `body`. Screen-reader users get no error announcement at all. Same pattern applies to every Django-form error re-render (0 `aria-invalid` in all 190 templates, B5).

### C5. Unnamed icon buttons — confirmed at runtime (pa11y H91.Button.Name)
- Media recorder `record-btn` / `stop-btn` / `pause-btn`: `aria-label: null`, empty text (SVG-only) — on **both** patient response and staff response pages (confirms A4, now runtime-proven).
- Modal close ✕ buttons: `#rc-modal`, `#bulk-save-modal` (redcap-patient-ids) and `#eventModal` (schedule-calendar) — icon-only, no name.

### C6. Unlabeled text/file inputs beyond the static list (pa11y F68 / H91)
- `#item-search` (patient portal) — placeholder only, no label/aria-label.
- `#modal-text-input` (`name=modal_study_id`, redcap patient-ids modal) — placeholder only.
- Hidden `input[type=file]` (`response_media_*`, `.media-file-input`) — no label association; only the adjacent "or upload" button (which itself is named) gives context.

### C7. FullCalendar is keyboard-inaccessible and ARIA-broken (WCAG 2.1.2, 4.1.2, 1.4.8)
- 12 consecutive Tab stops from the top of the schedule-calendar page **never leave the site header** (nav links → user menu → language select). The calendar grid is not reachable by keyboard.
- Day cells carry **empty `aria-label`s** (`""`), and 8 nodes use `role="presentation"` while containing semantic children (htmlcs F92/ARIA4) — FullCalendar's scrollgrid markup breaks its own table semantics.
- Combined with C1 (320 px overflow) the calendar fails on three principles simultaneously.

### C8. Heading order broken at runtime (htmlcs G141)
- `prom-review`: an `<h3>"Loading PRO Review"` **precedes the page `<h1>"PRO Review"`**, then the sequence runs H1→H4 (skip), H3, H4, H3… — matches the static B9 finding, now with real order evidence.
- `staff-home`: H1→H4 skip ("Self Report…" card); `patient-list`: H3 with no intervening H2; `response-q1`: question H3 under a bare H1.

### C9. Zero live regions on patient-facing flows (WCAG 4.1.3)
`[aria-live]/[role=alert]/[role=status]` count on **patient-portal: 0** (filter apply + plot reload is silent to SR users) and on the response page: 0 (auto-advance is silent, and C2 shows focus drops to body). The only status message in the app is the success toast (A14: `aria-live` present but 4 s auto-dismiss, no pause mechanism).

### C10. Contrast hits beyond axe's 75 nodes
htmlcs's own contrast engine flagged 3 additional elements (G18.Fail) on patient-list, prom-review, staff-response, plus G145.BgImage on index/staff-home (text over background image — the SATHI hero art). These fold into the A3/B6 contrast sweep; verify with Stark after the Tailwind class fixes.

### Cross-tool note: what each engine uniquely contributed
- **axe-core**: structure/ARIA (lang, select-name, contrast, image-alt, th-headers, button-name basics).
- **pa11y/htmlcs**: form-without-submit (H32.2 — the `onchange` language forms and HTMX filter forms; low severity), optgroup suggestions (H85.2), heading-nesting detail (G141), position:fixed bypass notes (1.4.10).
- **Reflow/zoom emulation**: C1/C2 — entirely invisible to both engines.
- **SR-walker**: C2/C3/C4/C7/C9 — focus behavior, focus visibility, announcement gaps, and keyboard reachability. None of these are detectable by static or DOM-only scanning.

---

## Prioritized remediation plan (updated)

1. **One-line fix, site-wide impact:** add the i18n context processor (A1) + label the navbar language select (A2). These two remove the 2 most widespread axe failures on every page.
2. **Patient response path:** `peer-focus-visible` rings on Likert options (**C3**, new), move focus to the new question heading on auto-advance/Next (**C2**), `aria-label` on Record/Stop/Pause (A4/**C5**), `aria-labelledby` on Text/Number inputs (B1), Bokeh `aria_label` + plot-container live region (A9/**C9**), `aria-expanded`/`aria-controls`/Esc on item filter + make options real buttons (A5/A13).
3. **Form errors, all sites:** render validation errors inside a `role="alert"` container, set `aria-invalid` + `aria-describedby` on the offending fields, and move focus to the first error (**C4**, B5) — one shared allauth/custom-forms template change + a small JS helper.
4. **Global shell:** skip link (A12), toast live-region + longer/extendable timeout (A14/**C9**), navbar dropdown keyboard access + `aria-expanded` sync (A13), shared modal a11y JS (A7/**C5**: name all close ✕ buttons; Esc/keyboard close for the click-to-close backdrops flagged G90).
5. **Unlabeled inputs:** `#item-search`, `#modal-text-input`, modal file input (**C6**), plus the B3 static list.
6. **Contrast sweep** per the A3 table + B6 + **C10** (Stark-verify after); re-run axe to verify (75 failing nodes + 3 htmlcs).
7. **Calendar:** keyboard reachability or a `dayGridMonth` fallback with labelled day cells (empty `aria-label`s, **C7**), fix 320 px time-grid overflow (**C1**), chevron alt/label, labelled nav wrapper (A8); `target-size` padding on Sign In/Sign Up (A10).
8. **Heading hygiene:** fix the `Loading PRO Review` loader (use non-heading text or `role="status"`), correct H1→H4 skips (staff-home, patient-list, response-q1) (**C8**, B9); `scope="col"` + captions on tables.
9. **Verification loop:** re-run the full Phase-2 + Phase-3 harnesses after each batch (`/tmp/a11y-audit/audit.js`, `phase3/extend.js`, `phase3/pa11y-run.js`, `phase3/sr-journey.js`); target = 0 critical/serious axe violations, no horizontal overflow at 320 px, focus retained/moved on all state changes, and a final Orca (or NVDA) pass via Guidepup on a display-capable machine.

## Phase-3 artifacts
- Extended harness: `/tmp/a11y-audit/phase3/extend.js` (reflow@320, 200 %-zoom proxy, HTMX-after-swap axe), results in `phase3/results.json` + screenshots
- pa11y: `phase3/pa11y-run.js` (22 URLs, scripted login via pa11y actions), `phase3/pa11y-detail.js` (per-element selectors), `phase3/pa11y-summary.json`
- SR-walker: `phase3/sr-journey.js`, `phase3/sr-journey.json`, `phase3/likert-focused.png`
- Installed: `@guidepup/virtual-screen-reader`, `@guidepup/playwright` (CI-usable without machine setup); full Orca/NVDA automation requires a display
- pa11y CLI note: v10 has **no `--cookie` flag** — authenticated pages need the JS API + login actions (or a `set-lang`-style cookie bootstrap)

## Phase-2 artifacts
- Harness: `/tmp/a11y-audit/audit.js` (25-page axe scan + 11 targeted probes), `inspect-response.js`, `inspect2.js`, `inspect-plot.js`
- Raw results: `/tmp/a11y-audit/results.json`
- Screenshots: `/tmp/a11y-audit/{login,prom-review,prom-review2,calendar,portal,response,response-q2,response2}.png`
- Server: Django dev server on `127.0.0.1:8001` (started for this audit; stop with `kill $(ss -tlnp | grep :8001 | grep -oP 'pid=\K[0-9]+')`)

## Known limitations of Phase 2
- Bokeh charts rendered with **empty data** (test patient's construct had no matching submissions; plot dispatch also needs the Celery worker) — a11y attributes assessed from code (A9 conclusion is code-based, rendering was confirmed only structurally).
- FullCalendar rendered with **0 events** (institution has no scheduled questionnaires for the provider) — focusability findings come from the rendered grid, which is event-independent.
- HTMX-swap states **now partially walked** (Phase 3): login error re-render, Likert auto-advance, portal filter apply, prom-review tab switch — all re-audited with axe + focus inspection. Post-submit success screens and media-upload completion states still not walked.
- axe does not cover every SC: 1.4.4/1.4.8/1.4.12 (resize/reflow/spacing — **now covered by Phase 3 emulation** for 12 pages), 1.4.13 (hover/focus content — the navbar `group-hover` dropdowns are a candidate), 2.5.3 (label-in-name), 3.2.x (consistency) remain manual-review items; a real NVDA/VoiceOver/Orca pass (via Guidepup on a display-capable machine or by hand) is still the recommended final sign-off.
