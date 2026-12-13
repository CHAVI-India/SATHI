# SATHI Patient-Facing Pages — WCAG 2.2 Audit Results & Remediation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Document a page-by-page WCAG 2.2 audit of the five patient-facing pages (login, my questionnaires, questionnaire response, patient portal, profile) and provide the bite-sized tasks to remediate every gap found.

**Architecture:** Part 1 of this document is the audit: each page is assessed against every success criterion in `docs/WCAG_2.2_Accessibility_Checklist.md`, with a status per criterion (Compliant / Partially Compliant / Non-compliant / Not Applicable) and a justification for every N/A. Part 2 is the remediation plan: one task per finding-cluster, each with failing test → fix → passing test → commit. The audit is static (template + view + JS code review) and is cross-referenced with the prior runtime audit in `templates/AUDIT-ACCESSIBILITY.md` (axe-core + pa11y + Playwright reflow/zoom + SR-walker, 2026-12); findings verified there are marked *(runtime-verified)*.

**Tech Stack:** Django 5/6 (allauth), django-cotton components, Tailwind CSS v4 (compiled `static/src/output.css`), HTMX, Bokeh, vanilla JS in templates.

**Spec:** `docs/WCAG_2.2_Accessibility_Checklist.md` (the WCAG 2.2 success-criterion checklist this document audits against).

## Global Constraints

- Target conformance level: **WCAG 2.2 AA** (all A and AA criteria must be addressed; AAA items are documented but only remediated where cheap and noted as such).
- Conformance scope is the five patient pages below **plus the shared chrome** (`templates/base.html`, `templates/navbar.html`) that every one of them inherits. Staff-only UI that is *not rendered for patient users* (e.g. the navbar "Instruments" hover dropdown, which requires `promapp.view_questionnaire`) is out of scope and marked N/A with that justification.
- All UI strings must remain wrapped in `{% translate %}` / `{% blocktranslate %}` (i18n) — the app is multilingual (en-gb, hi, etc.). New `aria-label` values must be translatable via template tags, not hard-coded in JS where avoidable.
- Do not change server-side behaviour (scoring, interval checks, draft logic) unless a task explicitly says so.
- Django tests run via `./manage.py test <app>` with the test DB; the app's settings module is `chaviprom.settings`.
- Tailwind classes used in fixes must exist in the compiled `static/src/output.css` (rebuild with the project's `npm run build` / Makefile target if a new class is needed; prefer classes already used elsewhere in the templates).

---

## 1. Audit scope and method

### 1.1 Pages audited

| # | Page | URL (patient) | View | Primary templates |
|---|------|---------------|------|-------------------|
| 1 | Login | `/account/login/` | `chaviprom.views.PatientLoginView` (allauth `LoginView`) | `templates/account/login.html` (+ `request_login_code.html`, `confirm_login_code.html`, `login_by_code.html` as the alternate code path) |
| 2 | My Questionnaires | `/promapp/my-questionnaires/` | `promapp.views.MyQuestionnaireListView` | `templates/promapp/my_questionnaire_list.html` |
| 3 | Questionnaire Response | `/promapp/questionnaire/<pk>/response/` | `promapp.views.QuestionnaireResponseView` | `templates/promapp/questionnaire_response.html`, `templates/promapp/components/media_recorder.html`, `templates/promapp/components/simple_audio_player.html` |
| 4 | Patient Portal | `/patientapp/my-portal/` | `patientapp.views.patient_portal` | `templates/patientapp/patient_portal.html`, `partials/patient_portal_plots.html`, `partials/patient_portal_media_card.html` |
| 5 | Profile | `/account/profile/` | `chaviprom.views.ProfileView` | `templates/account/profile_base.html`, `templates/account/profile.html` (tab siblings `mfa/index.html` noted where relevant) |

**Shared chrome (audited once, applies to all 5 pages):** `templates/base.html` (document, header, main, language section, toasts, footer, modal container) and `templates/navbar.html` (for patient users the desktop nav renders: Home, My Questionnaires, My Portal, My Profile, Logout; on mobile the hamburger menu).

### 1.2 Method

1. Static review of every template in scope, the views/forms that feed them (`promapp/views.py`, `promapp/forms.py`, `patientapp/views.py`, `chaviprom/views.py`), and the inline JS.
2. Contrast ratios computed programmatically (WCAG relative-luminance formula) for each fg/bg pair actually used.
3. Runtime evidence from the prior audit (`templates/AUDIT-ACCESSIBILITY.md`, Phase 2+3: axe-core `wcag2a/2aa + wcag22a/2aa`, pa11y 10, 320 px reflow + 200 % zoom emulation, SR-walker) is cited where the same page/element was exercised. Test accounts `a11y_patient` / `a11y_staff` exist in the dev DB for re-runs.
4. Status legend: **C** = Compliant, **P** = Partially Compliant, **NC** = Non-compliant, **N/A** = Not Applicable (justified).

### 1.3 Findings register (IDs used by the remediation tasks)

| ID | Page | SC | Sev | One-line description |
|----|------|----|-----|----------------------|
| G1 | all | 3.1.1 A | Critical | `<html lang="">` on every page — i18n context processor missing in `settings.py` |
| G2 | all | 2.4.1 A | High | No skip-to-content link |
| G3 | all | 4.1.3 AA, 2.2.1 A | High | Toasts: no `role="status"`/`aria-live`, 2 s auto-dismiss with no dismiss/pause |
| G4 | all | 4.1.2 A, 2.4.7 AA | High | Navbar hamburger: no visible focus, `aria-expanded` never updated (runtime-verified) |
| G5 | all | 2.4.10 AAA | Low | Base language section heading is `<h3>` regardless of page heading structure |
| L1 | 1 Login | 1.3.5 AA | Medium | No `autocomplete` on username/password inputs |
| L2 | 1 Login | 3.3.1 A, 4.1.3 AA, 3.3.3 AA | High | Form errors: plain unassociated text, no `aria-invalid`/`aria-describedby`, no focus, no live region (runtime-verified: focus drops to `body`) |
| L3 | 1 Login | 1.3.1, 2.4.10 | Low | Only heading on page is `<h3>` (c-card title) — no h1/h2 |
| L4 | 1 Login | 2.5.8 AA | Low | "Remember me" checkbox 16×16 px (< 24×24) |
| L5 | 1 Login (code path) | 1.3.5 AA | Low | `login_by_code.html` email input has no `autocomplete="email"` |
| Q1 | 2 Questionnaires | 4.1.2 A | High | Tabs use `role="tab"`/`role="tabpanel"` without a `role="tablist"`, no `aria-labelledby`, no arrow-key support |
| Q2 | 2 Questionnaires | 1.4.3 AA | High | Primary CTAs: white on `bg-green-600` (3.30:1) and white on `bg-amber-600` (3.19:1) |
| R1 | 3 Response | 2.4.7 AA | High | Likert option cards: invisible keyboard focus (input is `sr-only`, no `peer-focus*` ring) (runtime-verified) |
| R2 | 3 Response | 2.4.3 A, 2.4.7 | High | No focus management: auto-advance, Next/Previous, Save & Continue all leave focus on `body` (runtime-verified) |
| R3 | 3 Response | 3.3.2 A, 4.1.2 A | High | Text/Number inputs have placeholder only (no label/`aria-labelledby`); Range slider has no accessible name (runtime-verified for Text/Number) |
| R4 | 3 Response | 4.1.2 A | Critical | Media recorder Record/Stop/Pause: icon-only buttons, no accessible name (runtime-verified) |
| R5 | 3 Response | 4.1.2 A, 1.3.1 | Medium | Progress bar has no `role="progressbar"`/`aria-valuenow` |
| R6 | 3 Response | 2.4.10 AAA | Low | Heading order h1 → h3 (question) → h2 (thank-you) (runtime-verified htmlcs G141) |
| R7 | 3 Response | 1.4.1 A | Medium | Likert selection state conveyed by colour only (blue→green) |
| R8 | 3 Response | 1.4.3 AA | High | "Next Question" white on green-600 (3.30:1); "Skip to Submit" white on orange-600 (3.56:1); selected Likert option white on green-600 (3.30:1) |
| R9 | 3 Response | 1.4.10 AA | Medium | 320 px reflow failure: 348 px scroll width (Likert row / media) (runtime-verified) |
| R10 | 3 Response | 3.1.2 AA | Medium | Item/option text silently falls back to another language (view fallback chain) with no `lang` attribute |
| R11 | 3 Response | 3.3.1 A | High | Server-side validation errors: no field association, no focus, field-level errors never rendered (generic banner only) |
| R12 | 3 Response (recorder) | 4.1.2 A, 1.4.1 | Medium | Audio/Video toggle: no `aria-pressed`, active state colour-only |
| R13 | 3 Response (recorder) | 4.1.3 AA, 1.4.3 AA | Medium | Recording status/timer/upload-progress not announced; "Audio Recording Area" 4.47:1 |
| R14 | 3 Response | 3.2.2 A | Documented | Auto-advance on input changes context; mitigations exist (Previous button, Save & Continue, established one-question pattern) — resolved by R2 focus management |
| P1 | 4 Portal | 2.1.1 A | High | Item-filter options are plain `<div>`s — click-only, keyboard-inaccessible (runtime-verified) |
| P2 | 4 Portal | 4.1.2 A | High | `#item-filter-button`: no `aria-expanded`/`aria-controls`; dropdown has no Esc/focus handling |
| P3 | 4 Portal | 3.3.2 A | High | `#item-search` input: placeholder only, no label (runtime-verified) |
| P4 | 4 Portal | 4.1.3 AA, 2.4.3 | High | HTMX plot reload: no live region, focus drops to `body` (runtime-verified) |
| P5 | 4 Portal | 4.1.2 A | Medium | `#toggle-response-history`: no `aria-expanded` |
| P6 | 4 Portal | 1.3.1 | Medium | Response-history table: `th` without `scope`, no caption |
| P7 | 4 Portal | 1.1.1 A, 4.1.2 | High | Bokeh plots: no accessible name, no non-visual data alternative, loading state not announced (code-verified) |
| P8 | 4 Portal (media card) | 2.1.1 A, 4.1.2 A | High | Image "click to enlarge" is `onclick`-only; JS-built modal has no dialog semantics/Esc/focus management (runtime-verified) |
| P9 | 4 Portal (media card) | 1.4.3 AA | Low | "No media response provided" `text-gray-400` on white (2.54:1) |
| P10 | 4 Portal | 1.1.1 | Low | Font-Awesome `<i>` icons inside headings not `aria-hidden` |
| F1 | 5 Profile (MFA tab) | 4.1.2 A, 1.4.3 AA | Medium | `mfa/index.html`: 7 links with `role="button"`; "Deactivate" white on yellow-600 (2.85:1) |

Severity: Critical/High = A-level or patient-blocking; Medium = AA or high-friction; Low = AA/AAA minor.

---

## 2. Shared chrome audit (base.html + navbar.html)

Applies to every page in scope. The navbar for a *patient* user renders: logo, Home, My Questionnaires, My Portal, My Profile, Logout (desktop); the same set in the mobile hamburger menu. Staff-only items (Instruments dropdown, Projects, Admin, Documentation) are **not rendered for patient users** and are therefore N/A for this scope.

| SC | Lvl | Status | Evidence / observation | Issue → fix |
|----|-----|--------|------------------------|-------------|
| 1.1.1 | A | C | Logo `img alt="SATHI Logo"`; all navbar SVGs are decorative and paired with text or are the hamburger (which has an `sr-only` name). | — |
| 1.2.1–1.2.9 | A–AAA | N/A | No prerecorded or live media in the chrome. | Justification: no audio/video content exists in base/navbar. |
| 1.3.1 | A | C | `<header>`, `<nav>`, `<main>`, `<footer>` give implicit landmarks; language buttons are native `<button>` in native `<form>`s. | — |
| 1.3.2 | A | C | DOM order matches visual order. | — |
| 1.3.3 | A | N/A | No instructions that rely on shape/size/location/sound. | Justification: chrome contains no such instructions. |
| 1.3.4 | AA | N/A | No orientation lock (`meta viewport` is `width=device-width`, no `maximum-scale`). | Justification: no orientation restriction. |
| 1.3.5 | AA | N/A | Chrome forms (language switch) collect no personal data (no email/username/phone fields). | Justification: no relevant input fields in chrome. |
| 1.3.6 | AAA | P | Landmarks exist (banner/nav/main/contentinfo) but main-content sections are bare `<div>`s (no `aria-label` regions); ARIA used only minimally. | Low: optional region labels. Out of remediation scope (AAA, low value). |
| 1.4.1 | A | C | Nav links are white on blue-600 (5.17:1) and consistent; footer GitHub link paired with text + icon. | — |
| 1.4.2 | A | N/A | No automatically playing audio. | Justification: no audio in chrome. |
| 1.4.3 | AA | C | Measured: white on blue-600 5.17:1, white on gray-800 (footer) ≥ 10:1, gray-300 on gray-800 9.96:1. | — |
| 1.4.4 | AA | C | Phase-3 runtime: patient pages at 200 % zoom — no horizontal overflow. | — |
| 1.4.5 | AA | N/A | No images of text. | — |
| 1.4.8 | AAA | N/A | No fixed line-length/spacing overrides in chrome. | Justification: AAA, no custom typography constraints. |
| 1.4.9 | AAA | N/A | No images of text. | — |
| 1.4.10 | AA | C | Phase-3 runtime: 320 px viewport — all five pages PASS (response page FAIL documented under R9). | — |
| 1.4.11 | AA | P | Input field borders are `border-gray-300` (~1.9:1 vs white). Axe does not flag; fields are identifiable via labels, but the 3:1 boundary is marginal. | Low: optional darker border in contrast sweep (Task 10). |
| 1.4.12 | AA | C | 200 % zoom + default spacing pass (Phase 3). | — |
| 1.4.13 | AA | N/A | The only hover-triggered content (Instruments dropdown) is **not rendered for patient users** (requires `promapp.view_questionnaire`). | Justification: no hover/focus content exists in the patient's rendered DOM. |
| 2.1.1 | A | P | All chrome controls are native and keyboard-operable **except** the mobile hamburger, which works by keyboard (native `<button>`) but its dropdown is fine; the *desktop* hover dropdown is staff-only (N/A above). | G4 fix (focus/expanded) — the button itself is reachable. |
| 2.1.2 | A | C | No keyboard traps (hamburger menu is closable; dropdown JS never traps). | — |
| 2.2.1 | A | P | Toast messages auto-dismiss after 2 s with no user control (G3). | → Task 3 |
| 2.2.2 | A | N/A | No moving/blinking/auto-updating content in chrome (toasts animate once). | Justification: no persistent motion. |
| 2.3.1 | A | N/A | No flashing content. | — |
| 2.4.1 | A | NC | No skip link on any page (runtime-verified `skipLink: found:false`). | → Task 2 |
| 2.4.2 | A | C | Every page sets `{% block title %}` with a descriptive name. | — |
| 2.4.3 | A | P | Tab order is logical; state changes (toast, language switch) don't reorder. | — |
| 2.4.4 | A | C | All chrome link text is descriptive ("My Portal", "My Profile", "Logout"). | — |
| 2.4.5 | AA | N/A | Login/profile are not "find a page" contexts; portal ↔ questionnaires are cross-linked in the navbar and on-page. | Justification: two methods exist (navbar + on-page links) — satisfied at site level; no page-local search needed for AA scope of these pages. |
| 2.4.6 | AA | P | "Select Language" heading is descriptive but is an `<h3>` (G5). | → Task 7 |
| 2.4.7 | AA | P | Hamburger: `focus:outline-none` with no replacement ring → invisible (runtime-verified computed `outline: 3px none`). | → Task 4 |
| 2.4.8 | AAA | N/A | Single-level patient IA; current page is always in the navbar. | Justification: AAA; location indicated by nav. |
| 2.4.9 | AAA | C | Link text alone is sufficient. | — |
| 2.4.10 | AAA | P | Language-section `<h3>` breaks order on pages without h2/h3 (e.g. login: h3 first). | → Task 7 |
| 2.4.11 | AA | P | Fixed toast (`z-50 top-4`) can briefly cover the top of the page (incl. focused elements) for 2 s. | Low: resolved by Task 3 dismiss + shorter coverage. |
| 2.4.12 | AAA | N/A | See 2.4.11 note. | — |
| 2.4.13 | AAA | N/A | No custom focus styling in chrome besides the broken hamburger (G4). | — |
| 2.5.1 | A | N/A | No multi-pointer/path gestures. | — |
| 2.5.2 | A | N/A | No pointer actions with unintended-activation risk (logout is a POST form button). | — |
| 2.5.3 | A | C | All named chrome controls include their visible text in the name. | — |
| 2.5.4 | A | N/A | No motion-actuated functionality. | — |
| 2.5.5 | AAA | N/A | AAA. | — |
| 2.5.6 | AAA | N/A | AAA. | — |
| 2.5.7 | AA | N/A | No drag interactions in chrome. | — |
| 2.5.8 | AA | P | Desktop nav links: `px-3 py-2` + text-sm ≈ 36 px tall — OK. Mobile menu items `px-3 py-2` text-base ≈ 40 px — OK. | — |
| 3.1.1 | A | NC | `<html lang="{{ LANGUAGE_CODE }}">` renders **empty** on every page — `settings.py` L121-130 omits `django.template.context_processors.i18n`. | → Task 1 (1-line fix, site-wide) |
| 3.1.2 | AA | C | Language changes are page-level; no mid-content language switches in chrome. | — |
| 3.1.3–3.1.6 | AAA | N/A | No unusual words/abbreviations in chrome. | Justification: plain language, AAA. |
| 3.2.1 | A | C | Focusing a nav link changes nothing. | — |
| 3.2.2 | A | C | Language form submission navigates by explicit user request (form submit). | — |
| 3.2.3 | AA | C | Navbar appears identically (same relative order) on all five pages. | — |
| 3.2.4 | AA | C | Consistent components (c-button, same link styles). | — |
| 3.2.5 | AAA | N/A | AAA. | — |
| 3.2.6 | A | N/A | No contact/self-help mechanism in chrome (support contact lives on questionnaire pages; none of the five pages render a help widget). | Justification: mechanism not present → nothing to keep consistent. |
| 3.3.1 | A | P | Chrome forms (language) have no validation errors by design (single-select). | — |
| 3.3.2 | A | C | Language buttons carry visible names. | — |
| 3.3.3–3.3.6 | AA/AAA | N/A | No error-prone or legal/financial inputs in chrome. | — |
| 3.3.7 | A | N/A | No multi-session data entry in chrome. | — |
| 3.3.8 | AA | N/A | No authentication on the chrome itself. | — |
| 4.1.2 | A | P | Hamburger `aria-expanded="false"` is static — the `onclick` toggle never updates it (runtime-verified). | → Task 4 |
| 4.1.3 | AA | NC | Toast container has no `role="status"`/`aria-live`; content is never announced (runtime-verified: 0 live regions). | → Task 3 |
