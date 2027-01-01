# Fix-Agent Instructions (read fully before starting)

You are fixing WCAG 2.2 issues in the SATHI/ChaviProm Django app (working dir
`/mnt/share/chavi-prom`). The full audit report is `docs/WCAG_2.2_Patient_Pages_Audit.md`.
Your assigned fixes are listed in `tmp/a11y-fixes/TRACKER.md` under your owner name.

## Rules
1. **Only edit the files assigned to you.** Do NOT touch other files (other agents own them
   and are working in parallel — avoid all write conflicts).
2. **Keep changes minimal and surgical.** Match the existing code style (Tailwind v4 classes,
   django i18n `{% translate %}` tags, the existing JS patterns in each template).
3. **Every user-visible string must stay translatable** — wrap new strings in
   `{% translate %}` / `{% blocktranslate %}`.
4. **Do not commit.** Leave the changes in the working tree.
5. When your fixes are done and verified, update `tmp/a11y-fixes/TRACKER.md`:
   - set your rows' status to `DONE` (use the `edit` tool, matching the unique `| FIX-XX |`
     line — change only the status cell),
   - append one line per fix to the "Completion log" section:
     `[<UTC time>] FIX-XX DONE <one-line evidence: file, what changed, how verified>`.

## Verification (mandatory for every fix you make)
- Static: re-read the edited region; run `git diff` on your files to sanity-check.
- Runtime where applicable: a dev server runs at `http://127.0.0.1:8002` (templates are
  picked up live — no restart needed). Patient session cookie: `/tmp/a11y-c.txt`.
  Staff/HCP pages: log in as `a11y_staff` / `A11yStaff!2026` at
  `/en-gb/account/login/`.
- axe: `node_modules` with axe-core + playwright are in `/tmp/a11y-audit2` — you can run
  targeted axe checks, e.g.:
  ```
  cd /tmp/a11y-audit2 && node -e "require('./probe.js')"  # or write your own small probe
  ```
  (write a small probe script if needed; keep it in /tmp, not the repo).
- Report the actual evidence (axe output, rendered HTML snippet, computed contrast) in the
  tracker log line. If a fix cannot be fully verified at runtime (e.g. needs data that
  doesn't exist), say exactly what you verified statically and why.

## Quality bar
- Fix the root cause, not the symptom. If the report's suggested fix is wrong or incomplete,
  do the right thing and note the deviation in the tracker log.
- Do not break existing working a11y (e.g. don't remove working aria attributes while adding
  others).
