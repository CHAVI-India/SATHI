# WCAG 2.2 Audit — Shared Instructions (read fully before starting)

You are auditing **patient-facing** HTML templates of the SATHI/ChaviProm Django app for
WCAG 2.2 conformance. This is a **page-by-page** audit. Be comprehensive: check the ENTIRE
checklist, not just the "obvious" items.

## Repo
- Working dir: `/mnt/share/chavi-prom`
- Stack: Django + django-cotton (cotton components in `templates/cotton/`), Tailwind CSS v4
  (compiled `static/src/output.css`), HTMX, Bokeh, FullCalendar v6, allauth.
- Templates live in `templates/`.

## The standard — READ IT
- `docs/WCAG_2.2_Accessibility_Checklist.md` — the full checklist (4 principles, all
  success criteria, levels A/AA/AAA). This is the source of truth for which criteria exist.
- Conformance target is **Level A + AA**. For **AAA** criteria, note them but mark
  "AAA — not required for conformance" unless the fix is trivial. You MUST still list every
  AAA SC so the whole checklist is accounted for.

## Prior audit (context, NOT gospel — verify against CURRENT code)
- `templates/AUDIT-ACCESSIBILITY.md` — a previous audit. Some of its findings have ALREADY
  been fixed (e.g. `peer-focus-visible` rings on Likert options, `aria-labelledby` on
  Text/Number inputs, focusable `role="alert"` message banners, WAI-ARIA tabs on
  my_questionnaire_list, skip link in base.html). Others may still be open. Your job is to
  report the **current** state: re-verify each relevant finding, and mark what is now
  Compliant vs still Non-compliant. Do NOT just copy the old report.

## Rendered HTML (ground truth for dynamic/conditional markup)
A dev server is running at `http://127.0.0.1:8002`. A patient session cookie is saved in
`/tmp/a11y-c.txt`. You can fetch rendered pages to see the actual DOM (including conditional
branches, HTMX-swapped content, empty states):
```
curl -s -b /tmp/a11y-c.txt "http://127.0.0.1:8002/en-gb/promapp/my-questionnaires/"
```
All URLs are under the `/en-gb/` i18n prefix. If a page 404s, the test account may lack
permissions or data — note it and audit from the template instead. Prefer template source
for the authoritative check; use rendered HTML to confirm what actually appears (e.g. which
response-type branches are present, empty-state text, generated ARIA).

## How to audit each page
For EACH page (template) you are assigned:
1. Identify the page's purpose, primary user (patient vs HCP/staff), and main interactions.
2. Go through the FULL WCAG 2.2 checklist. For every Success Criterion, record a verdict:
   - **C** = Compliant, **P** = Partially compliant, **F** = Non-compliant, **NA** = Not
     applicable (say why).
   - For A/AA criteria that are F or P: give concrete **evidence** (template path + line
     number or snippet) and a **specific corrective action**.
   - You do NOT need a full line-by-line table for NA/compliant trivial items, but you MUST
     demonstrate you considered each SC (a one-line "checked, compliant/NA" is enough for
     passes).
3. Pay special attention to these (common problem areas in this app — verify each):
   - Accessible names: unlabeled `<select>`, icon-only buttons, inputs with only placeholder.
   - `lang` attribute; per-part language changes (3.1.2).
   - Color contrast (1.4.3/1.4.6/1.4.11): scan Tailwind color classes (gray-400/300 on white,
     red-500/orange-500, white-on-green, etc.) against their background.
   - Focus visibility (2.4.7): Tailwind `focus:outline-none` WITHOUT a ring replacement.
   - Form errors (3.3.1/3.3.3/4.1.3): association via aria-invalid/aria-describedby,
     live regions, focus movement.
   - Keyboard (2.1.1): divs/onclick with no keyboard equivalent; hover-only menus.
   - Live regions (4.1.3): HTMX/auto-updating content, toasts, progress.
   - Headings (1.3.1/2.4.6/2.4.10): order, hierarchy, meaningful.
   - Tables: `<th scope>`, caption.
   - Reflow (1.4.10) / resize (1.4.4): fixed widths, `w-[Npx]`, non-wrapping rows.
   - Target size (2.5.8): small hit areas on links/buttons.
   - Timing (2.2.1): auto-dismiss toasts, countdowns.
   - Drag/pointer (2.5.1/2.5.7): drag-and-drop without alternative.
   - Status messages (4.1.3), name/role/value (4.1.2), ARIA correctness.

## Output — WRITE A FILE
Write your findings to the output file path given in your task (under
`tmp/a11y-report/`). Structure it as:

```
# <Area title> — WCAG 2.2 page-by-page audit
## Page: <name> — `templates/...` (URL: ...)
Purpose: ...  Primary user: ...
### Findings (Non-compliant / Partial)   <- these first, most important
- [F] <SC> <level> — <issue>
  - Evidence: `file:line` ...
  - Fix: ...
- [P] ...
### Compliant / Not-applicable summary
- 1.1.1 (A): C — ...   (one-liners)
- 2.5.5 (AAA): NA — AAA, not required; ...
```
End each page with a **count line**: e.g. "Page X: 5 non-compliant (A:3, AA:2), 2 partial,
N/A: 20".

Be specific and actionable. Every Non-compliant item needs a fix. Do not pad; do not invent
issues — every finding needs evidence in the current code or rendered DOM.
