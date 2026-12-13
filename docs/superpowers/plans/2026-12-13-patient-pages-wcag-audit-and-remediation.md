# SATHI Patient-Facing Pages — WCAG 2.2 Audit Results & Remediation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Document a page-by-page WCAG 2.2 audit of the five patient-facing pages (login, my questionnaires, questionnaire response, patient portal, profile) and provide the bite-sized tasks to remediate every gap found.

**Verification results (Task 23):** `docs/superpowers/plans/2026-12-13-patient-a11y-verification-results.md` — harness re-run: 0 axe violations + 0 pa11y errors on all five pages, no 320 px overflow, 5/5 keyboard journeys pass; three verification-time regressions found and fixed (commit `400bd4c`).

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
| 1.4.11 | AA | P | Input field borders are `border-gray-300` (~1.9:1 vs white). Axe does not flag; fields are identifiable via labels, but the 3:1 boundary is marginal. | Note only — not tasked (see §5). |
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

---

## 3. Page audits

Status per success criterion; "Fix →" references the remediation task in Part 4. Shared-chrome rows (G1–G5) are restated briefly rather than repeated in full.

### 3.1 Page 1 — Login (`/account/login/`, `templates/account/login.html`)

**Elements audited:** page `<title>`; navbar (patient set); sign-in `c-card` (title h3 + form: username input, password input, remember-me checkbox, "Forgot your password?" / "Sign in with email code" links, Sign In `c-button` submit, field-error text, non-field-error text); base language section; toasts (on failure); footer.

Alternate code path (`request_login_code.html` / `confirm_login_code.html` / `login_by_code.html`): email + one-time-code forms; labels present; `autocomplete="email"` and `autocomplete="one-time-code"` present on request/confirm; **missing** on `login_by_code.html` (L5). Errors have the same unassociated pattern as the main login (L2).

| SC | Lvl | Status | Evidence / observation | Issue → fix |
|----|-----|--------|------------------------|-------------|
| 1.1.1 | A | C | No images; all form controls are named (labels or, for the submit, button text). | — |
| 1.2.1–1.2.9 | — | N/A | No audio/video content on the page. | Justification: no media elements. |
| 1.3.1 | A | P | Form semantics fine (native inputs + labels), but the only heading is the card title `<h3>` with no h1/h2 in the document. | L3 → Task 7 |
| 1.3.2 | A | C | Logical order. | — |
| 1.3.3 | A | N/A | No instructions relying on sensory characteristics. | — |
| 1.3.4 | AA | N/A | No orientation lock. | — |
| 1.3.5 | AA | NC | `type="text"` username input has no `autocomplete` (should be `username`); password has none (should be `current-password`). | L1 → Task 5 |
| 1.3.6 | AAA | N/A | Single-form page; no regions to label. | Justification: AAA + single section. |
| 1.4.1 | A | C | Links (blue-600, 5.17:1) are the sole text in their blocks — colour-only permitted by the "link not part of a larger block of text" exception. | — |
| 1.4.2 | A | N/A | No audio. | — |
| 1.4.3 | AA | C | Labels gray-700 (7.56:1 on white), error text red-600 (4.83:1), "or" gray-500 (4.83:1). | — |
| 1.4.4 | AA | C | Runtime 200 % zoom: PASS. | — |
| 1.4.5 | AA | N/A | No text images. | — |
| 1.4.6 | AAA | N/A | AAA. | — |
| 1.4.7 | AAA | N/A | No audio. | — |
| 1.4.8 | AAA | N/A | No fixed typography in page content. | — |
| 1.4.9 | AAA | N/A | No text images. | — |
| 1.4.10 | AA | C | Runtime 320 px: PASS. | — |
| 1.4.11 | AA | P | `border-gray-300` input borders ≈ 1.9:1 (marginal; fields identified by labels). | Note only — not tasked (see §5) |
| 1.4.12 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.13 | AA | N/A | No hover/focus-triggered content rendered for patients on this page. | Justification: Instruments dropdown not rendered for patient users. |
| 2.1.1 | A | C | All controls native keyboard-operable. | — |
| 2.1.2 | A | C | No traps. | — |
| 2.1.3 / 2.1.4 | AAA/A | N/A | No single-key shortcuts; AAA. | — |
| 2.2.1 | A | N/A | No time limits on the page (session expiry is server-managed; nothing time-boxed renders). | Justification: no user-controllable timing on-page. |
| 2.2.2 | A | N/A | No moving content (toast excluded — chrome, G3). | — |
| 2.2.3–2.2.6 | AAA | N/A | AAA. | — |
| 2.3.1 | A | N/A | No flashing content. | — |
| 2.3.2 / 2.3.3 | AAA | N/A | AAA. | — |
| 2.4.1 | A | NC | No skip link (G2). | → Task 2 |
| 2.4.2 | A | C | Title "Sign In". | — |
| 2.4.3 | A | C | Tab order logical (username → password → remember → links → submit). | — |
| 2.4.4 | A | C | Link purposes clear in context. | — |
| 2.4.5 | AA | C (site-level) | Two authentication methods (password, email code) + reset link — multiple ways to reach account help. | — |
| 2.4.6 | AA | C | "Username or Email", "Password" are descriptive. | — |
| 2.4.7 | AA | C | Inputs: `focus:ring-2 focus:ring-blue-500` (visible ring; 3.68:1, acceptable indicator); checkbox has `focus:ring`. | Note: ring colour ratio 3.68:1 — acceptable for a focus indicator (no 3:1 SC for focus indicators; AAA 2.4.13 would require more, out of scope). |
| 2.4.8 | AAA | N/A | Entry page; AAA. | — |
| 2.4.9 | AAA | C | Text alone suffices. | — |
| 2.4.10 | AAA | NC | h3 with no preceding h1/h2 (L3). | → Task 7 |
| 2.4.11 | AA | P | Toast overlay (chrome, 2.4.11 P) can briefly cover the top of the form. | → Task 3 |
| 2.4.12 | AAA | N/A | AAA. | — |
| 2.4.13 | AAA | N/A | AAA. | — |
| 2.5.1 / 2.5.4 | A | N/A | No pointer gestures / motion actuation. | — |
| 2.5.2 | A | N/A | Submit is an explicit form action; no cancel/reverse needed (login is idempotent). | — |
| 2.5.3 | A | C | Button names include visible text. | — |
| 2.5.5 | AAA | N/A | AAA. | — |
| 2.5.6 | AAA | N/A | AAA. | — |
| 2.5.7 | AA | N/A | No dragging. | — |
| 2.5.8 | AA | P | Remember-me checkbox `h-4 w-4` = 16×16 px < 24×24 (L4). Links ~20 px tall but are inline text links (2.5.8 exception for link in a block of text does not strictly apply — they are isolated; low risk). | L4 → Task 8 |
| 3.1.1 | A | NC | Empty `lang` (G1). | → Task 1 |
| 3.1.2 | AA | C | Page rendered entirely in one language. | — |
| 3.1.3–3.1.6 | AAA | N/A | No unusual words/abbreviations; AAA. | — |
| 3.2.1 | A | C | Focus never changes context. | — |
| 3.2.2 | A | C | Context change only on explicit form submit. | — |
| 3.2.3 | AA | C | Navbar consistent. | — |
| 3.2.4 | AA | C | Consistent components. | — |
| 3.2.5 | AAA | N/A | AAA. | — |
| 3.2.6 | A | N/A | No help/contact mechanism on this page. | Justification: not present. |
| 3.3.1 | A | NC | Field errors: plain `<div class="text-red-600">` below the input — no `aria-invalid`, no `aria-describedby`, not in an alert region, focus not moved (runtime-verified: focus on `body`). Non-field errors (wrong password) same, rendered at form bottom. | L2 → Task 6 |
| 3.3.2 | A | C | All fields have programmatically associated `<label for>`. | — |
| 3.3.3 | AA | NC | Error message identifies the problem but offers no correction guidance (e.g. "Check your username or email and try again"). | L2 → Task 6 |
| 3.3.4 | AA | N/A | No legal/financial/data submission. | Justification: authentication only. |
| 3.3.5 | AAA | N/A | AAA. | — |
| 3.3.6 | AAA | N/A | AAA. | — |
| 3.3.7 | A | C | "Remember me" checkbox mitigates redundant entry. | — |
| 3.3.8 | AA | C | No CAPTCHA/cognitive function test; email-code alternative is text-based. | — |
| 3.3.9 | AAA | C | As above (AAA satisfied by the same means). | — |
| 4.1.2 | A | P | Markup valid and named, but missing `autocomplete` is also a name/role/value hygiene gap (L1) and error divs are plain. | → Tasks 5, 6 |
| 4.1.3 | AA | NC | Login failure produces no announced status (no live region; runtime-verified 0 live regions pre/post submit). | L2 → Task 6 |

### 3.2 Page 2 — My Questionnaires (`/promapp/my-questionnaires/`, `templates/promapp/my_questionnaire_list.html`)

**Elements audited:** h1; two-tab bar (`role="tab"` buttons + count badge); tabpanel 1 (questionnaire cards: order-number circle, h2 name, status badges "Available now" / "Not available" / "In progress", description, "Last answered", in-progress resume note, "Answer Questionnaire" / "Resume answering" / "Answer New Questionnaire" buttons, disabled grey button + countdown text); tabpanel 2 (colour legend, date-group cards with h2 date + Today/Upcoming/Past badges, `<ul>` of scheduled items with time/status/Answer link); "No questionnaires" warning box; base chrome (toasts on redirect messages).

| SC | Lvl | Status | Evidence / observation | Issue → fix |
|----|-----|--------|------------------------|-------------|
| 1.1.1 | A | P | No images; tab-bar SVG calendar icon and badge check/clock icons are decorative but **not** `aria-hidden` (screen readers may announce stray "image" nodes). | Low → Task 9 (aria-hidden with tablist rework) |
| 1.2.1–1.2.9 | — | N/A | No media. | — |
| 1.3.1 | A | P | Lists/headings used correctly; but tab construct lacks the required `tablist` parent and panel `labelledby` association (Q1). | → Task 9 |
| 1.3.2 | A | C | Order logical; tabs come before their panels. | — |
| 1.3.3 | A | C | Availability is conveyed by **text** badges ("Available now", "Not available", "In progress") in addition to colour; hatched background is only a visual echo of the text state. | — |
| 1.3.4 | AA | N/A | No orientation lock. | — |
| 1.3.5 | AA | N/A | No personal-data inputs on the page. | — |
| 1.3.6 | AAA | N/A | AAA; single-section page. | — |
| 1.4.1 | A | C | Every status combines colour with text badge; disabled button is backed by the "You can answer … again in …" text. | — |
| 1.4.2 | A | N/A | No audio. | — |
| 1.4.3 | AA | NC | **Q2:** "Answer Questionnaire" / "Answer New Questionnaire" / schedule "Answer": white on `bg-green-600` = **3.30:1**; "Resume answering": white on `bg-amber-600` = **3.19:1** (needs 4.5:1). All other text ≥ 4.8:1. | → Task 10 |
| 1.4.4 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.5 | AA | N/A | No text images. | — |
| 1.4.8 | AAA | N/A | AAA. | — |
| 1.4.10 | AA | C | Runtime 320 px: PASS. | — |
| 1.4.11 | AA | C | Green/amber badges' text passes; the green-100/amber-100 fills vs white card are decorative tints (UI component contrast applies to the badge borders green-300/amber-300 — borderline 2.2:1, but the badge is not the sole identifier of the control; low, note only). | Note only |
| 1.4.12 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.13 | AA | N/A | No hover/focus content for patient users. | — |
| 2.1.1 | A | C | All controls are native buttons/links. | — |
| 2.1.2 | A | C | No traps. | — |
| 2.2.1 | A | N/A | Countdown text shows a *future* availability (informational, not a page timer the user must beat). | Justification: interval is server-side; nothing on-page expires. |
| 2.2.2 | A | N/A | No auto-moving content. | — |
| 2.3.1 | A | N/A | No flashing. | — |
| 2.4.1 | A | NC | No skip link (G2). | → Task 2 |
| 2.4.2 | A | C | Title "My Questionnaires". | — |
| 2.4.3 | A | C | Order logical. | — |
| 2.4.4 | A | C | "Answer" links are in rows that also name the questionnaire. | — |
| 2.4.5 | AA | N/A | List page; no in-page search needed. | Justification: page itself is the directory. |
| 2.4.6 | AA | C | Descriptive h1/h2. | — |
| 2.4.7 | AA | C | Native buttons with default/`ring` focus. | — |
| 2.4.8 | AAA | N/A | AAA. | — |
| 2.4.9 | AAA | P | Schedule "Answer" link text alone is ambiguous ("Answer" → which questionnaire?); context (row) resolves it. AAA note. | Low, no task. |
| 2.4.10 | AAA | C | h1 → h2 (cards / date groups) → (schedule list has no headings). Order OK. | — |
| 2.4.11 | AA | P | Toast overlay (chrome). | → Task 3 |
| 2.5.1 / 2.5.4 | A | N/A | None. | — |
| 2.5.2 | A | P | "Answer New Questionnaire" (discards draft) is a destructive pointer action — mitigated by `window.confirm` (browser dialog is keyboard-accessible). | Documented; acceptable. |
| 2.5.3 | A | C | Button names = visible text. | — |
| 2.5.5 / 2.5.6 | AAA | N/A | AAA. | — |
| 2.5.7 | AA | N/A | No dragging. | — |
| 2.5.8 | AA | C | Card CTAs `py-2 px-4` text-base ≈ 40×88 px; schedule "Answer" ≈ 32×60 px. | — |
| 3.1.1 | A | NC | Empty `lang` (G1). | → Task 1 |
| 3.1.2 | AA | C | Single-language render (item names come from current-language translations). | — |
| 3.1.3–3.1.6 | AAA | N/A | Plain language. | — |
| 3.2.1 | A | C | — | — |
| 3.2.2 | A | C | Tab switch is user-initiated (click/keyboard on the tab button). | — |
| 3.2.3 | AA | C | Navbar consistent. | — |
| 3.2.4 | AA | C | Consistent badge/button styles. | — |
| 3.3.1 | A | N/A | No form validation on this page (discard uses `confirm`). | — |
| 3.3.2 | A | N/A | No inputs. | — |
| 3.3.3–3.3.7 | AA | N/A | No error-prone inputs. | — |
| 3.3.8 / 3.3.9 | AA/AAA | N/A | No authentication on page. | — |
| 4.1.2 | A | NC | **Q1:** `role="tab"` requires a `role="tablist"` parent (absent); `role="tabpanel"` lacks `aria-labelledby`; no `tabindex=-1` management on inactive panels; arrow-key navigation absent (APG). Runtime axe flags `aria-required-parent`. | → Task 9 |
| 4.1.3 | AA | N/A | No dynamic status updates after load (page re-rendered server-side; `pageshow` reload is a browser-level restore). | Justification: no async state changes on-page. |

### 3.3 Page 3 — Questionnaire Response (`/promapp/questionnaire/<pk>/response/`)

Templates: `promapp/questionnaire_response.html` (1900 lines, incl. inline JS), `promapp/components/media_recorder.html`, `promapp/components/simple_audio_player.html`. **Elements audited:** h1 + description + progress bar ("1 of N" + bar); message banners (`role="alert"`); per-question block (number circle, h3 question text, question media — audio player / video / image / download link); response widgets per type: **Text** (textarea), **Number** (input), **Likert** (radio cards with optional per-option media: image/audio/video/file + emoji + value chip), **Range** (slider + `<output>` + min/max labels), **Date/Time/DateTime** (component boxes with fieldset/legend, labels, presets, month/meridiem echoes, `role="alert"` error line); **Media** (saved-recording preview + media recorder: Audio/Video toggle, status text, timer, Record/Stop/Pause, Play/Delete, hidden file input, upload progress); navigation (Previous / Save & Continue / Next / Skip to Submit); draft autosave indicator (`aria-live="polite"`); thank-you section (h2, summary, Back / Preview / Submit); preview section (h2, built list, submit).

| SC | Lvl | Status | Evidence / observation | Issue → fix |
|----|-----|--------|------------------------|-------------|
| 1.1.1 | A | P | Item images: `alt="{{ item name }}"` (acceptable). Option images: `alt="{{ option_text }}"` (good). **R4:** Record/Stop/Pause are icon-only with no name (runtime-verified `button-name`). Media-card download links have text. Simple audio player: named (label or `aria-label`) + `noscript` fallback — C. | R4 → Task 14 |
| 1.2.1 | A | N/A | Question/option audio-help files are **duplicates of visible text** (the question/option is on screen); no audio-only content. | Justification: text equivalent present; audio is an assistive rendition. |
| 1.2.2 | A | P | `<video controls>` item media: no caption track is wired in. Whether captions are required depends on the (patient/staff-uploaded) asset content — the pipeline stores raw files with no caption metadata. | Low: content-policy note — verify stimulus videos carry meaningful audio; if so, add caption track support. No task (asset-level). |
| 1.2.3 / 1.2.5 | A/AA | N/A | No video whose information is visual-only-without-audio in a way requiring an audio description (item media is a stimulus, not informational narration). | Justification: no instructional video content. |
| 1.2.4 / 1.2.6–1.2.9 | AA/AAA | N/A | No live media; AAA. | — |
| 1.3.1 | A | P | Date/Time: `fieldset` + `legend` + labels — C. Likert: each option is `<label>`-wrapped (names C) but the **group** has no `fieldset`/`legend` association to the question (R3). Progress bar: no `progressbar` semantics (R5). | R3/R5 → Tasks 13, 15 |
| 1.3.2 | A | C | Visual/DOM order matches. | — |
| 1.3.3 | A | C | Presets/quick answers are text buttons; no shape-only instructions. | — |
| 1.3.4 | AA | N/A | No orientation lock. | — |
| 1.3.5 | AA | N/A | No personal-data fields; Date/Time parts correctly use `autocomplete="off"` (date parts are not a standard personal-information purpose here — a composite custom answer). | Justification: no 1.3.5-covered fields. |
| 1.3.6 | AAA | N/A | AAA. | — |
| 1.4.1 | A | P | **R7:** Likert selection state is conveyed purely by colour (blue-50/blue-200 unselected → green-600 selected; border colour also changes, but still colour-only). Question number circle is text. | → Task 12 |
| 1.4.2 | A | C | Media recorder video preview: `muted autoplay playsinline` (muted ⇒ satisfies 1.4.2). Audio help: user-initiated only. | — |
| 1.4.3 | AA | NC | **R8:** white text on `bg-green-600` ("Next Question", selected Likert option, "Answer" style) = 3.30:1; white on `bg-orange-600` ("Skip to Submit") = 3.56:1. Recorder: "Audio Recording Area" gray-500 on gray-200 = 4.47:1 (just under). All else ≥ 4.8:1 (green-600 button text is the dominant patient-facing failure). | R8 → Task 12; R13 → Task 14 |
| 1.4.4 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.5 | AA | N/A | No text images. | — |
| 1.4.10 | AA | NC | **R9:** 320 px → 348 px scroll width (runtime-verified): Likert option row (`min-w-[120px]` × grid) / media block overflows by 28 px. | → Task 17 |
| 1.4.11 | AA | P | Selected-state border `border-green-600` vs white = 3.30:1 (passes 3:1 for the *fill*? fill IS the bg — the component boundary is the border: 3.30:1 ≥ 3:1 C for the border; the focus ring blue-500 = 3.68:1 C). | C for 1.4.11 (border 3.30:1 ≥ 3:1). |
| 1.4.12 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.13 | AA | N/A | No hover/focus-triggered popups (navbar excluded for patients). | — |
| 2.1.1 | A | C | All answer controls are native inputs/buttons; no multi-pointer or path gestures; drag-and-drop appears only on staff-only equation builder (not this page). | — |
| 2.1.2 | A | C | No traps; auto-advance never removes the only exit (Previous/Next/Save & Continue always reachable). | — |
| 2.2.1 | A | N/A | No response timers; drafts autosave instead of expiring. | Justification: no time limits on answering. |
| 2.2.2 | A | P | Record button pulses (`pulse-record 1s infinite`) while recording. It stops when recording stops; it is an indicator, not content. | Low: document; consider `prefers-reduced-motion` media query. Note only (2.3.3 is AAA). |
| 2.3.1 | A | C | Pulse is a scale animation, not a luminance flash; < 3 flashes/s and below threshold. | — |
| 2.3.2 / 2.3.3 | AAA | N/A | AAA (pulse noted under 2.2.2). | — |
| 2.4.1 | A | NC | No skip link (G2). | → Task 2 |
| 2.4.2 | A | C | Title "Questionnaire Response - {name}". | — |
| 2.4.3 | A | NC | **R2:** on auto-advance / Next / Previous / Save & Continue, focus is not moved — it drops to `body` (runtime-verified on Likert auto-advance). | → Task 11 |
| 2.4.4 | A | C | Buttons/links descriptive. | — |
| 2.4.5 | AA | N/A | Single-task page (answer this questionnaire); "Back" returns to list. | Justification: no page-finding needed. |
| 2.4.6 | AA | C | Question heading = the question text (descriptive); "1 of N" + bar describe progress. | — |
| 2.4.7 | AA | NC | **R1:** Likert options — radio is `peer sr-only`, **no `peer-focus*` rule exists** → zero visual focus on the visible card (runtime-verified computed-style: identical focused/unfocused). All other controls (buttons, boxes, slider, recorder) have visible rings. | → Task 11 |
| 2.4.8 | AAA | P | Progress bar + "N of M" indicate position — good; AAA would want persistent location. | No task (already good at AA+). |
| 2.4.9 | AAA | C | — | — |
| 2.4.10 | AAA | NC | **R6:** h1 (questionnaire) → h3 (question) → h2 (thank-you / preview) — skip 1→3 and out-of-order h2-after-h3 (runtime-verified htmlcs G141). | → Task 15 |
| 2.4.11 | AA | P | Toast overlay (chrome). | → Task 3 |
| 2.5.1 / 2.5.4 | A | N/A | None. | — |
| 2.5.2 | A | P | Destructive "Start over" uses `window.confirm`; recording delete uses a button. Cancel possible. | Documented; acceptable. |
| 2.5.3 | A | C | Named buttons include visible text (R4's icon buttons fail at 4.1.2, not 2.5.3 — they have *no* name at all). | — |
| 2.5.5 / 2.5.6 | AAA | N/A | AAA. | — |
| 2.5.7 | AA | N/A | No dragging. | — |
| 2.5.8 | AA | C | Nav buttons `px-4 py-2` text-base ≈ 40 px tall, wide. Likert cards are large. Preset buttons `px-3 py-1` text-sm ≈ 32×56 px. | — |
| 3.1.1 | A | NC | Empty `lang` (G1). | → Task 1 |
| 3.1.2 | AA | NC | **R10:** `get_translated_items()` falls back to `en-gb` (or first translation) when the current language is missing; the template renders that text **without any `lang` attribute** → mixed-language content unmarked. | → Task 16 |
| 3.1.3–3.1.6 | AAA | N/A | Question text is authored in plain language per the guidance doc; AAA. | — |
| 3.2.1 | A | C | Focus never auto-changes context. | — |
| 3.2.2 | A | P | **R14 (documented):** selecting an answer (input) triggers auto-advance — a context change caused by input. Mitigations: (a) the one-question-at-a-time pattern is the page's established, predictable behaviour; (b) Previous/Save & Continue allow reversing; (c) the answer is preserved (draft). Fixed fully by R2 (focus lands on the new question, so the change is never "unexpected" or unobserved). | → Task 11 (residual risk closed) |
| 3.2.3 | AA | C | Navbar consistent. | — |
| 3.2.4 | AA | C | Consistent controls. | — |
| 3.3.1 | A | NC | **R11:** client-side dt errors are good (`role="alert"`, specific message, focus on invalid date at submit). But **server** validation errors render only a generic banner ("There was an error saving your responses") — the offending field is never identified, never focused, and per-field error text is not rendered at all (template has no `form.errors` block). | → Task 6 |
| 3.3.2 | A | NC | **R3:** Text/Number: placeholder only — no `<label>`, no `aria-labelledby` (the `{{ form.response_qi.id }}` line renders nothing — dead code, fields are not bound). Range slider: no `aria-label`/`aria-labelledby` at all (name = `response_<uuid>` is meaningless). Likert: named via labels (C). Date/Time: labelled (C). Media: recorder is named contextually but the file input itself is unlabelled (hidden; the recorder controls are the interface — see R4/R12/R13). | → Task 13 |
| 3.3.3 | AA | P | dt-error messages give correction guidance (good); server generic banner does not (R11). | → Task 6 |
| 3.3.4 | AA | C | Preview-before-submission + answered-count summary = review/verify step before final submit; drafts preserve data. | — |
| 3.3.5 | AAA | P | Inline help exists (presets, month echo, meridiem echo, seconds hint) — good; AAA "contextual instructions" largely met. | No task. |
| 3.3.6 | AAA | N/A | AAA (preview mitigates). | — |
| 3.3.7 | A | C | Draft autosave + server prefill on resume — no re-entry. | — |
| 3.3.8 / 3.3.9 | AA/AAA | N/A | No authentication on the page. | — |
| 4.1.2 | A | NC | **R4** (unnamed Record/Stop/Pause), **R5** (progress bar not exposed), unnamed range slider (R3), unnamed hidden file input (minor — hidden submitter). | → Tasks 13–15, 14 |
| 4.1.3 | AA | P | Present: `aria-live="polite"` autosave indicator, month/meridiem echoes, dt-error `role="alert"`, message `role="alert"`. **Missing:** no announcement when the question changes (auto-advance is silent to SR) and no status for plot-less states here; submit success/failure relies on `alert()` + navigation (R2's focus move covers question changes). | → Task 11 (focus move = announcement by side-effect); native `alert()` acceptable (focusable, dismissible) — note only. |

### 3.4 Page 4 — Patient Portal (`/patientapp/my-portal/`, `templates/patientapp/patient_portal.html` + partials)

**Elements audited:** h1 "Welcome {name}" + ID/registration/Responses meta; "Complete Questionnaires" button; "Available Questionnaires" card (h2 + name-icon SVG, h3 cards with submission-count circle, "View all (N) →"); "Clinical Information" (h2, diagnosis rows with blue left-border, treatment chips, dates); "Response History" (h2 + count, Show/Hide toggle button with chevron swap, hidden table with 3 columns, "Showing 10 of N"); "My Response Trends" (h2 + chart icon, **item-filter button + dropdown** (search input, selected-items summary, scrollable item list of clickable divs, Apply/Clear buttons), hidden filter inputs, **plots container** (Bokeh figure per item + "Latest Response" box + response-type foot + legend h4; media cards: audio/video players, enlarge-on-click image, download link, empty states)); base chrome.

| SC | Lvl | Status | Evidence / observation | Issue → fix |
|----|-----|--------|------------------------|-------------|
| 1.1.1 | A | P | Media images: `alt="Image Response"` (generic but acceptable). **P7:** Bokeh plots have no accessible name, no non-visual data alternative (item cards show latest value only; trend data exists only in the plot) — code-verified: `figure()` calls in `patientapp/utils.py` (L885, L1206, L1442, L1598) set no `aria_label`/`aria_roledescription`, and the loading container ("Queued for loading…") has no live-region semantics. P10: FA `<i>` icons in h3 headings not `aria-hidden`. | P7 → Task 20; P10 → Task 21 |
| 1.2.1 | A | N/A | Patient's own recorded audio played back to the same user — not site-published prerecorded content requiring a transcript. | Justification: user-generated media shown to its author. (Site-wide content policy decision if transcripts were ever required — noted, no task.) |
| 1.2.2 | A | N/A | Same justification: patient's own video recordings; no caption track on patient-authored assets. | Justification as 1.2.1. |
| 1.2.3–1.2.9 | — | N/A | No other media. | — |
| 1.3.1 | A | P | **P6:** table `th` cells lack `scope="col"`; no `<caption>`. Sections are divs (no `section`/landmarks — AAA only). | → Task 19 |
| 1.3.2 | A | C | DOM order matches. | — |
| 1.3.3 | A | C | No sensory-only instructions. | — |
| 1.3.4 | AA | N/A | No orientation lock. | — |
| 1.3.5 | AA | N/A | Search box filters page items (not personal data). | Justification: not a 1.3.5-covered field. |
| 1.3.6 | AAA | N/A | AAA. | — |
| 1.4.1 | A | C | Filter selection state has text (summary "N items selected: …"); legend pairs swatches with labels; chips have text. | — |
| 1.4.2 | A | N/A | No autoplaying audio. | — |
| 1.4.3 | AA | P | **P9:** "No media response provided" `text-gray-400` on white = 2.54:1. "No responses yet" gray-500 = 4.83:1 C. Everything else C (green-100/green-800 6.49:1, blue-50/blue-800 8.01:1). | → Task 21 |
| 1.4.4 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.5 | AA | N/A | No text images. | — |
| 1.4.8 | AAA | N/A | AAA. | — |
| 1.4.10 | AA | C | Runtime 320 px: PASS. | — |
| 1.4.11 | AA | C | Filter button border-gray-300 (1.9:1) — marginal as with chrome; identified by name; low note. | Note only |
| 1.4.12 | AA | C | Runtime 200 %: PASS. | — |
| 1.4.13 | AA | P | Filter dropdown is click-triggered (not hover) and dismissible (outside click); not announced (see 4.1.3). | → Tasks 18, 19 |
| 2.1.1 | A | NC | **P1:** the six+ `.item-option` rows are `<div>`s with click handlers — keyboard users cannot select filters (runtime-verified tab walk: search → Apply → Clear, options unreachable). **P8:** image enlarge is `onclick` on an `<img>` (not focusable/keyboard-actuable). | → Tasks 18, 21 |
| 2.1.2 | A | C | No traps (dropdown closes on outside click; no focus lock). | — |
| 2.2.1 | A | N/A | No timing. | — |
| 2.2.2 | A | N/A | No auto-moving content (plots load once). | — |
| 2.3.1 | A | N/A | No flashing. | — |
| 2.4.1 | A | NC | No skip link (G2). | → Task 2 |
| 2.4.2 | A | C | Title "My Portal". | — |
| 2.4.3 | A | P | Tab order logical; **P4:** after Apply/Clear, HTMX reloads plots and focus is lost to `body` (runtime-verified). | → Task 19 |
| 2.4.4 | A | C | "View all (N) →", "Complete Questionnaires" — clear. | — |
| 2.4.5 | AA | N/A | Portal is a dashboard; navbar provides the other method. | Justification: site-level multiple-ways satisfied by navbar. |
| 2.4.6 | AA | C | Section headings descriptive. | — |
| 2.4.7 | AA | P | Filter button has `focus:ring-2`; **toggle button has no custom focus style** — relies on UA default outline (present in Chromium; Tailwind preflight does not strip it → C in practice, P flagged for explicitness). | Low: add ring in Task 19 |
| 2.4.8 | AAA | N/A | AAA. | — |
| 2.4.9 | AAA | C | — | — |
| 2.4.10 | AAA | C | h1 → h2 (sections) → h3 (item/media cards) → h4 (legend). Order OK. | — |
| 2.4.11 | AA | P | Toast overlay (chrome). | → Task 3 |
| 2.5.1 / 2.5.4 | A | N/A | None. | — |
| 2.5.2 | A | C | Apply/Clear are non-destructive; no irreversible pointer actions. | — |
| 2.5.3 | A | C | Named controls include visible text (Search input unnamed — that's 3.3.2, P3). | — |
| 2.5.5 / 2.5.6 | AAA | N/A | AAA. | — |
| 2.5.7 | AA | N/A | No dragging. | — |
| 2.5.8 | AA | P | "View all (N) →" is a text-sm inline link (~20 px tall) < 24 px. Toggle/Apply/Clear buttons ≥ 36 px C. | Low: note only |
| 3.1.1 | A | NC | Empty `lang` (G1). | → Task 1 |
| 3.1.2 | AA | C | Single-language render (item names translated in view). | — |
| 3.1.3–3.1.6 | AAA | N/A | Plain language; clinical terms are patient-facing diagnosis names (content, not UI copy). | — |
| 3.2.1 | A | C | — | — |
| 3.2.2 | A | C | Filter/toggle changes are explicit user actions. | — |
| 3.2.3 | AA | C | Navbar consistent. | — |
| 3.2.4 | AA | C | Consistent. | — |
| 3.3.1 | A | C | No form validation (filter is forgiving; invalid filter just shows "No responses for selected items" with guidance). | — |
| 3.3.2 | A | NC | **P3:** `#item-search` has only a placeholder (runtime-verified pa11y F68/H91). | → Task 18 |
| 3.3.3–3.3.7 | AA | N/A | No error-prone/legal/financial inputs; no multi-session entry. | — |
| 3.3.8 / 3.3.9 | AA/AAA | N/A | No authentication on page. | — |
| 4.1.2 | A | NC | **P2:** `#item-filter-button` has no `aria-expanded`/`aria-controls`; `.item-option` divs expose no state (selected is class-only). **P5:** toggle button no `aria-expanded`. P7: plots unnamed. | → Tasks 18, 19, 20 |
| 4.1.3 | AA | NC | **P4:** zero live regions on the page (runtime-verified); filter apply + plot swap + "loading" state are silent to SR; focus drops to `body`. | → Task 19 |

### 3.5 Page 5 — Profile (`/account/profile/`, `templates/account/profile_base.html` + `account/profile.html`)

**Elements audited:** h1 "My Profile"; vertical tab `nav[aria-label="Profile sections"]` (5 link tabs, active state = left border + tint + `font-semibold` + colour); content card: avatar initial (text, not image), name/username, `dl/dt/dd` grid (E-mail, Member since, Last login, Role); base chrome. Tab siblings: `email.html`, `password_change.html`, `mfa/index.html`, `usersession_list.html` (audited at the level of the MFA tab because it carries the `role="button"` anti-pattern; email/password tabs are standard allauth forms with labels — their error association inherits the L2 pattern and is covered by Task 6's shared approach, but no patient-specific failure beyond that is in scope).

| SC | Lvl | Status | Evidence / observation | Issue → fix |
|----|-----|--------|------------------------|-------------|
| 1.1.1 | A | C | Avatar is a styled text initial (not an image); no other images. | — |
| 1.2.1–1.2.9 | — | N/A | No media. | — |
| 1.3.1 | A | C | `dl/dt/dd` correctly associates terms/values; `nav` landmark with `aria-label`; tabs are real `<a>` links inside a `<ul>`. | — |
| 1.3.2 | A | C | Order logical. | — |
| 1.3.3 | A | C | No sensory-only instructions. | — |
| 1.3.4 | AA | N/A | No orientation lock. | — |
| 1.3.5 | AA | N/A | Overview page has no inputs (sibling email/password forms: allauth labels + standard fields — email field has `autocomplete` via allauth defaults; out of scope detail). | Justification: no inputs on the audited page. |
| 1.3.6 | AAA | N/A | AAA. | — |
| 1.4.1 | A | C | Active tab is indicated by border + background + **font-weight** (non-colour) as well as colour. | — |
| 1.4.2 | A | N/A | No audio. | — |
| 1.4.3 | AA | C | dt gray-500 uppercase on white = 4.83:1; dd gray-900; name gray-900. | — |
| 1.4.4 | AA | C | Runtime 200 %: PASS (patient-portal-class page). | — |
| 1.4.5 | AA | N/A | No text images. | — |
| 1.4.8 | AAA | N/A | AAA. | — |
| 1.4.10 | AA | C | Runtime 320 px: PASS (portal verified; profile layout is the same shell). | — |
| 1.4.11 | AA | C | Card border `ring-black ring-opacity-5` is a soft shadow (decorative); active tab border blue-600 = 5.17:1. | — |
| 1.4.12 | AA | C | 200 % PASS. | — |
| 1.4.13 | AA | N/A | No hover/focus content. | — |
| 2.1.1 | A | C | All tabs/links native. | — |
| 2.1.2 | A | C | No traps. | — |
| 2.2.1 | A | N/A | No timing. | — |
| 2.2.2 | A | N/A | No moving content. | — |
| 2.3.1 | A | N/A | No flashing. | — |
| 2.4.1 | A | NC | No skip link (G2). | → Task 2 |
| 2.4.2 | A | C | Title "My Profile" (per-tab titles override, e.g. "Two-Factor Authentication"). | — |
| 2.4.3 | A | C | Tab order logical (tabs → content). | — |
| 2.4.4 | A | C | Tab labels descriptive. | — |
| 2.4.5 | AA | N/A | Dashboard tab page; navbar + tabs provide multiple routes. | Justification: satisfied. |
| 2.4.6 | AA | C | "My Profile" / section h2 descriptive. | — |
| 2.4.7 | AA | C | Links use UA focus indicator (not stripped). | — |
| 2.4.8 | AAA | N/A | AAA. | — |
| 2.4.9 | AAA | C | — | — |
| 2.4.10 | AAA | C | h1 → h2. | — |
| 2.4.11 | AA | P | Toast overlay (chrome). | → Task 3 |
| 2.5.1 / 2.5.4 | A | N/A | None. | — |
| 2.5.2 | A | N/A | No destructive pointer actions on overview (MFA deactivate is a confirmed link — see F1). | — |
| 2.5.3 | A | C | Tab names = visible text. | — |
| 2.5.5 / 2.5.6 | AAA | N/A | AAA. | — |
| 2.5.7 | AA | N/A | No dragging. | — |
| 2.5.8 | AA | C | Tabs `px-4 py-3` text-sm ≈ 44×256 px. | — |
| 3.1.1 | A | NC | Empty `lang` (G1). | → Task 1 |
| 3.1.2 | AA | C | Single language. | — |
| 3.1.3–3.1.6 | AAA | N/A | Plain language. | — |
| 3.2.1 | A | C | — | — |
| 3.2.2 | A | C | — | — |
| 3.2.3 | AA | C | Navbar + tab rail consistent across all profile tabs. | — |
| 3.2.4 | AA | C | Consistent. | — |
| 3.3.1 | A | P | Overview has no forms. Sibling forms (email/password): allauth renders errors inline; association pattern (L2) applies — Task 6's shared partial is applied there if in scope. | Note |
| 3.3.2 | A | C | (Sibling forms labelled by allauth defaults.) | — |
| 3.3.3–3.3.7 | AA | N/A | No applicable inputs on overview. | — |
| 3.3.8 / 3.3.9 | AA/AAA | N/A | No authentication on the page itself (password change is a sibling tab — standard allauth flow, no cognitive test). | — |
| 4.1.2 | A | P | Overview: C. **F1:** `mfa/index.html` — 7 `<a href … role="button">` elements (links re-labelled as buttons that navigate; SR announces "button" and users expect non-navigating behaviour) + "Deactivate" white on yellow-600 = 2.85:1. | → Task 22 |
| 4.1.3 | AA | N/A | No dynamic status changes on overview. | Justification: static page. |

---

## 4. Audit summary

**Totals across the five pages + shared chrome (77 criteria × 6 contexts = 462 assessments):**
- **Critical (A-level, patient-blocking):** G1 (empty `lang`), R4 (unnamed Record/Stop/Pause), R3 (unlabelled Text/Number/Range inputs), R2 (no focus management), L2/R11 (form errors), P1 (filter not keyboard-accessible), P7 (plots unnamed/no data alternative), Q1 (broken tab ARIA), P8 (image modal) — 9 findings.
- **High (A/AA, significant):** G2, G3, G4, L1, Q2, R1, R5, R8, R10, R12, R13, P2, P3, P4, P6, P9, P10, F1 — 18 findings.
- **Medium/Low:** L3, L4, L5, R6, R7, R9, R14 (documented), G5, 1.4.11 notes, 2.5.8 portal link, 2.4.9 — ~10 notes.
- **Fully compliant or well-justified N/A:** the large majority of the 77 criteria (media/transcript criteria, timing, seizures, most 3.x/2.5.x, AAA items) — each N/A carries its justification inline above.
- **Standout strengths (no change needed):** date/time component boxes (fieldset/legend/labels/role=alert/live echoes), draft autosave + resume (3.3.7), preview-before-submit (3.3.4), simple audio player (labels + noscript fallback), status badges (text+colour), profile tab rail (real links, non-colour active state, labelled nav).

**Verification baseline for remediation:** after each task batch, re-run the Phase-2/3 harnesses from `templates/AUDIT-ACCESSIBILITY.md` (`/tmp/a11y-audit/audit.js`, `phase3/extend.js`, `phase3/pa11y-run.js`, `phase3/sr-journey.js`) — targets: 0 critical/serious axe violations on the five pages, 0 `aria-required-parent`/`button-name`/`select-name`/`html-has-lang` violations, focus retained/moved on every state change, no 320 px overflow on the response page.

---

# Part 2 — Remediation plan

**How the tests work:** each task adds a failing assertion to that app's `tests_a11y.py` first, then implements, then re-runs. Shared fixtures live in `chaviprom/a11y_test_utils.py` (Task 1). The URL namespace is i18n-prefixed (`/en-gb/...` — see `chaviprom/tests.py`). Static-DOM assertions (class/attribute presence) are the default unit test; the *behavioural* claims (focus movement, tab-walk, 320 px reflow) are verified by the Playwright/axe harness in Task 23 — each task lists its harness probe so Task 23 is a checklist, not a re-discovery.

**Commit discipline:** one commit per task, message format `a11y(<page>): <summary> [G#|L#|Q#|R#|P#|F#]`.

### Task 1: G1 — fix `<html lang="">` + create the a11y test scaffolding

**Files:**
- Modify: `chaviprom/settings.py` (the `context_processors` list, ~L121-130)
- Create: `chaviprom/a11y_test_utils.py`
- Create: `chaviprom/tests_a11y.py`

**Interfaces:**
- Produces: `A11yBaseTest` (TestCase with `create_patient_user(username, password, perms=())`), `RESPONSE_PERMS` tuple — imported by every other task's tests (`from chaviprom.a11y_test_utils import A11yBaseTest, RESPONSE_PERMS`).

- [ ] **Step 1: Write the failing test**

```python
# chaviprom/tests_a11y.py
"""WCAG 2.2 a11y regression tests for the patient-facing pages (plan:
docs/superpowers/plans/2026-12-13-patient-pages-wcag-audit-and-remediation.md)."""
from chaviprom.a11y_test_utils import A11yBaseTest


class PageLanguageTest(A11yBaseTest):
    """G1: 3.1.1 — <html> must carry the active language code."""

    def test_login_page_has_language_code(self):
        resp = self.client.get('/en-gb/account/login/')
        self.assertContains(resp, '<html lang="en-gb">')
```

```python
# chaviprom/a11y_test_utils.py
"""Shared fixtures for WCAG a11y tests across apps."""
from django.contrib.auth.models import Permission, User
from django.test import TestCase

from patientapp.models import Institution, Patient

# Permissions a patient needs to open a questionnaire response page.
RESPONSE_PERMS = (
    'view_patientquestionnaire',
    'add_questionnaireitemresponse',
    'add_questionnairesubmission',
)


class A11yBaseTest(TestCase):
    """Base class: builds a real patient user (User + Patient + Institution).

    Patient's encrypted (name/patient_id/date_of_registration) fields are left
    NULL on purpose: they are nullable and NULLs sidestep FIELD_ENCRYPTION_KEY
    (see the `@override_settings(FIELD_ENCRYPTION_KEY=…)` pattern in
    `promapp/tests/test_questionnaire_drafts.py` if a test ever needs a name).
    """

    def create_patient_user(self, username='a11y_patient',
                            password='A11yPatient!2026', perms=()):
        user = User.objects.create_user(username=username, password=password)
        for codename in perms:
            user.user_permissions.add(
                Permission.objects.get(app_label='promapp', codename=codename))
        institution = Institution.objects.create(name=f'{username} institution')
        Patient.objects.create(user=user, institution=institution)
        return user
```

- [ ] **Step 2: Run it and watch it fail**

Run: `./manage.py test chaviprom.tests_a11y -v 2`
Expected: FAIL — `'<html lang="en-gb">' not found` (page renders `<html lang="">`).

- [ ] **Step 3: Implement**

In `chaviprom/settings.py`, inside `TEMPLATES[0]['OPTIONS']['context_processors']`, add the i18n processor (keeps `LANGUAGE_CODE` populated in templates):

```python
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.csrf',
                'django.template.context_processors.i18n',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'chaviprom.context_processors.language_fonts',
            ],
```

- [ ] **Step 4: Run and watch it pass**

Run: `./manage.py test chaviprom.tests_a11y -v 2`
Expected: PASS (1 test). Also spot-check one authenticated page: start the dev server, open `/en-gb/promapp/my-questionnaires/` as a patient — `<html lang="en-gb">`.

- [ ] **Step 5: Commit**

```bash
git add chaviprom/settings.py chaviprom/a11y_test_utils.py chaviprom/tests_a11y.py
git commit -m "a11y(global): add i18n context processor so <html lang> renders [G1]"
```

### Task 2: G2 — skip-to-content link (2.4.1)

**Files:**
- Modify: `templates/base.html` (body open tag; `<main>` tag)
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest` (Task 1).
- Produces: `#main-content` anchor on every page.

- [ ] **Step 1: Write the failing test** (append to `chaviprom/tests_a11y.py`)

```python
class SkipLinkTest(A11yBaseTest):
    """G2: 2.4.1 — a bypass-blocks link must exist before the nav."""

    def test_skip_link_present_and_target_exists(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('href="#main-content"', content)
        self.assertIn('id="main-content"', content)
        # The link must come before the <nav> so it is the first tab stop.
        self.assertLess(
            content.find('href="#main-content"'), content.find('<nav'))
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.SkipLinkTest`

- [ ] **Step 3: Implement** in `templates/base.html`.
Immediately after `<body class="bg-gray-50 min-h-screen">` add:

```html
    <a href="#main-content" class="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-[60] focus:bg-white focus:text-blue-700 focus:px-4 focus:py-2 focus:rounded-md focus:shadow-lg">
        {% translate "Skip to main content" %}
    </a>
```

and change the main tag to:

```html
    <main id="main-content" class="container mx-auto py-6 px-4">
```

Confirm `sr-only` / `focus:not-sr-only` exist in `static/src/output.css` (`grep -c "sr-only" static/src/output.css`); if the utilities are missing from the build, add them to the Tailwind source and rebuild (`npm run build` per the Makefile).

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.SkipLinkTest`

- [ ] **Step 5: Commit**

```bash
git add templates/base.html chaviprom/tests_a11y.py
git commit -m "a11y(global): add skip-to-content link [G2]"
```

### Task 3: G3 — toasts: live region + user dismiss (4.1.3, 2.2.1)

**Files:**
- Modify: `templates/base.html` (toast container markup + toast JS)
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.
- Produces: `#toast-container[role="status"][aria-live="polite"]`; per-toast `button.toast-dismiss`.

- [ ] **Step 1: Write the failing test** (append to `chaviprom/tests_a11y.py`)

```python
class ToastLiveRegionTest(A11yBaseTest):
    """G3: 4.1.3 + 2.2.1 — toasts announced and dismissible.

    Contract: the status container is rendered UNCONDITIONALLY on every page
    (empty when there are no messages), so the live region always exists and
    flash messages added by HTMX/fetch responses can never be missed.
    """

    def test_toast_container_is_an_always_present_status_region(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('id="toast-container"', content)
        self.assertIn('role="status"', content)
        self.assertIn('aria-live="polite"', content)

    def test_toast_template_contract_includes_dismiss_button(self):
        from django.template.loader import get_template
        src = get_template('base.html').source.decode()
        self.assertIn('toast-dismiss', src)
        self.assertIn('aria-label=', src)  # dismiss button names itself
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.ToastLiveRegionTest`

- [ ] **Step 3: Implement** in `templates/base.html`.
(a) Change the toast wrapper so the status region always exists (keep the visual `{% if messages %}` behaviour via CSS/JS, not template removal): wrap the messages list in

```html
    <!-- Toast Notifications: always-rendered live region (4.1.3) -->
    <div id="toast-container" role="status" aria-live="polite"
         class="fixed top-4 left-0 right-0 z-50 flex flex-col items-center space-y-3 pointer-events-none"></div>
```

and move the existing `{% for message in messages %}` markup *into* `#toast-container` (drop the old outer `div.fixed…space-y-3 pointer-events-auto` nesting, keep the per-toast `.toast-message` divs).
(b) Add a dismiss button inside each per-toast div (next to the icon block):

```html
                    <button type="button" class="toast-dismiss -mt-1 mr-2 p-1 rounded text-gray-400 hover:text-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-500"
                            aria-label="{% translate 'Dismiss notification' %}">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/>
                        </svg>
                    </button>
```

(c) In the toast JS: wire `.toast-dismiss` → `dismissToast(toast)`; extend auto-dismiss `2000` → `8000` ms (still time-limited, but now the user can turn it off — 2.2.1).

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.ToastLiveRegionTest` (plus full `./manage.py test chaviprom` to catch the template move).

- [ ] **Step 5: Commit**

```bash
git add templates/base.html chaviprom/tests_a11y.py
git commit -m "a11y(global): toast live region + dismiss button [G3]"
```

### Task 4: G4 — navbar hamburger focus + `aria-expanded` sync (2.4.7, 4.1.2)

**Files:**
- Modify: `templates/navbar.html` (hamburger button + script)
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.
- Produces: `#mobile-menu-toggle` with working `aria-expanded`.

- [ ] **Step 1: Write the failing test** (append)

```python
class NavbarHamburgerTest(A11yBaseTest):
    """G4: 2.4.7 + 4.1.2 — visible focus and state on the menu button."""

    def test_hamburger_has_focus_ring_and_labelled_nav(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('id="mobile-menu-toggle"', content)
        self.assertIn('focus:ring-2 focus:ring-white', content)
        # static aria-expanded is fine as initial state; the JS must sync it:
        self.assertIn("setAttribute('aria-expanded'", content)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.NavbarHamburgerTest`

- [ ] **Step 3: Implement** in `templates/navbar.html`.
(a) Hamburger button: replace the `onclick=…` line with:

```html
        <button type="button"
                id="mobile-menu-toggle"
                class="bg-blue-700 inline-flex items-center justify-center p-2 rounded-md text-white hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-white focus:ring-offset-2 focus:ring-offset-blue-700"
                aria-controls="mobile-menu"
                aria-expanded="false">
```

(remove the inline `onclick="document.getElementById('mobile-menu').classList.toggle('hidden')"`).
(b) Add to the existing `<script>`:

```html
  const toggle = document.getElementById('mobile-menu-toggle');
  if (toggle) {
    toggle.addEventListener('click', function () {
      const menu = document.getElementById('mobile-menu');
      const hidden = menu.classList.toggle('hidden');
      toggle.setAttribute('aria-expanded', String(!hidden));
    });
  }
```

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.NavbarHamburgerTest`

- [ ] **Step 5: Commit**

```bash
git add templates/navbar.html chaviprom/tests_a11y.py
git commit -m "a11y(global): hamburger focus ring + aria-expanded sync [G4]"
```

### Task 5: L1 + L5 — `autocomplete` on login fields (1.3.5)

**Files:**
- Modify: `templates/account/login.html` (username + password inputs)
- Modify: `templates/account/login_by_code.html` (email input)
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.

- [ ] **Step 1: Write the failing test** (append)

```python
class LoginAutocompleteTest(A11yBaseTest):
    """L1/L5: 1.3.5 — identity fields must carry autocomplete."""

    def test_login_fields_have_autocomplete(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('autocomplete="username"', content)
        self.assertIn('autocomplete="current-password"', content)

    def test_login_by_code_email_has_autocomplete(self):
        resp = self.client.get('/en-gb/account/login_by_code/')
        content = resp.content.decode()
        self.assertIn('autocomplete="email"', content)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.LoginAutocompleteTest`

- [ ] **Step 3: Implement.** In `login.html`, add to the username `<input>` attributes: `autocomplete="username"`; to the password input: `autocomplete="current-password"`. In `login_by_code.html` add `autocomplete="email"` to the email input.

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.LoginAutocompleteTest`

- [ ] **Step 5: Commit**

```bash
git add templates/account/login.html templates/account/login_by_code.html chaviprom/tests_a11y.py
git commit -m "a11y(login): autocomplete on username/password/email [L1,L5]"
```

### Task 6: L2 + R11 — form error association, announcement, focus (3.3.1, 4.1.3, 3.3.3)

**Files:**
- Modify: `templates/account/login.html` (error blocks)
- Modify: `templates/promapp/questionnaire_response.html` (messages container + extra_js)
- Modify: `promapp/views.py` (the two error messages in `QuestionnaireResponseView.post`)
- Create: `promapp/tests_a11y.py`
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`, `RESPONSE_PERMS` (Task 1).
- Produces: the error-association pattern (field `aria-invalid` + `aria-describedby` → per-field `#…-error[role="alert"]`; non-field errors in a focusable `role="alert"` summary; on-load focus to the first error alert when the page re-rendered with errors).

- [ ] **Step 1: Write the failing tests**

```python
# append to chaviprom/tests_a11y.py
class LoginErrorAssociationTest(A11yBaseTest):
    """L2: 3.3.1/4.1.3 — login errors identified, described, announced, focused."""

    def test_wrong_password_marks_field_and_summary(self):
        self.create_patient_user()
        resp = self.client.post('/en-gb/account/login/', {
            'login': 'a11y_patient', 'password': 'WrongPass!1', 'remember': '1'},
            follow=False)
        content = resp.content.decode()
        self.assertIn('aria-invalid="true"', content)
        self.assertIn('aria-describedby="login-password-error"', content)
        self.assertIn('id="login-password-error"', content)
        self.assertIn('role="alert"', content)
        # on-load focus hook present
        self.assertIn('login-error-focus-target', content)
```

```python
# promapp/tests_a11y.py
"""WCAG a11y regression tests — questionnaire response page."""
from chaviprom.a11y_test_utils import A11yBaseTest


class ResponsePageErrorFocusTest(A11yBaseTest):
    """R11: 3.3.1 — server errors on the response page are focusable alerts
    with actionable text; field errors are rendered and associated."""

    def test_message_error_block_is_focusable_alert(self):
        user = self.create_patient_user(perms=RESPONSE_PERMS)
        # static contract: the messages container carries role=alert + tabindex=-1
        # and the focus-on-error script is present.
        from django.template.loader import get_template
        src = get_template('promapp/questionnaire_response.html').source.decode()
        self.assertIn('role="alert"', src)
        self.assertIn('tabindex="-1"', src)
        self.assertIn('focusFirstError', src)

    def test_post_error_message_is_actionable(self):
        src = open('promapp/views.py').read()  # path relative to repo root
        self.assertIn('Please check the fields highlighted', src)
```

- [ ] **Step 2: Run and watch them fail** — `./manage.py test chaviprom.tests_a11y.LoginErrorAssociationTest promapp.tests_a11y`

- [ ] **Step 3: Implement — login.html.** For each field's error block, attach the association on the input and name the error div (repeat the same pattern for `login` and `password`; ids: `login-username-error`, `login-password-error`):

```html
            <input
              type="password"
              name="{{ form.password.name }}"
              id="{{ form.password.id_for_label }}"
              {% if form.password.errors %}aria-invalid="true" aria-describedby="login-password-error"{% endif %}
              class="…"
              placeholder="{% translate 'Password' %}"
              required
            >
            {% if form.password.errors %}
              <p id="login-password-error" class="mt-1 text-sm text-red-600" role="alert">
                {{ form.password.errors.0 }}
              </p>
            {% endif %}
```

Change the non-field-errors block to a focusable summary with correction guidance (3.3.3):

```html
        {% if form.non_field_errors %}
          <div id="login-error-focus-target" role="alert" tabindex="-1"
               class="mt-4 text-sm text-red-600 bg-red-50 border border-red-200 rounded-md px-3 py-2">
            <p class="font-semibold" aria-hidden="true">{% translate "Sign-in problem" %}</p>
            <p>{{ form.non_field_errors.0 }} {% translate "Please check the username or email and the password you entered, or use “Sign in with email code” below." %}</p>
          </div>
        {% endif %}
```

and add to the page (before `</div>` of the content block) the on-load focus script:

```html
    <script>
      // 3.3.1/4.1.3: when this page re-rendered with errors, move focus to the
      // first error so screen-reader/keyboard users land on it.
      document.addEventListener('DOMContentLoaded', function () {
        var t = document.getElementById('login-error-focus-target');
        if (t && t.textContent.trim()) { t.focus(); }
      });
    </script>
```

- [ ] **Step 4: Implement — questionnaire_response.html + view.**
(a) In the messages loop, add `tabindex="-1"` to the `role="alert"` div:

```html
          <div class="{% if message.tags == 'error' %}bg-red-100 border-red-400 text-red-700{% elif … %}" role="alert" tabindex="-1">
```

(b) In `extra_js`, after the existing `DOMContentLoaded` handler, add:

```js
    // R11: focus the first error banner when the page re-rendered with one
    // (e.g. server-side validation failure after submit).
    function focusFirstError() {
      const first = document.querySelector('[role="alert"][tabindex="-1"]');
      if (first && /error/i.test(first.dataset.messageType || first.className)) first.focus();
    }
```

and call `focusFirstError()` at the end of the DOMContentLoaded callback; add `data-message-type="{{ message.tags }}"` to the banner div.
(c) In `promapp/views.py` `QuestionnaireResponseView.post`, replace the two generic messages with actionable text (keep `messages.error`):

```python
messages.error(request, _('Some of your answers could not be saved. Please check the fields highlighted below and try again. If the problem persists, contact your care team.'))
```

(both the `except` branch and the `else` branch).

- [ ] **Step 5: Run and watch the tests pass** — `./manage.py test chaviprom.tests_a11y.LoginErrorAssociationTest promapp.tests_a11y`

- [ ] **Step 6: Commit**

```bash
git add templates/account/login.html templates/promapp/questionnaire_response.html promapp/views.py promapp/tests_a11y.py chaviprom/tests_a11y.py
git commit -m "a11y(login,response): error association, alert + focus on errors [L2,R11]"
```

**Harness probe (Task 23):** SR-journey "login submit with wrong password" → focus must land in the error summary, not `body`.

### Task 7: L3 + G5 — heading levels on login + base language section (2.4.10, 1.3.1)

**Files:**
- Modify: `templates/account/login.html` (page heading)
- Modify: `templates/base.html` (language section `<h3>` → `<h2>`)
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.

- [ ] **Step 1: Write the failing test** (append)

```python
import re

class HeadingOrderTest(A11yBaseTest):
    """L3/G5: 2.4.10 — no skipped or out-of-order heading levels."""

    @staticmethod
    def heading_levels(html):
        return [int(m) for m in re.findall(r'<h([1-6])[ >]', html)]

    def test_login_headings_do_not_start_at_h3(self):
        resp = self.client.get('/en-gb/account/login/')
        levels = self.heading_levels(resp.content.decode())
        self.assertTrue(levels)
        self.assertEqual(levels[0], 1, f'page must open with an h1, got {levels}')

    def test_login_heading_order_is_monotone(self):
        resp = self.client.get('/en-gb/account/login/')
        levels = self.heading_levels(resp.content.decode())
        # h1 (page) then h2 (language section) — no 1→3/4 skips.
        self.assertLessEqual(levels[0], 1)
        for prev, nxt in zip(levels, levels[1:]):
            self.assertLessEqual(nxt, prev + 1,
                                 f'heading level jump {prev} -> {nxt}')
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.HeadingOrderTest` (fails: first heading is h3).

- [ ] **Step 3: Implement.**
(a) `login.html` — replace the card title usage: render the page heading *outside* the card and stop passing `title` to `c-card`:

```html
    <h1 class="text-2xl font-bold text-gray-900 mb-4">{% translate "Sign in to your account" %}</h1>
    <c-card class="max-w-md">
```

(remove `title="Sign in to your account"` from the `c-card` tag; the card body is unchanged).
(b) `base.html` — change the language-section heading:

```html
<h2 class="text-gray-700 font-medium text-center">{% translate "Select Language" %}</h2>
```

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.HeadingOrderTest`

- [ ] **Step 5: Commit**

```bash
git add templates/account/login.html templates/base.html chaviprom/tests_a11y.py
git commit -m "a11y(login,global): heading order h1 + language section h2 [L3,G5]"
```

### Task 8: L4 — remember-me target size (2.5.8)

**Files:**
- Modify: `templates/account/login.html`
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.

- [ ] **Step 1: Write the failing test** (append)

```python
class LoginTargetSizeTest(A11yBaseTest):
    """L4: 2.5.8 — remember-me checkbox hit area ≥ 24×24 CSS px."""

    def test_checkbox_meets_minimum_target_size(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        # the checkbox must no longer be the 16px (h-4 w-4) size
        self.assertNotIn('h-4 w-4 text-blue-600', content)
        self.assertIn('h-6 w-6', content)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.LoginTargetSizeTest`

- [ ] **Step 3: Implement** — in `login.html` change the remember-me checkbox classes from `h-4 w-4` to `h-6 w-6` (24×24 CSS px):

```html
              class="h-6 w-6 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
```

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.LoginTargetSizeTest`

- [ ] **Step 5: Commit**

```bash
git add templates/account/login.html chaviprom/tests_a11y.py
git commit -m "a11y(login): 24px remember-me target [L4]"
```

### Task 9: Q1 + 1.1.1 — proper tablist semantics on My Questionnaires (4.1.2)

**Files:**
- Modify: `templates/promapp/my_questionnaire_list.html` (tab bar markup + script)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.
- Produces: `role="tablist"` with two `#tab-questionnaires` / `#tab-schedule` tabs, `aria-labelledby`-wired panels, roving-tabindex + arrow keys.

- [ ] **Step 1: Write the failing tests** (append to `promapp/tests_a11y.py`)

```python
class QuestionnaireListTabsTest(A11yBaseTest):
    """Q1: 4.1.2 — WAI-ARIA tabs: tablist parent, labelled panels, roving tabindex."""

    def setUp(self):
        # The tab bar only renders when all_schedules_consolidated is non-empty,
        # which needs a QuestionnairePatientSchedule row.
        from patientapp.models import PatientQuestionnaire
        from promapp.models import QuestionnairePatientSchedule
        from promapp.tests.test_questionnaire_drafts import make_questionnaire
        from django.utils import timezone

        self.user = self.create_patient_user()
        self.client.force_login(self.user)
        self.q = make_questionnaire('TabsA11y')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.user.patient, questionnaire=self.q,
            display_questionnaire=True)
        QuestionnairePatientSchedule.objects.create(
            patient_questionnaire=self.pq,
            date_assessment=timezone.now())

    def _list_html(self):
        return self.client.get('/en-gb/promapp/my-questionnaires/').content.decode()

    def test_tablist_semantics_present(self):
        content = self._list_html()
        self.assertIn('role="tablist"', content)
        self.assertIn('id="tab-questionnaires"', content)
        self.assertIn('id="tab-schedule"', content)
        self.assertIn('aria-labelledby="tab-questionnaires"', content)
        self.assertIn('aria-labelledby="tab-schedule"', content)
        self.assertIn('selectTab', content)  # roving-tabindex + arrow-key JS

    def test_tab_icons_are_aria_hidden(self):
        content = self._list_html()
        self.assertIn('aria-hidden="true"', content)
```

- [ ] **Step 2: Run and watch them fail** — `./manage.py test promapp.tests_a11y.QuestionnaireListTabsTest`

- [ ] **Step 3: Implement.**
(a) Tab bar container:

```html
    <div role="tablist" aria-label="{% translate 'My questionnaires and assessment schedule' %}" class="flex items-center gap-2 border-b border-gray-300 mb-6">
```

(b) First tab button — add `id`, roving `tabindex`, `aria-selected="true"` (existing):

```html
      <button type="button" id="tab-questionnaires" role="tab" tabindex="0"
              aria-selected="true" aria-controls="panel-questionnaires"
              data-target="panel-questionnaires"
              class="mn-tab px-4 py-2 font-semibold border-b-2 -mb-px transition-colors border-blue-600 text-blue-700">
```

(c) Second tab button — same, with `id="tab-schedule"` and `tabindex="-1"` (inactive), and add `aria-hidden="true"` to its calendar `<svg>`:

```html
      <button type="button" id="tab-schedule" role="tab" tabindex="-1"
              aria-selected="false" aria-controls="panel-schedule"
              data-target="panel-schedule"
              class="mn-tab px-4 py-2 font-semibold border-b-2 -mb-px transition-colors border-transparent text-gray-500 hover:text-gray-700 flex items-center gap-2">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
```

(d) Panels — add `aria-labelledby` (+ `tabindex="-1"` so they can receive focus when selected):

```html
  <div id="panel-questionnaires" role="tabpanel" tabindex="-1" aria-labelledby="tab-questionnaires">
  ...
  <div id="panel-schedule" role="tabpanel" tabindex="-1" aria-labelledby="tab-schedule" class="hidden">
```

(e) Replace the existing "Simple tab switching" script block with the WAI-ARIA tabs pattern (keep the confirm + pageshow handlers above it untouched):

```html
    // WAI-ARIA tabs: click + arrow keys + roving tabindex (WCAG 4.1.2 / APG)
    var tabs = Array.prototype.slice.call(document.querySelectorAll('.mn-tab'));
    if (tabs.length < 2) return;

    function selectTab(tab, moveFocus) {
        tabs.forEach(function (t) {
            var active = (t === tab);
            var panel = document.getElementById(t.getAttribute('data-target'));
            t.setAttribute('aria-selected', String(active));
            t.tabIndex = active ? 0 : -1;
            t.classList.toggle('border-blue-600', active);
            t.classList.toggle('text-blue-700', active);
            t.classList.toggle('border-transparent', !active);
            t.classList.toggle('text-gray-500', !active);
            t.classList.toggle('hover:text-gray-700', !active);
            if (panel) panel.classList.toggle('hidden', !active);
        });
        if (moveFocus) tab.focus();
    }

    tabs.forEach(function (tab) {
        tab.addEventListener('click', function () { selectTab(tab, false); });
        tab.addEventListener('keydown', function (e) {
            var idx = tabs.indexOf(tab);
            var next = null;
            if (e.key === 'ArrowRight') next = tabs[(idx + 1) % tabs.length];
            else if (e.key === 'ArrowLeft') next = tabs[(idx - 1 + tabs.length) % tabs.length];
            else if (e.key === 'Home') next = tabs[0];
            else if (e.key === 'End') next = tabs[tabs.length - 1];
            if (next) { e.preventDefault(); selectTab(next, true); }
        });
    });
```

- [ ] **Step 4: Run and watch the tests pass** — `./manage.py test promapp.tests_a11y.QuestionnaireListTabsTest`

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/my_questionnaire_list.html promapp/tests_a11y.py
git commit -m "a11y(my-questionnaires): WAI-ARIA tablist semantics + arrow keys [Q1]"
```

**Harness probe (Task 23):** tab-walk on the list page — Tab enters first tab; ArrowRight moves to schedule tab and its panel gains focus; no `aria-required-parent` axe violations.

### Task 10: Q2 — CTA contrast on My Questionnaires (1.4.3)

**Files:**
- Modify: `templates/promapp/my_questionnaire_list.html` (4 button/link classes)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.

**Measured ratios:** white on green-600 3.30:1, on amber-600 3.19:1 (fail); on green-700 5.12:1, on amber-700 5.60:1 (pass).

- [ ] **Step 1: Write the failing test** (append)

```python
class QuestionnaireListContrastTest(A11yBaseTest):
    """Q2: 1.4.3 — CTA buttons must meet 4.5:1 (white on green-700/amber-700)."""

    def test_cta_uses_dark_enough_backgrounds(self):
        from patientapp.models import PatientQuestionnaire
        from promapp.tests.test_questionnaire_drafts import make_questionnaire

        user = self.create_patient_user()
        self.client.force_login(user)
        q = make_questionnaire('ContrastA11y')
        PatientQuestionnaire.objects.create(
            patient=user.patient, questionnaire=q, display_questionnaire=True)
        resp = self.client.get('/en-gb/promapp/my-questionnaires/')
        content = resp.content.decode()
        self.assertNotIn('bg-green-600', content)
        self.assertNotIn('bg-amber-600', content)
        self.assertIn('bg-green-700 hover:bg-green-800', content)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.QuestionnaireListContrastTest`

- [ ] **Step 3: Implement** — in `my_questionnaire_list.html`, four replacements:
1. The card CTA link: `class="inline-block {% if pq.in_progress %}bg-amber-600 hover:bg-amber-700{% else %}bg-green-600 hover:bg-green-700{% endif %} …"` → `… bg-amber-700 hover:bg-amber-800 … bg-green-700 hover:bg-green-800 …`
2. "Answer New Questionnaire" submit button: `bg-green-600 hover:bg-green-700` → `bg-green-700 hover:bg-green-800`.
3. Schedule "Answer" link: `bg-green-600 … hover:bg-green-700` → `bg-green-700 … hover:bg-green-800`.
4. Leave the green *badges* (`bg-green-100 text-green-800`) untouched — they already pass (6.49:1).

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.QuestionnaireListContrastTest`

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/my_questionnaire_list.html promapp/tests_a11y.py
git commit -m "a11y(my-questionnaires): CTA contrast green-700/amber-700 [Q2]"
```

**Harness probe (Task 23):** axe contrast run on the list page → 0 failures for these nodes; verify visually (green-700 still reads as the "go" colour).

### Task 11: R1 + R2 (+ closes R14) — Likert focus ring + question focus management (2.4.7, 2.4.3, 3.2.2)

**Files:**
- Modify: `templates/promapp/questionnaire_response.html` (option-content classes ×2, question heading, `showQuestion`, initial show)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.
- Produces: `#question-heading-<n>[tabindex="-1"]` (used by Task 13 for `aria-labelledby`).

- [ ] **Step 1: Write the failing test** (append)

```python
class LikertFocusTest(A11yBaseTest):
    """R1/R2: 2.4.7 + 2.4.3 — visible focus on Likert cards; focus follows the
    question on every navigation (auto-advance included)."""

    @staticmethod
    def _src():
        from django.template.loader import get_template
        return get_template('promapp/questionnaire_response.html').source.decode()

    def test_likert_option_cards_have_focus_ring(self):
        src = self._src()
        self.assertIn('peer-focus-visible:ring-2', src)
        self.assertIn('peer-focus-visible:ring-blue-600', src)

    def test_question_heading_is_focusable_and_focus_is_moved(self):
        src = self._src()
        self.assertIn('id="question-heading-', src)
        self.assertIn('tabindex="-1"', src)
        # showQuestion must move focus to the new question heading
        self.assertIn('if (moveFocus && questionHeading) questionHeading.focus()', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.LikertFocusTest`

- [ ] **Step 3: Implement.**
(a) Both Likert grid branches (≤6 and >6 options): the `.option-content` div — append to its class list:

```
peer-focus-visible:ring-2 peer-focus-visible:ring-blue-600 peer-focus-visible:ring-offset-2
```

(b) Question heading (the `<h3 class="text-xl font-medium text-gray-900 mb-4">` inside each question block):

```html
              <h3 id="question-heading-{{ qi.question_number }}" tabindex="-1"
                  class="text-xl font-medium text-gray-900 mb-4 focus:outline-none focus:ring-2 focus:ring-blue-600 rounded">
```

(c) `showQuestion(index)` → add an optional focus flag and move focus at the end:

```js
    async function showQuestion(index, moveFocus = true) {
```

…and after the progress-text update (`progressText.textContent = …`), insert:

```js
      // 2.4.3/2.4.7: keyboard/SR users must land ON the new question.
      const questionHeading = newQuestion.querySelector('[id^="question-heading-"]');
      if (moveFocus && questionHeading) questionHeading.focus();
```

(d) Initial load must NOT steal focus: change the `initialShow` IIFE's two `showQuestion(i)` / `showQuestion(start)` calls to `showQuestion(i, false)` / `showQuestion(start, false)`.

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.LikertFocusTest`

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/questionnaire_response.html promapp/tests_a11y.py
git commit -m "a11y(response): visible Likert focus + focus follows question [R1,R2,R14]"
```

**Harness probe (Task 23):** SR-journey: answer a Likert option with keyboard → focus must be on the next question's h3 (not `body`); Tab through options → ring visible on each card (screenshot diff).

### Task 12: R7 + R8 — non-colour selection indicator + response-page contrast (1.4.1, 1.4.3)

**Files:**
- Modify: `templates/promapp/questionnaire_response.html` (option-content class lists ×2, check icon span ×2, extra_css, JS in `applyLikertHues` + initial state)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`; the `.option-content.is-selected` class toggled by `applyLikertHues`.
- Produces: `.is-selected` visual contract (2 px outline + check icon) used by the test.

**Measured ratios:** white on green-700 5.12:1, on orange-700 5.97:1 (pass vs 3.30/3.56 before).

- [ ] **Step 1: Write the failing test** (append)

```python
class ResponseSelectionAndContrastTest(A11yBaseTest):
    """R7/R8: 1.4.1 + 1.4.3 — selection state non-colour; CTAs ≥ 4.5:1."""

    @staticmethod
    def _src():
        from django.template.loader import get_template
        return get_template('promapp/questionnaire_response.html').source.decode()

    def test_selection_has_shape_indicator(self):
        src = self._src()
        self.assertIn('.option-content.is-selected', src)      # outline rule
        self.assertIn('opt-check', src)                        # check icon
        self.assertIn('is-selected', src)                      # JS toggles it

    def test_nav_buttons_use_contrast_passing_backgrounds(self):
        src = self._src()
        self.assertNotIn('bg-green-600', src)   # Next Question / selected option
        self.assertNotIn('bg-orange-600', src)  # Skip to Submit
        self.assertIn('bg-green-700', src)
        self.assertIn('bg-orange-700', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.ResponseSelectionAndContrastTest`

- [ ] **Step 3: Implement.**
(a) Both option branches: (i) add `relative` to `.option-content`'s classes; (ii) replace `peer-checked:bg-green-600 peer-checked:border-green-600` with `peer-checked:bg-green-700 peer-checked:border-green-700`; (iii) insert the check icon as the first child of `.option-content`:

```html
<span class="opt-check absolute top-1 right-1 hidden items-center justify-center w-5 h-5 rounded-full bg-white text-green-700 border border-green-700" aria-hidden="true">
  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path>
  </svg>
</span>
```

(b) In `extra_css` add:

```css
.option-content.is-selected { outline: 2px solid #1d4ed8; outline-offset: 2px; }
.option-content.is-selected .opt-check { display: inline-flex; }
```

(c) The existing `applyLikertHues()` **early-returns for "No Direction" scales**, so the selection-state toggle must live in its own unconditional binding — add this immediately after the `applyLikertHues();` call inside the page's main `DOMContentLoaded` handler:

```js
    // R7: selection state is a shape (outline + check icon), not just colour —
    // must work for every Likert question regardless of score direction.
    document.querySelectorAll('.likert-options').forEach(function (container) {
      // Initial pass (restored drafts show the indicator on load)
      container.querySelectorAll('.option-content').forEach(function (el) {
        const label = el.closest('label');
        const paired = label ? label.querySelector('input[type="radio"]') : null;
        el.classList.toggle('is-selected', !!(paired && paired.checked));
      });
      // Toggle on every selection change
      container.querySelectorAll('input[type="radio"]').forEach(function (radio) {
        radio.addEventListener('change', function () {
          container.querySelectorAll('.option-content').forEach(function (el) {
            const label = el.closest('label');
            const paired = label ? label.querySelector('input[type="radio"]') : null;
            el.classList.toggle('is-selected', !!(paired && paired.checked));
          });
        });
      });
    });
```

(d) Change the JS inline selected colour from `#16a34a` (green-600) to `#15803d` (green-700) in both `setProperty` lines of the change handler.
(e) Buttons: "Next Question" `bg-green-600 hover:bg-green-700` → `bg-green-700 hover:bg-green-800`; "Skip to Submit" `bg-orange-600 hover:bg-orange-700` → `bg-orange-700 hover:bg-orange-800`.

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.ResponseSelectionAndContrastTest`

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/questionnaire_response.html promapp/tests_a11y.py
git commit -m "a11y(response): non-colour Likert selection + CTA contrast [R7,R8]"
```

**Harness probe (Task 23):** axe contrast on response page → 0 white-on-green/orange failures; screenshot of selected option shows outline + check.

### Task 13: R3 — accessible names on Text/Number/Range inputs + Likert group (3.3.2, 4.1.2)

**Files:**
- Modify: `templates/promapp/questionnaire_response.html` (Text, Number, Range branches; Likert grids ×2; Media file input)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: `#question-heading-{{ qi.question_number }}` from Task 11.

- [ ] **Step 1: Write the failing test** (append)

```python
class ResponseInputNamesTest(A11yBaseTest):
    """R3: 3.3.2/4.1.2 — every answer control has an accessible name tied to
    its question; Likert group is a named fieldset; no dead template refs."""

    @staticmethod
    def _src():
        from django.template.loader import get_template
        return get_template('promapp/questionnaire_response.html').source.decode()

    def test_text_and_number_inputs_are_labelled(self):
        src = self._src()
        self.assertIn('aria-labelledby="question-heading-{{ qi.question_number }}"', src)

    def test_range_slider_is_labelled(self):
        src = self._src()
        self.assertIn('aria-labelledby="question-heading-{{ qi.question_number }}" aria-valuetext', src)

    def test_likert_options_are_in_a_named_fieldset(self):
        src = self._src()
        self.assertIn('<fieldset class="border-0 p-0 m-0">', src)
        self.assertIn('<legend class="sr-only">', src)

    def test_dead_form_reference_removed(self):
        src = self._src()
        self.assertNotIn('{{ form.response_qi.id }}', src)

    def test_media_file_input_has_name(self):
        src = self._src()
        self.assertIn('media-file-input" aria-label=', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.ResponseInputNamesTest`

- [ ] **Step 3: Implement.**
First: delete the dead `{{ form.response_qi.id }}` line from **every** response branch that has one (Text, Number, Likert ×2, Range, Media) — it references a non-existent `response_qi` field, renders nothing, and the test asserts it is gone.
(a) Text branch — name the textarea:

```html
            {% if qi.item.response_type == 'Text' %}
              <div class="form-group">
                <textarea name="response_{{ qi.id }}"
                          aria-labelledby="question-heading-{{ qi.question_number }}"
                          class="w-full px-4 py-3 text-lg border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                          rows="3"
                          placeholder="{% translate 'Enter your response here...' %}">{{ item_data.draft_value|default:'' }}</textarea>
              </div>
```

(b) Number branch — same pattern on the `<input type="number">` (`aria-labelledby="question-heading-{{ qi.question_number }}"`).
(c) Range branch — on the `<input type="range">`:

```html
                  <input type="range"
                         name="response_{{ qi.id }}"
                         aria-labelledby="question-heading-{{ qi.question_number }}" aria-valuetext="{{ item_data.draft_value|default:qi.item.range_response.min_value }}{% if item_data.translated_range_scale.min_value_text %} — {{ item_data.translated_range_scale.min_value_text }}{% endif %}"
                         value="{{ item_data.draft_value|default:qi.item.range_response.min_value }}"
                         …
```

(drop the dead line; keep `min/max/step/class/oninput` as-is).
(d) Both Likert branches — wrap the `.likert-options` grid in a fieldset whose legend names the group:

```html
                  <fieldset class="border-0 p-0 m-0">
                    <legend class="sr-only">{% blocktranslate with n=qi.question_number %}Question {{ n }}{% endblocktranslate %}</legend>
                    <div class="likert-options grid …existing grid classes…" data-direction="…">
                      …existing options…
                    </div>
                  </fieldset>
```

(e) Media file input (in `media_recorder.html`):

```html
  <input type="file" name="response_media_{{ question_id }}" class="media-file-input" aria-label="{% translate 'Recording upload' %}" style="display: none;" accept="audio/*,video/*">
```

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.ResponseInputNamesTest`

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/questionnaire_response.html templates/promapp/components/media_recorder.html promapp/tests_a11y.py
git commit -m "a11y(response): label Text/Number/Range, Likert fieldset [R3]"
```

**Harness probe (Task 23):** axe on a questionnaire containing one Text, one Number, one Range item (create test data per the harness notes in `templates/AUDIT-ACCESSIBILITY.md`) → 0 `label` violations.

### Task 14: R4 + R12 + R13 — media recorder accessible names, state, and status (4.1.2, 1.4.1, 4.1.3, 1.4.3)

**Files:**
- Modify: `templates/promapp/components/media_recorder.html`
- Modify: `templates/promapp/components/media_recorder_script.html` (the audio/video toggle handler)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: the existing `media-type-btn` toggle handler in `media_recorder_script.html` (locate via `media-type-btn` / `data-type`).
- Produces: `aria-pressed` on both toggle buttons; `aria-live` status region.

- [ ] **Step 1: Write the failing test** (append)

```python
class MediaRecorderA11yTest(A11yBaseTest):
    """R4/R12/R13: recorder controls named; toggle state exposed; status announced."""

    @staticmethod
    def _recorder_src():
        from django.template.loader import get_template
        return get_template('promapp/components/media_recorder.html').source.decode()

    def test_record_stop_pause_have_accessible_names(self):
        src = self._recorder_src()
        for needle in ('aria-label="{% translate \'Record\' %}"',
                       'aria-label="{% translate \'Stop recording\' %}"',
                       'aria-label="{% translate \'Pause recording\' %}"'):
            self.assertIn(needle, src)

    def test_audio_video_toggle_exposes_pressed_state(self):
        src = self._recorder_src()
        self.assertIn('aria-pressed="true"', src)
        self.assertIn('aria-pressed="false"', src)
        script = get_template('promapp/components/media_recorder_script.html').source.decode()
        self.assertIn('aria-pressed', script)

    def test_status_and_progress_are_announced(self):
        src = self._recorder_src()
        self.assertIn('aria-live="polite"', src)
        self.assertIn('role="status"', src)

    def test_recording_area_text_contrast(self):
        src = self._recorder_src()
        self.assertNotIn('text-gray-500', src)  # "Audio Recording Area" -> gray-600
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.MediaRecorderA11yTest`

- [ ] **Step 3: Implement** in `media_recorder.html`:
(a) Toggle buttons — add pressed state (Audio active by default):

```html
      <button type="button" class="media-type-btn active" data-type="audio" aria-pressed="true">
      <button type="button" class="media-type-btn" data-type="video" aria-pressed="false">
```

(b) Status block — one live region wrapping text + timer:

```html
      <div class="status-display text-center" aria-live="polite">
        <div class="status-text text-lg font-medium text-gray-700">{% translate "Ready to record" %}</div>
        <div class="timer-display text-2xl font-mono text-blue-600 mt-2" style="display: none;">00:00</div>
      </div>
```

(c) Record/Stop/Pause — add `aria-label` on each button (keep the SVG, add `aria-hidden="true"` to each):

```html
        <button type="button" class="record-btn …" aria-label="{% translate 'Record' %}">
          <svg … aria-hidden="true">
        <button … class="stop-btn …" aria-label="{% translate 'Stop recording' %}">
        <button … class="pause-btn …" aria-label="{% translate 'Pause recording' %}">
```

(d) Upload progress — mark it a status region:

```html
  <div class="upload-progress mt-4" style="display: none;" role="status">
```

(e) "Audio Recording Area" span: `text-gray-500` → `text-gray-600` (4.47→4.83:1… actually gray-600 on gray-200 = 5.17:1 — passes).

In `media_recorder_script.html`, in the handler that switches active type (the one that toggles the `.active` class on `.media-type-btn`), sync the state:

```js
        document.querySelectorAll('.media-type-btn').forEach(function (btn) {
          const active = btn.getAttribute('data-type') === type;
          btn.classList.toggle('active', active);
          btn.setAttribute('aria-pressed', String(active));
        });
```

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.MediaRecorderA11yTest`

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/components/media_recorder.html templates/promapp/components/media_recorder_script.html promapp/tests_a11y.py
git commit -m "a11y(recorder): names on record/stop/pause, pressed state, live status [R4,R12,R13]"
```

**Harness probe (Task 23):** axe on a questionnaire with a Media item → 0 `button-name` violations; SR walk hears "Ready to record" → "Recording…".

### Task 15: R5 + R6 — progress bar semantics + heading order (4.1.2, 2.4.10)

**Files:**
- Modify: `templates/promapp/questionnaire_response.html`
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Consumes: `showQuestion` (Task 11 already modified it — keep both changes).

- [ ] **Step 1: Write the failing test** (append)

```python
class ResponseProgressAndHeadingsTest(A11yBaseTest):
    """R5/R6: progress bar is an exposed progressbar; headings never skip."""

    @staticmethod
    def _src():
        from django.template.loader import get_template
        return get_template('promapp/questionnaire_response.html').source.decode()

    def test_progress_bar_has_progressbar_semantics(self):
        src = self._src()
        self.assertIn('role="progressbar"', src)
        self.assertIn('aria-valuemin="0"', src)
        self.assertIn('aria-valuemax="{{ items_with_translations|length }}"', src)
        self.assertIn('aria-valuenow="1"', src)
        self.assertIn('aria-label="{% translate \'Questionnaire progress\' %}"', src)
        # JS keeps aria-valuenow in sync
        self.assertIn('setAttribute(\'aria-valuenow\'', src)

    def test_question_headings_are_h2_under_h1(self):
        src = self._src()
        self.assertNotIn('<h3 id="question-heading-"', src)
        self.assertIn('<h2 id="question-heading-"', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.ResponseProgressAndHeadingsTest`

- [ ] **Step 3: Implement.**
(a) Progress bar markup:

```html
        <div class="mt-2 w-full bg-gray-200 rounded-full h-2"
             role="progressbar" id="questionnaire-progress"
             aria-valuemin="0" aria-valuemax="{{ items_with_translations|length }}" aria-valuenow="1"
             aria-label="{% translate 'Questionnaire progress' %}">
          <div id="progress-bar" class="bg-blue-600 h-2 rounded-full" style="width: 0%"></div>
        </div>
```

(b) In `showQuestion`, after the existing progress updates, add:

```js
      const progressRegion = document.getElementById('questionnaire-progress');
      if (progressRegion) progressRegion.setAttribute('aria-valuenow', String(index + 1));
```

(c) Question heading: change `<h3 id="question-heading-{{ qi.question_number }}" …>` to `<h2 id="question-heading-{{ qi.question_number }}" …>` (Task 11 already added id/tabindex — only the tag changes; the thank-you `<h2>` and preview `<h2>` now sit at the same level → order h1 → h2 → h2 ✓).

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.ResponseProgressAndHeadingsTest` (and re-run `LikertFocusTest` — it references the heading id, not the tag, so it stays green).

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/questionnaire_response.html promapp/tests_a11y.py
git commit -m "a11y(response): progressbar semantics + h2 question headings [R5,R6]"
```

### Task 16: R10 — mark language fallbacks with `lang` (3.1.2)

**Files:**
- Modify: `promapp/views.py` (`QuestionnaireResponseView.get_translated_items`)
- Modify: `templates/promapp/questionnaire_response.html` (question heading + option text spans)
- Modify: `promapp/tests_a11y.py`

**Interfaces:**
- Produces: `item_data['item_lang']` and `item_data['option_lang']` (language codes, e.g. `'en-gb'`), set for every item.

- [ ] **Step 1: Write the failing test** (append)

```python
from django.utils import translation


class ResponseLanguageFallbackTest(A11yBaseTest):
    """R10: 3.1.2 — when item text falls back to another language, the context
    records which language it is so the template can set lang="…"."""

    def test_item_lang_is_tracked_on_fallback(self):
        from promapp.models import Item, Questionnaire, QuestionnaireItem
        from promapp.views import QuestionnaireResponseView
        from patientapp.models import PatientQuestionnaire

        user = self.create_patient_user()
        questionnaire = Questionnaire.objects.create()
        questionnaire.set_current_language('en-gb')
        questionnaire.name = 'A11y Fallback Q'
        questionnaire.save()
        item = Item.objects.create(response_type='Text')
        item.set_current_language('en-gb')  # ONLY an English translation exists
        item.name = 'What is your favourite colour?'
        item.save()
        qitem = QuestionnaireItem.objects.create(
            questionnaire=questionnaire, item=item, question_number=1)
        pq = PatientQuestionnaire.objects.create(
            patient=user.patient, questionnaire=questionnaire)

        translation.activate('hi')
        self.addCleanup(translation.deactivate)
        view = QuestionnaireResponseView()
        view.object = pq
        _items, data = view.get_translated_items(questionnaire)
        self.assertEqual(data[0]['item_lang'], 'en-gb')
        self.assertNotEqual(data[0]['item_lang'], 'hi')
```

(If `Questionnaire.objects.create()` requires additional non-nullable fields, copy a minimal creation from an existing test — `grep -rn "Questionnaire.objects.create" promapp patientapp --include="*.py" | head`.)

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.ResponseLanguageFallbackTest`

- [ ] **Step 3: Implement** in `get_translated_items`:
(a) Item name — replace the (template-side) language assumption with an explicit resolved-language record. Add, right after building each `item_data` dict:

```python
            item_data['item_lang'] = self._resolve_item_lang(qi.item)
```

and add this helper method to the class:

```python
    @staticmethod
    def _resolve_item_lang(item):
        """Which language will the template actually render for this item?

        Mirrors the template fallback chain: current language -> en-gb ->
        first available translation.
        """
        from django.conf import settings
        translations = item.translations
        try:
            current = get_language()
        except Exception:
            current = settings.LANGUAGE_CODE
        for code in (current, 'en-gb'):
            found = translations.filter(language_code=code).first()
            if found is not None:
                return code
        first = translations.order_by('language_code').first()
        return first.language_code if first is not None else current
```

(b) Likert options — the existing try/except chain can also silently yield an *empty* queryset for a missing language (parler managers do not raise on absent translations), so replace it with an existence check that records the language:

```python
            if qi.item.response_type == 'Likert' and qi.item.likert_response:
                option_manager = qi.item.likert_response.likertscaleresponseoption_set
                option_lang = None
                for code in (current_language, 'en-gb'):
                    candidate = option_manager.language(code).order_by('option_order')
                    if candidate.exists():
                        options = candidate
                        option_lang = code
                        break
                if option_lang is None:
                    options = option_manager.all().order_by('option_order')
                    first_opt = option_manager.all().order_by('language_code').first()
                    option_lang = first_opt.language_code if first_opt else current_language
                item_data['option_lang'] = option_lang
```

(c) Template — question heading and option text carry the language (attribute only when known; a known `lang` on the *current* language is harmless and self-documenting):

```html
              <h2 id="question-heading-{{ qi.question_number }}" tabindex="-1"
                  {% if item_data.item_lang %}lang="{{ item_data.item_lang }}"{% endif %}
                  class="…">
```

and on both option branches' `<span class="text-2xl font-medium">`:

```html
                              <span class="text-2xl font-medium"
                                    {% if item_data.option_lang %}lang="{{ item_data.option_lang }}"{% endif %}>
```

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.ResponseLanguageFallbackTest` (plus full `./manage.py test promapp` — the fallback rework must not change which options render for questionnaires that DO have the current language).

- [ ] **Step 5: Commit**

```bash
git add promapp/views.py templates/promapp/questionnaire_response.html promapp/tests_a11y.py
git commit -m "a11y(response): lang attribute on translation fallbacks [R10]"
```

### Task 17: R9 — 320 px reflow on the response page (1.4.10)

**Files:**
- Modify: `templates/promapp/questionnaire_response.html`
- Test: `promapp/tests_a11y.py` (contract) + Playwright probe (Task 23 harness)

**Interfaces:**
- Consumes: nothing.

**Root cause (runtime-verified, Phase 3):** at 320 px the Likert option row (and the media block) push scroll width to 348 px. The option cards use `min-w-[120px]` inside a 2-column `sm:` grid, and at 320 px the `grid-cols-1 sm:grid-cols-2` boundary (sm = 640 px) already gives one column — so the overflow comes from the card's intrinsic min-width + the card's padding + the container padding (max-w-3xl wrapper `px-4` = 32 px + card `p-6` = 48 px leaves 320-32-48 = 240 px content; a 120 px min card fits, but the *value chip + emoji + text* line inside can exceed it). The robust fix is to let the card content wrap and shrink.

- [ ] **Step 1: Write the failing contract test** (append)

```python
class ResponseReflowTest(A11yBaseTest):
    """R9: 1.4.10 — Likert cards must be able to shrink at 320 px."""

    @staticmethod
    def _src():
        from django.template.loader import get_template
        return get_template('promapp/questionnaire_response.html').source.decode()

    def test_option_cards_allow_shrink_and_wrap(self):
        src = self._src()
        # min-w-[120px] is what forces the 348px overflow; replace with
        # min-w-0 + wrapping text on the option text span.
        self.assertNotIn('min-w-[120px]', src)
        self.assertIn('break-words', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test promapp.tests_a11y.ResponseReflowTest`

- [ ] **Step 3: Implement** (both option branches):
- `.option-content` classes: `min-w-[120px]` → `min-w-0` (keep everything else).
- Option text span: add `break-words` (`<span class="text-2xl font-medium break-words" …`).
- The media preview block inside options: `w-full max-w-[100px]` → `w-full max-w-[96px]` on the video (96 px keeps the row inside 240 px with padding).

- [ ] **Step 4: Run and watch it pass** — `./manage.py test promapp.tests_a11y.ResponseReflowTest`. The *real* proof is the harness probe below (the template contract is a proxy).

- [ ] **Step 5: Commit**

```bash
git add templates/promapp/questionnaire_response.html promapp/tests_a11y.py
git commit -m "a11y(response): 320px reflow — shrinkable Likert cards [R9]"
```

**Harness probe (Task 23, BLOCKING for this task's sign-off):** Playwright at 320×640, `document.documentElement.scrollWidth` on the response page (questionnaire with a 6-option Likert + a Media item) must be ≤ 320. Re-run `phase3/extend.js` from `templates/AUDIT-ACCESSIBILITY.md`.

### Task 18: P1 + P2 + P3 — portal item filter: keyboard access, ARIA state, labelled search (2.1.1, 4.1.2, 3.3.2)

**Files:**
- Modify: `templates/patientapp/patient_portal.html` (filter dropdown markup + script)
- Create: `patientapp/tests_a11y.py`
- Modify: `chaviprom/a11y_test_utils.py` (add `PORTAL_PERMS`? not needed — portal needs only auth + Patient profile; use `A11yBaseTest` as-is)

**Interfaces:**
- Produces: `.item-option` elements that are `<button aria-pressed>`; `#item-filter-button[aria-expanded][aria-controls="item-filter-dropdown"]`; labelled `#item-search`.

- [ ] **Step 1: Write the failing tests**

```python
# patientapp/tests_a11y.py
"""WCAG a11y regression tests — patient portal."""
from django.test import TestCase
from django.utils import timezone

from chaviprom.a11y_test_utils import A11yBaseTest
from patientapp.models import Institution, PatientQuestionnaire
from promapp.models import QuestionnaireSubmission, SubmissionStateChoices
from promapp.tests.test_questionnaire_drafts import (
    make_item, make_questionnaire,
)


class PortalA11yBase(A11yBaseTest):
    """Patient with an assigned questionnaire (one Text item) plus one FINAL
    submission — so the portal renders available_items AND the response-
    history table/toggle. Reuses the draft-suite builders (same models, no
    encryption needed: names stay NULL)."""

    def setUp(self):
        self.patient_user = self.create_patient_user()
        self.patient = self.patient_user.patient
        self.institution = Institution.objects.create(name='Portal A11y Inst')
        self.q = make_questionnaire('PortalA11y')
        self.qi = make_item(self.q, 1, 'A11y Text Item')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True)
        self.submission = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-12-01 10:00:00')
        self.client.force_login(self.patient_user)

    def _portal_html(self):
        return self.client.get('/en-gb/patientapp/my-portal/').content.decode()


class PortalItemFilterTest(PortalA11yBase):
    """P1/P2/P3: filter options keyboard-operable, button state exposed, search labelled."""

    def test_item_options_are_real_buttons(self):
        content = self._portal_html()
        self.assertIn('<button type="button" class="item-option', content)
        self.assertIn('aria-pressed=', content)

    def test_filter_button_exposes_expanded_state_and_controls(self):
        content = self._portal_html()
        self.assertIn('id="item-filter-button"', content)
        self.assertIn('aria-expanded="false"', content)
        self.assertIn('aria-controls="item-filter-dropdown"', content)

    def test_search_input_is_labelled(self):
        import re
        content = self._portal_html()
        m = re.search(r'<input[^>]*id="item-search"[^>]*>', content)
        self.assertIsNotNone(m, 'search input not found')
        self.assertIn('aria-label=', m.group(0))
```

- [ ] **Step 2: Run and watch them fail** — `./manage.py test patientapp.tests_a11y`

- [ ] **Step 3: Implement** in `patient_portal.html`.
(a) Each item option becomes a button (template loop):

```html
                                <button type="button" class="item-option w-full text-left cursor-pointer p-2 hover:bg-gray-100 rounded text-sm border-b border-gray-100 last:border-b-0" aria-pressed="false" data-item-id="{{ item.id }}" data-item-name="{{ item.name }}">
                                    <span class="font-medium">{{ item.name }}</span>
                                    {% with first_scale=item.construct_scale.first %}
                                        {% if first_scale %}
                                            <span class="block text-xs text-gray-500">{{ first_scale.name }}</span>
                                        {% endif %}
                                    {% endwith %}
                                </button>
```

(the inner `<div>`s become `<span>`s — divs are invalid inside buttons).
(b) Filter trigger button: add `aria-expanded="false" aria-controls="item-filter-dropdown"`.
(c) Search input: add `aria-label="{% translate 'Search items' %}"`.
(d) Script changes:
- Toggle: set `itemFilterButton.setAttribute('aria-expanded', String(!hidden))` whenever the dropdown visibility changes (open on click; close on outside click and after Apply/Clear).
- Escape closes: `itemFilterDropdown.addEventListener('keydown', e => { if (e.key === 'Escape') { close it; itemFilterButton.focus(); } });`
- Selection: replace the class-toggling on `.item-option` with:

```js
                if (existingInput) {
                    existingInput.remove();
                    itemOption.setAttribute('aria-pressed', 'false');
                } else {
                    …create hidden input…
                    itemOption.setAttribute('aria-pressed', 'true');
                    itemOption.classList.add('bg-blue-100', 'text-blue-700');
                }
```

(and remove `bg-blue-100 text-blue-700` on deselect; the `aria-pressed` state is the accessible source of truth, the classes are visual echo — keep them in sync, including the `clear-filter` and initial-selection blocks).

- [ ] **Step 4: Run and watch the tests pass** — `./manage.py test patientapp.tests_a11y`

- [ ] **Step 5: Commit**

```bash
git add templates/patientapp/patient_portal.html patientapp/tests_a11y.py
git commit -m "a11y(portal): filter options as buttons + ARIA state + labelled search [P1,P2,P3]"
```

**Harness probe (Task 23):** tab-walk into the open dropdown reaches every item option (toggle with Enter/Space, state announced via `aria-pressed`); Esc closes and returns focus to the trigger.

### Task 19: P4 + P5 + P6 (+2.4.7 toggle) — portal status region, toggle state, table semantics (4.1.3, 4.1.2, 1.3.1)

**Files:**
- Modify: `templates/patientapp/patient_portal.html`
- Modify: `patientapp/tests_a11y.py`

**Interfaces:**
- Consumes: `PortalA11yBase` (Task 18); the filter Apply/Clear handlers from Task 18.
- Produces: `#plots-status[aria-live="polite"]`; `#toggle-response-history[aria-expanded]`; scoped `th`.

- [ ] **Step 1: Write the failing tests** (append to `patientapp/tests_a11y.py`)

```python
class PortalStatusAndTableTest(PortalA11yBase):
    """P4/P5/P6: HTMX updates announced; toggle state exposed; table scoped."""

    def test_plots_container_has_live_status_region(self):
        content = self._portal_html()
        self.assertIn('id="plots-status"', content)
        self.assertIn('aria-live="polite"', content)
        # the htmx update handler restores focus to the filter button
        self.assertIn('itemFilterButton.focus()', content)

    def test_history_toggle_exposes_expanded_state(self):
        content = self._portal_html()
        self.assertIn('id="toggle-response-history"', content)
        self.assertIn('aria-expanded="false"', content)

    def test_history_table_cells_are_scoped(self):
        content = self._portal_html()
        self.assertIn('scope="col"', content)
        self.assertIn('aria-hidden="true"', content)  # decorative section icons
```

- [ ] **Step 2: Run and watch them fail** — `./manage.py test patientapp.tests_a11y`

- [ ] **Step 3: Implement.**
(a) Status region — before `#plots-container`:

```html
            <div id="plots-status" class="sr-only" aria-live="polite"></div>
```

(b) In the Apply handler, after `htmx.ajax(…)` (the synchronous call that triggers the swap):

```js
            // 4.1.3 + 2.4.3: announce the update and keep focus where the
            // user's attention is (the filter button, which stays on screen).
            const plotsStatus = document.getElementById('plots-status');
            if (plotsStatus) plotsStatus.textContent =
                '{% translate "Response trends updated for the selected items." %}';
            itemFilterButton.focus();
```

(same two lines in the Clear handler, with the "…all items." wording).
(c) Toggle button: add `aria-expanded="false"` and sync in its click handler:

```js
            toggleButton.setAttribute('aria-expanded', String(isHidden));
```

(add `focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2` to its class list for 2.4.7).
(d) Table: add `scope="col"` to each `<th>` and an `sr-only` caption:

```html
                    <table class="min-w-full divide-y divide-gray-200">
                        <caption class="sr-only">{% translate "Your latest questionnaire responses" %}</caption>
```

(e) Decorative section icons (the four inline SVGs inside the h2 headings + the empty-state SVGs): add `aria-hidden="true"` to each (also covers P10's heading-icon noise here; the partials are handled in Task 21).

- [ ] **Step 4: Run and watch the tests pass** — `./manage.py test patientapp.tests_a11y`

- [ ] **Step 5: Commit**

```bash
git add templates/patientapp/patient_portal.html patientapp/tests_a11y.py
git commit -m "a11y(portal): live status for HTMX updates, toggle state, table scope [P4,P5,P6]"
```

**Harness probe (Task 23):** SR-walker applies a filter → hears the announcement, focus stays on the Apply button (not `body`).

### Task 20: P7 — Bokeh plots: accessible names, data alternative, loading state (1.1.1, 4.1.2, 4.1.3)

**Files:**
- Modify: `patientapp/utils.py` (the four `figure()` call sites: L885, L1206, L1442, L1598)
- Modify: `templates/patientapp/partials/patient_portal_plots.html` (plot container)
- Modify: `patientapp/tests_a11y.py`

**Interfaces:**
- Produces: every plot figure carries `aria_label` + `aria_roledescription` (Bokeh ≥ 3.4 `AriaMixin`); containers announce their loading state.

- [ ] **Step 1: Write the failing test** (append)

```python
class PortalPlotA11yTest(A11yBaseTest):
    """P7: 1.1.1/4.1.2 — plots named; loading state announced; data alternative."""

    def test_plot_figure_carries_aria_label(self):
        import inspect
        import patientapp.utils as u
        src = inspect.getsource(u)
        self.assertIn('.aria_label =', src)
        self.assertIn('.aria_roledescription =', src)
        self.assertGreaterEqual(src.count('.aria_label ='), 4, 'all four figure() call sites')

    def test_plot_container_marks_busy_while_loading(self):
        from django.template.loader import get_template
        src = get_template('patientapp/partials/patient_portal_plots.html').source.decode()
        self.assertIn('aria-busy', src)
        self.assertIn('aria-live', src)
        # non-visual data alternative: the latest-value box + response count
        # already exist; assert the plot card also exposes the series name as text
        self.assertIn('plot_data.item.name', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test patientapp.tests_a11y.PortalPlotA11yTest`

- [ ] **Step 3: Implement.**
(a) In `patientapp/utils.py`, at each of the four `figure()` sites, right after the figure is created, set:

```python
    p.aria_label = f'{item_name} scores over time'      # use the item/scale name in context
    p.aria_roledescription = 'line graph'
```

(If the site's variable is a scale/construct rather than an item, use that name — the label must say *what* is being plotted; `aria_roledescription` may be `'graph'` if the figure mixes line+bar.)
(b) In `patient_portal_plots.html`, the plot container becomes a live, busy-marked region:

```html
            <!-- Plot -->
            <div class="plot-container" aria-busy="false" aria-live="polite">
                {{ plot_data.plot_html|safe }}
            </div>
```

and add a tiny script at the end of the partial (or reuse the portal page script) that flips `aria-busy` to `true` while "Queued for loading…" text is present and `false` when the Bokeh div renders — pragmatic version: set `aria-busy="true"` initially and let the portal page's existing plot-dispatch polling clear it; minimum acceptable: initial `aria-busy="true"` + `aria-live="polite"` so the load completion text change is announced.

- [ ] **Step 4: Run and watch it pass** — `./manage.py test patientapp.tests_a11y.PortalPlotA11yTest`

- [ ] **Step 5: Commit**

```bash
git add patientapp/utils.py templates/patientapp/partials/patient_portal_plots.html patientapp/tests_a11y.py
git commit -m "a11y(portal): bokeh aria names + busy/loading live state [P7]"
```

**Known limitation (document in the commit body):** Bokeh plots are still canvas/SVG graphics — the *data alternative* for the full series remains the "Latest Response" box + the portal's response-history table. A full per-item data table is a follow-up (out of scope) unless trend-only data (no latest value) is ever shown.

**Harness probe (Task 23):** SR walker on portal with a real plot hears "{item} scores over time, line graph"; loading state announced.

### Task 21: P8 + P9 + P10 — media card: keyboard enlarge, real dialog, contrast, icon noise (2.1.1, 4.1.2, 1.4.3, 1.1.1)

**Files:**
- Modify: `templates/patientapp/partials/patient_portal_media_card.html`
- Modify: `templates/patientapp/patient_portal.html` (`openImageModal`)
- Modify: `patientapp/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest` (Task 1) — these four tests are template-source assertions, no page data needed.

- [ ] **Step 1: Write the failing tests** (append)

```python
class PortalMediaCardTest(A11yBaseTest):
    """P8/P9/P10: keyboard-enlarge, dialog semantics, contrast, quiet icons."""

    def setUp(self):
        self.user = self.create_patient_user()
        self.client.force_login(self.user)

    @staticmethod
    def _card_src():
        from django.template.loader import get_template
        return get_template('patientapp/partials/patient_portal_media_card.html').source.decode()

    def test_enlarge_is_a_real_button(self):
        import re
        src = self._card_src()
        # image wrapped in a <button> (keyboard + SR), not onclick on <img>
        self.assertIn('<button type="button" class="media-enlarge', src)
        self.assertIsNone(re.search(r'<img[^>]*onclick=', src))

    def test_modal_is_a_dialog_with_close_and_esc(self):
        from django.template.loader import get_template
        src = get_template('patientapp/patient_portal.html').source.decode()
        self.assertIn('role="dialog"', src)
        self.assertIn('aria-modal="true"', src)
        self.assertIn('aria-labelledby=', src)
        self.assertIn('media-modal-close', src)
        self.assertIn("'Escape'", src)

    def test_empty_state_contrast_fixed(self):
        src = self._card_src()
        self.assertNotIn('text-gray-400 italic', src)
        self.assertIn('text-gray-600 italic', src)

    def test_heading_icons_are_aria_hidden(self):
        src = self._card_src()
        self.assertTrue(src.count('aria-hidden="true"') >= 3)  # fas icons
```

- [ ] **Step 2: Run and watch them fail** — `./manage.py test patientapp.tests_a11y.PortalMediaCardTest`

- [ ] **Step 3: Implement.**
(a) Image branch of the card — wrap in a button:

```html
                    <div class="image-display">
                        <button type="button" class="media-enlarge block w-full cursor-pointer focus:outline-none focus:ring-2 focus:ring-blue-500 rounded"
                                aria-label="{% translate 'Enlarge image response' %}"
                                onclick="openImageModal('{{ media_data.most_recent_response.response_media.url }}', '{% translate 'Image Response' %}', '{{ media_data.item.name|escapejs }}')">
                            <img src="{{ media_data.most_recent_response.response_media.url }}"
                                 alt="{% translate 'Image Response' %}"
                                 class="w-full max-h-48 object-contain rounded">
                        </button>
                        <div class="mt-2 text-xs text-gray-500">
                            <i class="fas fa-image mr-1" aria-hidden="true"></i>
                            {% translate 'Image Response' %} • {% translate 'Click to enlarge' %}
                        </div>
                    </div>
```

(b) Replace `openImageModal` in `patient_portal.html` with a real dialog:

```js
    function openImageModal(imageSrc, imageAlt, itemLabel) {
        const prevFocus = document.activeElement;
        const overlay = document.createElement('div');
        overlay.className = 'fixed inset-0 bg-black bg-opacity-75 flex items-center justify-center z-50';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.setAttribute('aria-labelledby', 'media-modal-title');

        const title = document.createElement('h2');
        title.id = 'media-modal-title';
        title.className = 'sr-only';
        title.textContent = (itemLabel || '') + ' — ' + imageAlt;

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.id = 'media-modal-close';
        closeBtn.className = 'absolute top-4 right-4 text-white bg-black/40 rounded-full p-2 focus:outline-none focus:ring-2 focus:ring-white';
        closeBtn.setAttribute('aria-label', '{% translate 'Close enlarged image' %}');
        closeBtn.innerHTML = '<svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>';

        const img = document.createElement('img');
        img.src = imageSrc;
        img.alt = imageAlt;
        img.className = 'max-w-4xl max-h-[85vh] rounded';

        overlay.appendChild(title);
        overlay.appendChild(closeBtn);
        overlay.appendChild(img);
        document.body.appendChild(overlay);
        closeBtn.focus();

        function close() {
          overlay.remove();
          if (prevFocus && prevFocus.focus) prevFocus.focus();
          document.removeEventListener('keydown', onKey);
        }
        function onKey(e) { if (e.key === 'Escape') close(); }
        closeBtn.addEventListener('click', close);
        overlay.addEventListener('click', function (e) { if (e.target === overlay) close(); });
        document.addEventListener('keydown', onKey);
    }
```

(c) `openImageModal` call sites now pass the item name as third argument (the card's `onclick` from (a) already does).
(d) "No media response provided" → `text-gray-600 italic`; add `aria-hidden="true"` to every decorative `fas` `<i>` in the card.

- [ ] **Step 4: Run and watch the tests pass** — `./manage.py test patientapp.tests_a11y.PortalMediaCardTest`

- [ ] **Step 5: Commit**

```bash
git add templates/patientapp/partials/patient_portal_media_card.html templates/patientapp/patient_portal.html patientapp/tests_a11y.py
git commit -m "a11y(portal): keyboard media dialog, contrast, quiet icons [P8,P9,P10]"
```

**Harness probe (Task 23):** keyboard: Tab to the enlarge button → Enter opens a dialog (focus on Close, Esc closes, focus returns); axe: no pointer-only actions.

### Task 22: F1 — MFA tab: drop `role="button"` links, fix Deactivate contrast (4.1.2, 1.4.3)

**Files:**
- Modify: `templates/mfa/index.html`
- Modify: `chaviprom/tests_a11y.py`

**Interfaces:**
- Consumes: `A11yBaseTest`.

- [ ] **Step 1: Write the failing test** (append)

```python
class MfaTabA11yTest(A11yBaseTest):
    """F1: 4.1.2/1.4.3 — MFA actions are links (they navigate) and pass contrast."""

    def test_no_role_button_on_navigating_links(self):
        user = self.create_patient_user()
        self.client.force_login(user)
        resp = self.client.get('/en-gb/account/mfa/')
        content = resp.content.decode()
        self.assertNotIn('role="button"', content)

    def test_deactivate_button_contrast(self):
        from django.template.loader import get_template
        src = get_template('mfa/index.html').source.decode()
        # white-on-yellow-600 is 2.85:1; use dark text on the same fill
        self.assertIn('text-gray-900', src)
```

- [ ] **Step 2: Run it and watch it fail** — `./manage.py test chaviprom.tests_a11y.MfaTabA11yTest`

- [ ] **Step 3: Implement.**
(a) Remove `role="button"` from all seven `<a>` elements (they navigate — keep them links; the button-like styling already signals affordance).
(b) "Deactivate": `text-white bg-yellow-600 hover:bg-yellow-700` → `text-gray-900 bg-yellow-600 hover:bg-yellow-700` (dark-on-yellow ≥ 4.5:1; the yellow focus ring stays).

- [ ] **Step 4: Run and watch it pass** — `./manage.py test chaviprom.tests_a11y.MfaTabA11yTest`

- [ ] **Step 5: Commit**

```bash
git add templates/mfa/index.html chaviprom/tests_a11y.py
git commit -m "a11y(profile/mfa): links stay links, Deactivate contrast [F1]"
```

### Task 23: Verification — full harness re-run + audit addendum

**Files:**
- Create: `docs/superpowers/plans/2026-12-13-patient-a11y-verification-results.md` (the addendum)
- Test: no unit tests — this task *is* the verification gate.

**Interfaces:**
- Consumes: everything from Tasks 1–22; the harnesses from `templates/AUDIT-ACCESSIBILITY.md` (`/tmp/a11y-audit/audit.js`, `phase3/extend.js`, `phase3/pa11y-run.js`, `phase3/sr-journey.js`; reinstall/restart per its notes — dev server on `127.0.0.1:8001`, accounts `a11y_patient`/`a11y_staff`).

- [x] **Step 1: Run the unit suites**

Run: `./manage.py test chaviprom.tests_a11y chaviprom.tests promapp.tests_a11y patientapp.tests_a11y patientapp.tests`
Expected: all PASS. (Any failure means a Task 1–22 regression — fix before continuing.)

- [x] **Step 2: axe + pa11y on the five pages**

Start the dev server; run the Phase-2 axe harness and `phase3/pa11y-run.js` limited to: `/en-gb/account/login/`, `/en-gb/promapp/my-questionnaires/`, the response page of `a11y_patient` (Likert+Media + Date/Time questionnaires), `/en-gb/patientapp/my-portal/`, `/en-gb/account/profile/`.
Pass bar: **0 critical/serious** axe violations; specifically 0 of `html-has-lang`, `select-name`, `button-name`, `aria-required-parent`, `label`, `scrollable-region-focusable`; contrast failures ≤ 0 on the five pages.

- [x] **Step 3: reflow + zoom emulation**

Run `phase3/extend.js` (320 px + 200 %). Pass bar: response page `scrollWidth ≤ 320`; all five pages pass both.

- [x] **Step 4: SR-walker journeys**

Run `phase3/sr-journey.js` journeys:
1. Login wrong password → focus lands on the error summary.
2. Answer a Likert option by keyboard → focus lands on the next question's h2; Tab through options shows rings.
3. Portal: Tab into the open item filter → options reachable, toggle announces `aria-pressed`; Apply → announcement + focus on the filter button.
4. Media card: Enter on enlarge → dialog (focus on Close; Esc restores).
5. My Questionnaires: arrow keys switch tabs; panels announced.

- [x] **Step 5: Write the verification addendum**

Create `docs/superpowers/plans/2026-12-13-patient-a11y-verification-results.md` with: date, tool versions, per-page results table (violation counts before → after, from this plan's Part 1 register), the journey outcomes, and any residual notes (e.g. AAA items deliberately not addressed: 1.3.6, 2.4.8, 2.4.12/13, 2.5.5/6, 3.1.3–3.1.6, 3.3.5/6 — justified by the audit). Reference it from the plan's front matter on commit.

- [x] **Step 6: Commit**

```bash
git add docs/superpowers/plans/2026-12-13-patient-a11y-verification-results.md
git commit -m "a11y(verify): harness re-run results for patient pages"
```

---

## 5. Out of scope (explicitly)

- **Addressing the gaps is out of scope for the audit session** — this plan is the vehicle for a future remediation session (per the audit brief).
- Staff-only pages (prom-review, schedule-calendar, redcap wizard, patient management) — covered by the prior site-wide audit's plan; several share root causes (Bokeh `figure()` in `patientapp/utils.py` is shared — Task 20's fix lands there and automatically benefits staff pages).
- AAA criteria except where a task notes them cheaply (none taken).
- Asset-level content work: captioning patient/staff-uploaded media (1.2.2 content-policy decision), question-text simplification (3.1.5).
- The `window.confirm`/`alert()` patterns: acceptable (native, focusable); replacing with styled dialogs is a UX enhancement, not a conformance requirement.

## 6. Self-review (against the spec checklist)

1. **Spec coverage:** every NC/P row in Parts 1–2 maps to a task: G1→T1, G2→T2, G3→T3, G4→T4, G5→T7, L1/L5→T5, L2→T6, L3→T7, L4→T8, Q1→T9, Q2→T10, R1/R2/R14→T11, R7/R8→T12, R3→T13, R4/R12/R13→T14, R5/R6→T15, R10→T16, R9→T17, P1/P2/P3→T18, P4/P5/P6→T19, P7→T20, P8/P9/P10→T21, F1→T22, verification→T23. P-marked items with no task (2.5.8 "View all" link, 2.4.9 schedule "Answer" text, 1.4.11 border notes, 1.2.2 video captions) are intentionally untasked with reasons given in the audit rows (low risk / asset-level / acceptable).
2. **Placeholder scan:** no TBD/TODO; every code step shows the exact code; the two test-contract simplifications (Task 18 search-input regex; Task 19 focus-restore substring) are written out, not described.
3. **Type consistency:** `A11yBaseTest`/`RESPONSE_PERMS` (T1) used by all later tests; `#question-heading-{{ qi.question_number }}` (T11) consumed by T13; `showQuestion(index, moveFocus)` (T11) extended by T15; `openImageModal(src, alt, label)` (T21) matches its call site; `.is-selected` contract (T12) self-contained. Heading-tag change h3→h2 (T15) is sequenced after T11's id addition and T13's `aria-labelledby` uses the id, not the tag — order T11 → T13 → T15 is safe, but the plan executes T11→T12→T13→T14→T15, so re-run `LikertFocusTest` after T15 (already Step 4 of T15).
