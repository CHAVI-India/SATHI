# Questionnaire Draft (Partially-Filled) Responses — Implementation Plan (v3: state field on QuestionnaireSubmission)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a patient's in-progress questionnaire answers (including recorded audio/video) be saved after each question, resumable from any device, by storing them sequentially in the EXISTING `QuestionnaireSubmission` / `QuestionnaireItemResponse` models under a `submission_state` of `in_progress`; scores are computed only when the state transitions to `final`.

**Architecture:** `QuestionnaireSubmission` gains `submission_state` (`in_progress` → `final`) and `current_question` (resume position); `submission_date` is only set at finalization. The patient's per-question autosave upserts `QuestionnaireItemResponse` rows into the in-progress submission. Final submit finalizes that submission (state flip + `submission_date` + missing-None-rows + score calculation) or creates a fresh final one when no draft exists. Every production read-site reads finals only, through a single named helper `QuestionnaireSubmission.final_submissions()`; drafts remain fully visible via the default manager (admin, shell, raw queries). Abandoned in-progress attempts are KEPT by design (valuable data) — there is no prune job.

**Tech Stack:** Django 6.1 (existing project), PostgreSQL (partial unique constraint), vanilla JS in `templates/promapp/questionnaire_response.html`, existing `QuestionnaireResponseForm` for validation, existing default file storage.

**Spec:** design agreed in conversation (2026-07-22, v3): state field on `QuestionnaireSubmission`; sequential responses in `QuestionnaireItemResponse`; scores on state→final; `submission_date` only at final; staff submissions created directly as `final` and never touch patient drafts; abandoned drafts retained, not pruned; drafts stay visible everywhere through the FK; media stored on the existing `response_media` field (no separate draft storage, no copy-on-adopt).

## Global Constraints

- **State machine:** `in_progress` → `final` is the only transition; `final` is terminal. Patient autosaves only ever touch the `in_progress` row; patient/staff final submits only ever create or finalize rows ending in `final`.
- **Finals-only production reads:** every consumer of `QuestionnaireSubmission` in production data flows MUST read via `QuestionnaireSubmission.final_submissions()` (or an equivalent explicit `submission_state='final'` filter): interval gating, list/schedule states, global calendar, statistics/plots, dashboard counts, CSV export, REDCap export tasks, prom_review/plots. Drafts remain visible via `QuestionnaireSubmission.objects` (admin/shell/auditing) — the filter is per read-site, never a hidden default manager.
- **Scoring guard:** `trigger_score_calculation_on_response` returns early unless `submission.submission_state == 'final'`; finalization calls `calculate_scores_for_submission()` exactly once (idempotency guard: skip when construct scores already exist).
- **Date semantics:** `submission_date` is NULL while `in_progress`, set exactly once at finalization (patient: `timezone.now()`; staff: the form's chosen date). Draft start time = `created_date`; "last saved" = `modified_date` (the autosave endpoint refreshes it each save).
- **One in-progress per PatientQuestionnaire:** enforced by a partial unique constraint (`state='in_progress'`). It never blocks future answering: at most ONE in-progress row exists at a time; the next attempt starts after the current one is finalized or discarded. A late in-flight autosave after finalization is rejected via the `attempt_id` sent by the client (409 `stale`) and the interval check (finals only).
- **The patient can always start over:** a stale/abandoned in-progress draft can be discarded by the patient ("Start over" on the resume banner) — the only patient-side deletion path; it deletes the row + its media files and never touches finals. The interval gate counts finals only, so a draft never delays `can_answer`.
- **Resume UX:** opening a partially filled questionnaire lands directly on the **last answered question** (all earlier answered questions are skipped — the patient does not have to click through old answers); existing prev/next/back navigation is unchanged and the patient can walk back to edit earlier answers. Autosave is **always visible**: a persistent "Your answers are saved automatically" indicator near the progress bar shows "Saving…" then "Auto-saved HH:MM" on each save — in addition to the explicit "Save & Continue" button.
- **Media:** stored on the existing `QuestionnaireItemResponse.response_media` (existing `upload_to='questionnaire_responses/'`). Replacing a recording explicitly deletes the old file first (Django does not delete files on field replacement — long-standing gotcha). Explicit patient deletion of a recording deletes file + row. **Abandoned in-progress data is retained** (rows and files) — no prune command, no admin delete action.
- **Staff path:** `StaffQuestionnaireResponseView` creates submissions with `submission_state=FINAL` + its chosen `submission_date`; it never reads, finalizes or deletes in-progress rows. Staff will never *see* a patient's draft in flows; the draft coexists as a sibling row.
- **Finalization is triggered ONLY by the final save/submit button click** — exactly two code paths ever write `submission_state=FINAL`: `QuestionnaireResponseView.post` (patient's "Submit Responses" button) and `StaffQuestionnaireResponseView.post` (staff submit button). The autosave endpoint, signals, cron/tasks and admin can NEVER transition state (admin shows `submission_state` read-only). Enforced by the Task 2 grep gate.
- **"Answer/Resume never starts a new submission":** when the patient already has an in-progress submission for a `PatientQuestionnaire`, clicking Answer/Resume on the list page opens the SAME questionnaire URL, GET prefills from the in-progress row, and the final POST finalizes that row — no second row is ever created for the same attempt (partial unique constraint + finalize-or-create in Task 4). The list page shows the in-progress state explicitly so the user sees they are resuming, not restarting (Task 6).
- **Value format unchanged:** `response_value` continues to use `serialize_response_value()` (`promapp/forms.py:544`).
- **All changes live in `promapp`/`patientapp` where the models/views already are**; i18n: user-facing strings via `{% translate %}`/gettext.
- **Known pre-existing quirk (OUT OF SCOPE):** unanswered Range sliders submit the `min` value (browsers always report a value for `input[type=range]`) — do not "fix" inside this feature.

## File Structure

| File | Change | Responsibility |
|---|---|---|
| `promapp/models.py` | modify | `SubmissionStateChoices`; `QuestionnaireSubmission.submission_state`/`current_question`, nullable `submission_date`, constraints, `final_submissions()` classmethod; state guard in `trigger_score_calculation_on_response` |
| `promapp/migrations/00XX_*.py` | create | schema change + data migration (existing rows → `final`) + constraints |
| `promapp/admin.py` | modify | show `submission_state` (list_display + list_filter), no delete action on submissions with media unless the site already has one (keep existing behaviour) |
| `promapp/urls.py` | modify | `questionnaire/<uuid:pk>/draft/` → `save_questionnaire_draft` |
| `promapp/views.py` | modify | `check_questionnaire_interval()` module fn (finals only); new `save_questionnaire_draft`; `QuestionnaireResponseView.get_context_data` (prefill + resume + attempt_id) and `.post` (finalize-or-create, upsert rows, scores); `MyQuestionnaireListView.get_context_data` (`pq.in_progress`); ALL other submission read-sites → `final_submissions()` (Task 2 audit) |
| `patientapp/views.py` | modify | submission read-sites (prom_review/plots) → `final_submissions()` |
| `patientapp/tasks.py` | modify | REDCap/export base queries + response reads → `final_submissions()` |
| `templates/promapp/questionnaire_response.html` | modify | server-side prefill (incl. media preview), `{% json_script %}` draft blob, "Save & Continue" button, status indicator, JS seed/rule-checked resume/multipart autosave with `attempt_id`, date-time box restore |
| `templates/promapp/my_questionnaire_list.html` | modify | "In progress — resume" badge |
| `promapp/tests/test_questionnaire_drafts.py` | create | all new tests (patterns from `promapp/tests/test_temporal_responses.py`) |

---

### Task 1: Model changes — state, resume position, date semantics, scoring guard

**Files:**
- Modify: `promapp/models.py` (`QuestionnaireSubmission` at ~line 964; signal at ~line 1217)
- Modify: `promapp/views.py` (`StaffQuestionnaireResponseView.post` submission create at ~line 5228)
- Create: `promapp/migrations/00XX_submissionstate.py`
- Modify: `promapp/admin.py`
- Test: `promapp/tests/test_questionnaire_drafts.py` (create; shared helpers reused by later tasks)

**Interfaces:**
- Consumes: nothing new.
- Produces: `SubmissionStateChoices` (module-level, `IN_PROGRESS='in_progress'`, `FINAL='final'`); `QuestionnaireSubmission.submission_state` (default `in_progress`), `.current_question` (nullable FK → `QuestionnaireItem`, `related_name='+'`), nullable `submission_date`; `QuestionnaireSubmission.final_submissions()` classmethod returning finals-only queryset; partial unique constraint on `(patient_questionnaire)` where `state='in_progress'`; check constraint `final ⇒ submission_date NOT NULL`. Later tasks rely on ALL of these names.

- [x] **Step 1: Write the failing tests**

Create `promapp/tests/test_questionnaire_drafts.py` starting with these shared helpers (every later task imports from here):

```python
"""
Tests for partially-filled questionnaire responses (drafts, v3 design:
submission_state on QuestionnaireSubmission).

Implements the test surface of docs/QUESTIONNAIRE_DRAFT_RESPONSES_PLAN.md (v3).
"""
import json
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from promapp.models import (
    Item,
    PatientQuestionnaire,
    Questionnaire,
    QuestionnaireItem,
    ResponseTypeChoices,
    SubmissionStateChoices,
)
from patientapp.models import Institution, Patient

# A dummy 32-byte key so secured_fields (encrypted patient fields) work in tests.
TEST_ENCRYPTION_KEY = 'MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY='

PATIENT_PERMS = [
    'view_patientquestionnaire',
    'add_questionnaireitemresponse',
    'add_questionnairesubmission',
]

VIDEO_EXT = ('.mp4', '.mov', '.avi', '.mkv', '.webm', '.m4v', '.wmv', '.flv')


def make_patient(institution, tag, grant_perms=False):
    user = get_user_model().objects.create_user(
        username=f'user_{tag}', email=f'{tag}@example.com', password='pw'
    )
    if grant_perms:
        perms = Permission.objects.filter(
            codename__in=[p.split('.', 1)[1] for p in PATIENT_PERMS],
            content_type__app_label='promapp',
        )
        user.user_permissions.add(*perms)
    return Patient.objects.create(
        institution=institution, user=user, name=f'Test {tag}',
        patient_id=f'PID-{tag}', age=42, gender='Male',
    )


def make_staff(institution, tag):
    """A user WITHOUT a patient profile (exercises the endpoint's guard)."""
    return get_user_model().objects.create_user(
        username=f'staff_{tag}', email=f'staff_{tag}@example.com', password='pw'
    )


def make_questionnaire(tag, answer_interval=0):
    return Questionnaire.objects.create(
        name=f'{tag} Q', questionnaire_answer_interval=answer_interval,
        questionnaire_order=1,
    )


def make_item(q, number, name, response_type=ResponseTypeChoices.TEXT):
    item = Item.objects.create(name=name, response_type=response_type,
                               item_number=number)
    return QuestionnaireItem.objects.create(
        questionnaire=q, item=item, question_number=number
    )


def make_media_file(name='take.mp4', content=b'fake-video-bytes'):
    return SimpleUploadedFile(name, content, content_type='video/mp4')
```

Note: `Questionnaire` is a parler `TranslatableModel` — existing tests call `Questionnaire.objects.create(name='Temporal Q')` (`promapp/tests/test_temporal_responses.py:214`), keep that style. Verify `Item`/`QuestionnaireItem` fields against `promapp/models.py` before first run.

Then the model tests:

```python
@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class SubmissionStateModelTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'state')
        self.q = make_questionnaire('State')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )
        from promapp.models import QuestionnaireSubmission
        self.QS = QuestionnaireSubmission

    def test_existing_style_final_submission_defaults_and_explicit_states(self):
        sub = self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-01 10:00:00',
        )
        self.assertEqual(sub.submission_state, 'final')
        self.assertIsNotNone(sub.submission_date)

    def test_final_without_date_rejected(self):
        with self.assertRaises(Exception):  # IntegrityError (check constraint)
            self.QS.objects.create(
                patient=self.patient, patient_questionnaire=self.pq,
                submission_state=SubmissionStateChoices.FINAL,
            )

    def test_in_progress_allows_null_date(self):
        sub = self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq)
        self.assertEqual(sub.submission_state, 'in_progress')
        self.assertIsNone(sub.submission_date)

    def test_one_in_progress_per_patient_questionnaire(self):
        self.QS.objects.create(patient=self.patient,
                               patient_questionnaire=self.pq)
        with self.assertRaises(Exception):  # IntegrityError (partial unique)
            self.QS.objects.create(patient=self.patient,
                                   patient_questionnaire=self.pq)
        # but a final row may coexist with the in-progress row
        self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-01 10:00:00')

    def test_final_submissions_helper_excludes_in_progress(self):
        draft = self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq)
        final = self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-01 10:00:00')
        ids = set(self.QS.final_submissions().values_list('id', flat=True))
        self.assertEqual(ids, {final.id})
        # default manager still sees both (visibility requirement)
        self.assertEqual(self.QS.objects.count(), 2)


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class ScoringStateGuardTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'score')
        self.q = make_questionnaire('Score')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )
        self.qi = make_item(self.q, 1, 'Q1', ResponseTypeChoices.NUMBER)

    def _submission(self, state):
        from promapp.models import QuestionnaireSubmission
        kwargs = dict(patient=self.patient, patient_questionnaire=self.pq)
        if state == SubmissionStateChoices.FINAL:
            kwargs.update(submission_state=state,
                          submission_date='2026-07-01 10:00:00')
        return QuestionnaireSubmission.objects.create(**kwargs)

    def test_in_progress_reaching_item_count_does_not_score(self):
        from promapp.models import (QuestionnaireItemResponse,
                                    QuestionnaireConstructScore)
        sub = self._submission(SubmissionStateChoices.IN_PROGRESS)
        QuestionnaireItemResponse.objects.create(
            questionnaire_submission=sub, questionnaire_item=self.qi,
            response_value='3')
        self.assertFalse(
            QuestionnaireConstructScore.objects.filter(
                questionnaire_submission=sub).exists())

    def test_final_reaching_item_count_scores(self):
        # Build a construct scale around the item so a score has somewhere to go
        from promapp.models import (ConstructScale, Item,
                                    QuestionnaireItemResponse,
                                    QuestionnaireConstructScore)
        construct = ConstructScale.objects.create(construct_name='C1')
        self.qi.item.construct_scale.add(construct)
        sub = self._submission(SubmissionStateChoices.FINAL)
        QuestionnaireItemResponse.objects.create(
            questionnaire_submission=sub, questionnaire_item=self.qi,
            response_value='3')
        # (count == item count => signal fires; guard passes because final)
        self.assertTrue(
            QuestionnaireConstructScore.objects.filter(
                questionnaire_submission=sub).exists())
```

(If the `ConstructScale` creation signature differs in this codebase, mirror an existing test's usage — the assertion, not the fixture, is the point. If the score needs a construct equation to compute, add the minimum required fields; otherwise assert the signal path was taken via the logger or a row.)

- [x] **Step 2: Run the tests to verify they fail**

Run: `cd /mnt/share/chavi-prom && venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2`
Expected: FAIL — `ImportError: cannot import name 'SubmissionStateChoices'`.

- [x] **Step 3: Model changes**

In `promapp/models.py`, near `ResponseTypeChoices` (~line 524) add:

```python
class SubmissionStateChoices(models.TextChoices):
    IN_PROGRESS = 'in_progress', 'In progress (draft)'
    FINAL = 'final', 'Final'
```

In `QuestionnaireSubmission` (~line 964):

```python
    submission_state = models.CharField(
        max_length=20, choices=SubmissionStateChoices.choices,
        default=SubmissionStateChoices.IN_PROGRESS, db_index=True,
        help_text="in_progress while the patient is still answering (draft); "
                  "final once submitted. Production data flows read finals only "
                  "via final_submissions().")
    current_question = models.ForeignKey(
        'QuestionnaireItem', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+',
        help_text="Resume position while in_progress (item the patient was on last); cleared on finalization")
    submission_date = models.DateTimeField(
        null=True, blank=True,
        help_text="The date and time the submission was finalized. NULL while in_progress.")
```

(replacing the existing `submission_date = models.DateTimeField(..., default=timezone.now)` line) and at the end of the class body add:

```python
    @classmethod
    def final_submissions(cls):
        """FINAL submissions only - the sole source for production data flows
        (interval gating, lists, statistics, CSV/REDCap export, plots, scoring).
        In-progress (draft) rows stay visible via the default manager for
        auditing, admin and the patient's own draft flows."""
        return cls.objects.filter(
            submission_state=SubmissionStateChoices.FINAL)
```

Extend `Meta.constraints` on `QuestionnaireSubmission`:

```python
        constraints = [
            models.CheckConstraint(
                condition=(~models.Q(submission_state=SubmissionStateChoices.FINAL)
                           | models.Q(submission_date__isnull=False)),
                name='final_submission_requires_date'),
            models.UniqueConstraint(
                fields=['patient_questionnaire'],
                condition=models.Q(submission_state=SubmissionStateChoices.IN_PROGRESS),
                name='one_in_progress_per_patient_questionnaire'),
        ]
```

(`QuestionnaireItem` is defined BEFORE `QuestionnaireSubmission` in this file — confirm; if not, use the string reference `'promapp.QuestionnaireItem'`.)

In the signal `trigger_score_calculation_on_response` (~line 1217), insert right after the `if not created: return` block:

```python
    # Drafts (in_progress submissions) must never trigger scoring; only the
    # transition to final does (see QuestionnaireResponseView.post).
    if submission.submission_state != SubmissionStateChoices.FINAL:
        return
```

- [x] **Step 4: Staff view creates final submissions explicitly**

In `StaffQuestionnaireResponseView.post` (~line 5228):

```python
                    submission = QuestionnaireSubmission.objects.create(
                        patient=patient,
                        patient_questionnaire=patient_questionnaire,
                        user_submitting_questionnaire=request.user,
                        submission_date=submission_date,
                        submission_state=SubmissionStateChoices.FINAL,
                    )
```

(Staff flow is untouched otherwise: it never reads or writes in-progress rows.)

- [x] **Step 5: Migration**

```bash
venv/bin/python manage.py makemigrations promapp
```

Then edit the generated migration: it must (a) add `submission_state` with default `'in_progress'`, (b) add a **data migration step** setting all pre-existing rows to `final` (they are historical submissions), (c) make `submission_date` nullable WITHOUT dropping existing values, (d) add `current_question` + both constraints. Simplest: two migrations — `00XX_submission_state_fields.py` (schema, with the new default) followed by `00XX_backfill_final_state.py`:

```python
from django.db import migrations


def backfill_state(apps, schema_editor):
    QS = apps.get_model('promapp', 'QuestionnaireSubmission')
    QS.objects.all().update(submission_state='final')


class Migration(migrations.Migration):
    dependencies = [
        ('promapp', '00XX_submission_state_fields'),
    ]
    operations = [
        migrations.RunPython(backfill_state, migrations.RunPython.noop),
    ]
```

Then `venv/bin/python manage.py migrate`.

- [x] **Step 6: Admin visibility + state lock**

In `promapp/admin.py` on the existing `QuestionnaireSubmission` admin: add `'submission_state'` to `list_display` and to `list_filter`, and to `readonly_fields` (if `fields`/`readonly_fields` are declared) so the admin CANNOT change a submission's state — finalization is triggered only by the patient/staff submit buttons (Global Constraint). Drafts remain first-class visible rows (agreed design) — no delete actions added.

- [x] **Step 7: Run tests, commit**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2` → all PASS.
Then a quick regression: `venv/bin/python manage.py test promapp.tests.test_temporal_responses promapp.tests.test_legacy_time_responses` (existing final-submit behaviour must not change).

```bash
git add promapp/models.py promapp/migrations/ promapp/admin.py promapp/views.py promapp/tests/test_questionnaire_drafts.py
git commit -m "feat(drafts): submission_state on QuestionnaireSubmission (in_progress -> final) with finals-only helper"
```

### Task 2: Finals-only read-site audit + shared interval check

**Files:**
- Modify: `promapp/views.py` (all submission read-sites listed below + extract `check_questionnaire_interval()`)
- Modify: `patientapp/views.py` (prom_review/plots/portal/REDCap read-sites)
- Modify: `patientapp/tasks.py` (REDCap/export base queries + response reads)
- Test: `promapp/tests/test_questionnaire_drafts.py` (append class)

**Interfaces:**
- Consumes: Task 1 (`final_submissions()`, `submission_state`).
- Produces: module-level `check_questionnaire_interval(patient_questionnaire) -> (can_answer, next_available)` in `promapp/views.py` (finals-only; the existing `QuestionnaireResponseView.check_interval` delegates to it). Tasks 3–4 call it. Every read-site below behaves as if in-progress rows do not exist. Rationale beyond "drafts look like answers": in-progress rows have `submission_date=NULL`, and consumers like `calculate_time_interval_value()` (`patientapp/utils.py:143`) return 0 for a NULL date — silently miscounting instead of crashing, and `order_by('-submission_date')` sorts NULLs unpredictably. Finals-only removes both failure modes.

## Complete audit (verified against codebase, 2026-07-22)

Line numbers are pre-edit; re-verify by grepping each file before editing. Rule: every `QuestionnaireSubmission.objects.filter/count/values_list` read used by a production data flow becomes `QuestionnaireSubmission.final_submissions().filter/...`; every `QuestionnaireItemResponse.objects` read that is NOT already constrained to a finals-only parent submission gets `questionnaire_submission__submission_state='final'`.

**`promapp/views.py` (StatisticsView + others):**
| Line | Function | Fix |
|---|---|---|
| 1641 | `QuestionnaireResponseView.check_interval` | via new `check_questionnaire_interval()` (finals-only) |
| 2133, 2167 | `MyQuestionnaireListView.get_context_data` (`last_submission`, `all_submissions` schedule-completed) | finals |
| 2263 | `global_schedule_calendar` (`all_submissions`) | finals |
| 2381 | `StatisticsView.get_context_data` (`submissions`; note the `submission_date__date__gte/lte` filters) | finals |
| 2439 | `StatisticsView` — `answered_counts_by_sub` (global aggregation over ALL response rows, keyed by submission id) | add `questionnaire_submission__submission_state='final'` |
| 2618, 2625 | `StatisticsView` — per-item answered counts over `submission_ids` | add explicit state filter (defense in depth; ids already come from the finals queryset) |
| 3011, 3078, 3107, 3129, 3158, 3210 | `StatisticsView` detail/plot blocks (`questionnaires_with_submissions`, `submission_count`, `patient_ids`) | finals |
| 3280 (+3309) | `export_questionnaire_responses` (CSV export: `submissions_query`; `item_responses` per submission) | finals on `submissions_query` (3309 inherits; add explicit state filter too) |
| 5078 | `get_questionnaire_submission_count` (dashboard) | finals |

**`patientapp/views.py`:**
| Line | Function | Fix |
|---|---|---|
| 164 | `prom_review` — `submission_count_base_query` (drives `prom_review.html` AND the print preview via `prom_review_print`) | finals |
| 195 | `prom_review` — `submissions` (latest-per-questionnaire) | finals |
| 266 | `prom_review` — `item_responses` (via `latest_submissions` — inherits) | explicit state filter too |
| 328 | `prom_review` — `all_previous_responses` (direct patient filter) | add state filter |
| 1076 | `prom_review_construct_plot` — base query | finals |
| 1301 | `prom_review_composite_plot` — base query | finals |
| 1443 | `prom_review_item_plot` — base query | finals |
| 1485 | `prom_review_item_plot` — `item_responses` (direct patient filter) | add state filter |
| 1687 | `patient_portal` — `submissions` (ordered by `-submission_date`) | finals |
| 1719 | `patient_portal` — `last_submission` + `can_answer`/next-available per PQ | finals |
| 1745 | `patient_portal` — `item_responses` (direct patient filter) | add state filter |
| 2194 | `patient_list` — per-patient `submission_count` | finals |
| 3003 | `redcap_project_dashboard` (`_QS` total per form mapping) | finals |
| 3887 | `redcap_patient_ids` (`patient_subs` per form mapping) | finals |
| 4104 | `redcap_match_submissions` — per-patient submissions list for the matcher | finals |
| 4554+ | `redcap_export` POST handler (submission lookups feeding the id map) | finals |
| 5002, 5150 | `_collect_export_rows_per_fm` — submissions + per-submission responses (**core export path**) | finals |
| 5267 | `_build_csv_export` (`_QS` patient-with-submissions set) | finals |
| 5363 | `_run_api_export` (`_QS` patient-with-submissions set) | finals |

**`patientapp/tasks.py` (REDCap celery pipeline):**
| Line | What | Fix |
|---|---|---|
| 149, 347, 476 | `submission_count_base_query` (three exporters) | finals — also protects `calculate_time_interval_value(submission.submission_date, ...)` (line 155/353/482) from NULL dates |
| 509, 515 (+188, 199, 236, 385, 391) | `item_responses`/score reads ordered by `-...__submission_date` | add `questionnaire_submission__submission_state='final'` where not already constrained by a finals-only parent |

**Deliberately NOT changed (documented decisions):**
- `promapp/models.py` 1234/1262 (scoring internals): guarded by the Task 1 state check; `calculate_scores_for_submission` is only ever called for finals.
- `promapp/admin.py` 197/213: drafts MUST stay visible (visibility requirement) — no filter; `submission_state` added read-only (Task 1 Step 6).
- `promapp/management/commands/fix_time_responses.py`: data-fix normalization of `response_value`; harmless on draft rows, so it stays unfiltered (applies to all rows by design).
- `patientapp/utils.py` (plot builders) and `patientapp/redcap_utils.py` (pure string transforms): no direct DB queries — callers are fixed above.
- `providerapp`, `chaviprom`, `scripts/`: no references (verified by grep).
- **Templates:** all submission-consuming templates (`prom_review.html`, `prom_review_print.html`, `statistics`/`schedule_statistics.html`, `patient_portal.html`, `redcap_*.html`, `my_questionnaire_list.html`, `questionnaire_response.html`, `staff_questionnaire_response.html`) are context-driven — no template-level queries exist; fixing the views above fixes the preview/print system. The only template edit is the Answer→Resume label in `my_questionnaire_list.html` (Task 6).

- [x] **Step 1: Write the failing tests**

Append:

```python
@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class FinalsOnlyReadSiteTests(TestCase):
    """In-progress rows must be invisible to every production read-site."""

    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'audit', grant_perms=True)
        self.q = make_questionnaire('Audit', answer_interval=3600)
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )
        self.client.force_login(self.patient.user)
        from promapp.models import QuestionnaireSubmission
        self.draft = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq)
        self.final = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-06-01 10:00:00')

    def test_interval_ignores_in_progress(self):
        from promapp.views import check_questionnaire_interval
        can, _ = check_questionnaire_interval(self.pq)
        # interval (3600s) is long past for the June final -> answerable;
        # the in-progress row must NOT lock the patient out
        self.assertTrue(can)

    def test_list_view_schedule_uses_finals_only(self):
        r = self.client.get(reverse('my_questionnaire_list'))
        self.assertEqual(r.status_code, 200)
        pq = r.context['patient_questionnaires'][0]
        self.assertEqual(pq.last_submission.id, self.final.id)  # not the draft

    def test_csv_export_excludes_in_progress(self):
        from promapp.models import QuestionnaireItemResponse
        qi = make_item(self.q, 1, 'Q1', ResponseTypeChoices.NUMBER)
        QuestionnaireItemResponse.objects.create(
            questionnaire_submission=self.draft,
            questionnaire_item=qi, response_value='999')
        r = self.client.get(
            reverse('export_questionnaire_responses',
                    kwargs={'questionnaire_id': str(self.q.id)}))
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(b'999', r.content)
```

(If `export_questionnaire_responses` requires a `patient_id` kwarg or permission the test user lacks, mirror an existing export test's setup; the essential assertion is "draft value 999 never appears". If the CSV view's permission set differs, grant matching permissions in `make_patient` or create a dedicated user with those perms.)

- [x] **Step 2: Run to verify failures** (interval/list/export each leak the in-progress row somewhere).

- [x] **Step 3: Extract the interval check (finals-only)**

In `promapp/views.py`, above `QuestionnaireResponseView`:

```python
def check_questionnaire_interval(patient_questionnaire):
    """Return (can_answer, next_available) based on FINAL submissions only.

    In-progress (draft) rows never count toward the answer interval - a
    patient mid-draft must stay able to save and finalize. Module-level so
    QuestionnaireResponseView and save_questionnaire_draft share one
    implementation.
    """
    last_submission = QuestionnaireSubmission.final_submissions().filter(
        patient_questionnaire=patient_questionnaire
    ).order_by('-submission_date').first()

    if last_submission:
        time_since_last = timezone.now() - last_submission.submission_date
        interval = patient_questionnaire.questionnaire.questionnaire_answer_interval
        if interval == 0:
            return True, None
        elif interval < 0:
            return True, None
        if time_since_last.total_seconds() < interval:
            return False, last_submission.submission_date + timezone.timedelta(seconds=interval)
    return True, None
```

And replace the body of `QuestionnaireResponseView.check_interval` with `return check_questionnaire_interval(patient_questionnaire)`.

- [x] **Step 4: Replace every audited read-site**

For each site in the audit list: `QuestionnaireSubmission.objects.filter(...)` → `QuestionnaireSubmission.final_submissions().filter(...)`. In `patientapp/views.py` and `patientapp/tasks.py` import the model (already imported in most places) and use the classmethod. After editing, run the audit greps to confirm no production read-site remains:

```bash
grep -rn "QuestionnaireSubmission.objects" promapp/views.py patientapp/views.py patientapp/tasks.py promapp/models.py | grep -v migrations
grep -rn "QuestionnaireItemResponse.objects" patientapp/views.py patientapp/tasks.py | grep -v migrations
grep -rn "QuestionnaireSubmission as _QS" patientapp/views.py   # every _QS read must be final-filtered
```

Every remaining `QuestionnaireSubmission.objects` hit must be one of: (a) a `create(` call (Tasks 1/4), (b) the draft endpoint reading the in-progress row (Task 3), (c) the finalize path (Task 4), (d) `final_submissions()`'s own definition. Every remaining `QuestionnaireItemResponse.objects` hit must be: a `create(`/upsert (Tasks 3/4), a read constrained to a finals-only parent, or explicitly state-filtered. **Finalization grep gate:**

```bash
grep -rn "SubmissionStateChoices.FINAL" promapp/views.py patientapp/ | grep -v migrations
grep -rn "submission_state" promapp/views.py patientapp/ | grep -v migrations
```

The only WRITES of `FINAL` must be the two submit-button paths: `QuestionnaireResponseView.post` (finalize-or-create) and `StaffQuestionnaireResponseView.post` (create final). No signal, task, admin, or the autosave endpoint may write it.

- [x] **Step 5: Run tests + full regression**

`venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2` → all PASS.
`venv/bin/python manage.py test promapp patientapp` → all PASS.

- [x] **Step 6: Commit**

```bash
git add promapp/views.py patientapp/views.py patientapp/tasks.py promapp/tests/test_questionnaire_drafts.py
git commit -m "feat(drafts): finals-only production read sites + shared interval check"
```

### Task 3: Draft autosave endpoint (`save_questionnaire_draft`)

**Files:**
- Modify: `promapp/views.py` (new module-level function near `evaluate_question_rules` ~line 3699)
- Modify: `promapp/urls.py` (one path after the `questionnaire/<uuid:pk>/response/` line 15)
- Test: `promapp/tests/test_questionnaire_drafts.py` (append class)

**Interfaces:**
- Consumes: Task 1 (state, partial unique, model fields), Task 2 (`check_questionnaire_interval`), `QuestionnaireResponseForm` + `serialize_response_value` (`promapp/forms.py`).
- Produces: `save_questionnaire_draft(request, pk)` — multipart JSON-responding endpoint + URL name `save_questionnaire_draft`; and `discard_questionnaire_draft(request, pk)` (URL name `discard_questionnaire_draft`) — deletes the patient's in-progress row for this PQ ("Start over" / start a fresh attempt; idempotent when no draft exists; finals never touched). Task 5's JS POSTs `FormData` to `reverse('save_questionnaire_draft', args=[patient_questionnaire.id])` and stores the returned `attempt_id` for all later saves.

Request contract (implementer must preserve exactly):
- **Multipart fields:** `response_<qi.id>` text values (client always sends the full map of currently-answered non-media items; *absent* = "no answer" → delete that draft row), `response_media_<qi.id>` optional file (only when the recording changed since last save), `media_cleared_<qi.id>` = `1` (patient explicitly deleted a recording), `current_question` (item id, optional), `attempt_id` (in-progress submission id from a previous save or page render; optional — see resolution rule), `csrfmiddlewaretoken`.
- **Attempt resolution:** with `attempt_id` → operate on that row iff it still exists for this PQ and is still `in_progress`, else **409 `stale`** (its attempt was finalized — kills late in-flight autosaves). Without → use the PQ's existing in-progress row if any (shared across tabs), else create it (create race handled via the partial unique constraint + retry).
- **Draft rows:** only answered items get rows while in_progress (upsert on `(questionnaire_submission, questionnaire_item)`); missing/None rows are created only at finalization (Task 4), preserving today's "one row per item" final invariant.
- **Media:** file present → replace (delete old file first — Django will not); `media_cleared_` → delete file + row; neither → keep untouched.
- **Guards, in order:** no patient profile → 404; ownership + `display_questionnaire=True` → 404; perms `promapp.view_patientquestionnaire` + `promapp.add_questionnaireitemresponse` → 403 JSON; non-multipart → 400; interval (finals-only) → 409 `not_available`; stale attempt → 409 `stale`.
- Success: `200 {'ok': True, 'modified': iso, 'attempt_id': str(uuid)}`. Invalid values: `400 {'ok': False, 'field_errors': ...}`.

- [x] **Step 1: Write the failing tests**

Append:

```python
@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class DraftEndpointTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'draft', grant_perms=True)
        self.other = make_patient(self.institution, 'other', grant_perms=True)
        self.q = make_questionnaire('Draft')
        self.qi_text = make_item(self.q, 1, 'Text Q', ResponseTypeChoices.TEXT)
        self.qi_num = make_item(self.q, 2, 'Number Q', ResponseTypeChoices.NUMBER)
        self.qi_media = make_item(self.q, 3, 'Media Q', ResponseTypeChoices.MEDIA)
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )
        self.url = reverse('save_questionnaire_draft', args=[self.pq.id])
        self.client.force_login(self.patient.user)

    def _post(self, values=None, files=None, attempt_id=None, expect_multipart=True):
        data = {'current_question': str(self.qi_text.id)}
        data.update(values or {})
        if attempt_id:
            data['attempt_id'] = attempt_id
        if files:
            data.update(files)
        return self.client.post(self.url, data)  # multipart

    def test_saves_answers_into_in_progress_submission(self):
        r = self._post(values={
            f'response_{self.qi_text.id}': 'feeling ok',
            f'response_{self.qi_num.id}': '3',
        })
        self.assertEqual(r.status_code, 200, r.content)
        payload = r.json()
        self.assertTrue(payload['ok'])
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
        submission = QuestionnaireSubmission.objects.get(id=payload['attempt_id'])
        self.assertEqual(submission.submission_state, 'in_progress')
        self.assertIsNone(submission.submission_date)
        self.assertEqual(submission.current_question_id, self.qi_text.id)
        values = {str(d.questionnaire_item_id): d.response_value
                  for d in QuestionnaireItemResponse.objects.filter(
                      questionnaire_submission=submission)}
        self.assertEqual(values[str(self.qi_text.id)], 'feeling ok')
        self.assertEqual(values[str(self.qi_num.id)], '3')
        # unanswered items have NO rows yet (created at finalization)
        self.assertEqual(len(values), 2)

    def test_upsert_and_clear(self):
        r1 = self._post(values={f'response_{self.qi_text.id}': 'first'})
        attempt_id = r1.json()['attempt_id']
        r2 = self._post(values={f'response_{self.qi_text.id}': 'second'},
                        attempt_id=attempt_id)
        self.assertEqual(r2.status_code, 200)
        from promapp.models import QuestionnaireItemResponse
        rows = list(QuestionnaireItemResponse.objects.values_list(
            'response_value', flat=True))
        self.assertEqual(rows, ['second'])  # updated, not duplicated
        r3 = self._post(values={}, attempt_id=attempt_id)  # cleared
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(
            QuestionnaireItemResponse.objects.filter(
                questionnaire_item=self.qi_text).count(), 0)

    def test_same_attempt_shared_across_saves_and_tabs(self):
        r1 = self._post(values={f'response_{self.qi_text.id}': 'a'})
        r2 = self._post(values={f'response_{self.qi_num.id}': '5'},
                        attempt_id=r1.json()['attempt_id'])
        self.assertEqual(r2.json()['attempt_id'], r1.json()['attempt_id'])
        from promapp.models import QuestionnaireSubmission
        self.assertEqual(
            QuestionnaireSubmission.objects.filter(
                patient_questionnaire=self.pq).count(), 1)

    def test_attempt_finalized_gives_409_stale(self):
        r1 = self._post(values={f'response_{self.qi_text.id}': 'a'})
        attempt_id = r1.json()['attempt_id']
        from promapp.models import QuestionnaireSubmission
        QuestionnaireSubmission.objects.filter(id=attempt_id).update(
            submission_state='final', submission_date='2026-07-01 10:00:00')
        r2 = self._post(values={f'response_{self.qi_text.id}': 'b'},
                        attempt_id=attempt_id)
        self.assertEqual(r2.status_code, 409)
        self.assertEqual(r2.json()['error'], 'stale')

    def test_saves_media_file_and_replaces_with_old_file_deleted(self):
        from django.core.files.storage import default_storage
        r = self._post(files={f'response_media_{self.qi_media.id}': make_media_file('a.mp4', b'one')})
        self.assertEqual(r.status_code, 200, r.content)
        from promapp.models import QuestionnaireItemResponse
        row = QuestionnaireItemResponse.objects.get(
            questionnaire_item=self.qi_media)
        first_path = row.response_media.name
        self.assertTrue(default_storage.exists(first_path))
        # replace: old file explicitly deleted (Django does not do it)
        r = self._post(files={f'response_media_{self.qi_media.id}': make_media_file('b.mp4', b'two')},
                       attempt_id=r.json()['attempt_id'])
        self.assertEqual(r.status_code, 200, r.content)
        row.refresh_from_db()
        self.assertNotEqual(row.response_media.name, first_path)
        self.assertFalse(default_storage.exists(first_path))
        self.assertTrue(default_storage.exists(row.response_media.name))

    def test_media_cleared_removes_row_and_file(self):
        from django.core.files.storage import default_storage
        r = self._post(files={f'response_media_{self.qi_media.id}': make_media_file('c.mp4', b'x')})
        attempt_id = r.json()['attempt_id']
        from promapp.models import QuestionnaireItemResponse
        path = QuestionnaireItemResponse.objects.get(
            questionnaire_item=self.qi_media).response_media.name
        r = self._post(values={f'media_cleared_{self.qi_media.id}': '1'},
                       attempt_id=attempt_id)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(QuestionnaireItemResponse.objects.filter(
            questionnaire_item=self.qi_media).exists())
        self.assertFalse(default_storage.exists(path))

    def test_media_absent_keeps_existing_file(self):
        from django.core.files.storage import default_storage
        r = self._post(files={f'response_media_{self.qi_media.id}': make_media_file('d.mp4', b'x')})
        path = QuestionnaireItemResponse.objects.get(
            questionnaire_item=self.qi_media).response_media.name
        r = self._post(values={f'response_{self.qi_text.id}': 'just text'},
                       attempt_id=r.json()['attempt_id'])
        self.assertEqual(r.status_code, 200)
        self.assertTrue(default_storage.exists(path))

    def test_rejects_invalid_number(self):
        r = self._post(values={f'response_{self.qi_num.id}': 'abc'})
        self.assertEqual(r.status_code, 400)

    def test_cannot_save_draft_for_another_patient(self):
        other_pq = PatientQuestionnaire.objects.create(
            patient=self.other, questionnaire=self.q, display_questionnaire=True)
        url = reverse('save_questionnaire_draft', args=[other_pq.id])
        r = self.client.post(url, data={})
        self.assertEqual(r.status_code, 404)

    def test_user_without_patient_profile_gets_404_not_500(self):
        staff = make_staff(self.institution, 'x')
        self.client.force_login(staff)
        r = self.client.post(self.url, data={})
        self.assertEqual(r.status_code, 404)

    def test_hidden_pq_rejected(self):
        PatientQuestionnaire.objects.filter(pk=self.pq.pk).update(display_questionnaire=False)
        r = self._post(values={})
        self.assertEqual(r.status_code, 404)

    def test_non_multipart_rejected(self):
        r = self.client.post(self.url, data=json.dumps({}),
                             content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_interval_lockout_rejected(self):
        q2 = make_questionnaire('Lock', answer_interval=3600)
        pq2 = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=q2, display_questionnaire=True)
        from promapp.models import QuestionnaireSubmission
        QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=pq2,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-22 00:00:00')
        url = reverse('save_questionnaire_draft', args=[pq2.id])
        r = self.client.post(url, data={})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()['error'], 'not_available')

    def test_draft_does_not_lock_interval(self):
        q2 = make_questionnaire('Nolock', answer_interval=3600)
        pq2 = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=q2, display_questionnaire=True)
        url = reverse('save_questionnaire_draft', args=[pq2.id])
        r = self.client.post(url, data={})
        self.assertEqual(r.status_code, 200, r.content)  # no final yet -> answerable

    def test_discard_deletes_in_progress_row_and_media(self):
        from django.core.files.storage import default_storage
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
        sub = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            user_submitting_questionnaire=self.patient.user)
        row = QuestionnaireItemResponse.objects.create(
            questionnaire_submission=sub, questionnaire_item=self.qi_media,
            response_media=make_media_file('d.mp3', b'x'))
        url = reverse('discard_questionnaire_draft', args=[self.pq.id])
        r = self.client.post(url)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(QuestionnaireSubmission.objects.filter(pk=sub.pk).exists())
        self.assertFalse(default_storage.exists(row.response_media.name))

    def test_discard_is_idempotent_when_no_draft(self):
        url = reverse('discard_questionnaire_draft', args=[self.pq.id])
        r = self.client.post(url)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['discarded'])

    def test_discard_never_touches_final_rows(self):
        from promapp.models import QuestionnaireSubmission
        final = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-01 10:00:00')
        url = reverse('discard_questionnaire_draft', args=[self.pq.id])
        r = self.client.post(url)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(QuestionnaireSubmission.objects.filter(pk=final.pk).exists())
```

- [x] **Step 2: Run the tests to verify they fail**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts.DraftEndpointTests -v 2`
Expected: FAIL — `NoReverseMatch` for `save_questionnaire_draft`.

- [x] **Step 3: Add the URL**

In `promapp/urls.py`, after the `questionnaire/<uuid:pk>/response/` line (15):

```python
    path('questionnaire/<uuid:pk>/response/', views.QuestionnaireResponseView.as_view(), name='questionnaire_response'),
    path('questionnaire/<uuid:pk>/draft/', views.save_questionnaire_draft, name='save_questionnaire_draft'),
    path('questionnaire/<uuid:pk>/draft/discard/', views.discard_questionnaire_draft, name='discard_questionnaire_draft'),
```

- [x] **Step 4: Implement the view function**

Add to `promapp/views.py` near `evaluate_question_rules` (imports: `json`, `os` at module top if absent; `SubmissionStateChoices`, `QuestionnaireItemResponse` from `promapp.models`; `serialize_response_value` from `promapp.forms`; `IntegrityError` from `django.db`):

```python
@login_required
@require_POST
def save_questionnaire_draft(request, pk):
    """
    AJAX endpoint: save (upsert) the logged-in patient's in-progress answers
    for their own PatientQuestionnaire, including recorded audio/video.

    Multipart fields: response_<item_id> (full map of answered non-media
    items; absent = no answer -> row removed), response_media_<item_id>
    (file, only when changed), media_cleared_<item_id> = '1', current_question
    (item id, optional), attempt_id (in-progress submission id, optional),
    csrfmiddlewaretoken.

    Everything lands in the in-progress QuestionnaireSubmission; no state
    ever flips to final here, so intervals, scoring and exports are
    unaffected. An attempt that was already finalized -> 409 'stale', which
    kills late in-flight autosaves.
    """
    logger = logging.getLogger("promapp.questionnaire_responses")

    patient = getattr(request.user, 'patient', None)
    if patient is None:
        return JsonResponse({'ok': False, 'error': 'Not found.'}, status=404)

    try:
        patient_questionnaire = PatientQuestionnaire.objects.get(
            pk=pk, patient=patient, display_questionnaire=True)
    except PatientQuestionnaire.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Not found.'}, status=404)

    for perm in ('promapp.view_patientquestionnaire',
                 'promapp.add_questionnaireitemresponse'):
        if not request.user.has_perm(perm):
            return JsonResponse({'ok': False, 'error': 'Forbidden.'}, status=403)

    if not (request.content_type or '').startswith('multipart/form-data'):
        return JsonResponse({'ok': False, 'error': 'Expected multipart form data.'},
                            status=400)

    can_answer, _ = check_questionnaire_interval(patient_questionnaire)
    if not can_answer:
        return JsonResponse({'ok': False, 'error': 'not_available'}, status=409)

    attempt_id = request.POST.get('attempt_id') or None
    submission = None
    if attempt_id:
        submission = QuestionnaireSubmission.objects.filter(
            id=attempt_id, patient_questionnaire=patient_questionnaire,
            submission_state=SubmissionStateChoices.IN_PROGRESS,
        ).first()
        if submission is None:
            logger.info(f"Late/stale autosave rejected (pq={patient_questionnaire.id}, "
                        f"patient={patient.id}, attempt={attempt_id})")
            return JsonResponse({'ok': False, 'error': 'stale'}, status=409)
    else:
        submission = QuestionnaireSubmission.objects.filter(
            patient_questionnaire=patient_questionnaire,
            submission_state=SubmissionStateChoices.IN_PROGRESS,
        ).first()
    if submission is None:
        try:
            submission = QuestionnaireSubmission.objects.create(
                patient=patient,
                patient_questionnaire=patient_questionnaire,
                user_submitting_questionnaire=request.user,
            )
        except IntegrityError:
            # Lost the create race with another tab (partial unique constraint)
            submission = QuestionnaireSubmission.objects.get(
                patient_questionnaire=patient_questionnaire,
                submission_state=SubmissionStateChoices.IN_PROGRESS)

    questionnaire_items = list(QuestionnaireItem.objects.filter(
        questionnaire=patient_questionnaire.questionnaire
    ).order_by('question_number'))
    item_by_id = {str(qi.id): qi for qi in questionnaire_items}

    form = QuestionnaireResponseForm(
        request.POST, request.FILES, questionnaire_items=questionnaire_items)
    if not form.is_valid():
        return JsonResponse(
            {'ok': False, 'error': 'Some answers could not be saved.',
             'field_errors': form.errors},
            status=400)
    cleaned = form.cleaned_data

    current_qid = request.POST.get('current_question') or None
    cleared_items = {item_by_id[qid].id for qid, val in request.POST.items()
                     if qid.startswith('media_cleared_') and val == '1'
                     and qid[len('media_cleared_'):] in item_by_id}

    with transaction.atomic():
        for qi in questionnaire_items:
            if qi.item.response_type == 'Media':
                uploaded = cleaned.get(f'response_media_{qi.id}')
                row = QuestionnaireItemResponse.objects.filter(
                    questionnaire_submission=submission,
                    questionnaire_item=qi).first()
                if uploaded:
                    if row is None:
                        row = QuestionnaireItemResponse.objects.create(
                            questionnaire_submission=submission,
                            questionnaire_item=qi,
                            response_media=uploaded)
                    else:
                        if row.response_media and row.response_media.name != uploaded.name:
                            row.response_media.delete(save=False)  # replaced: Django won't
                        row.response_media = uploaded
                        row.save()
                elif qi.id in cleared_items and row:
                    if row.response_media:
                        row.response_media.delete(save=False)
                    row.delete()
                # else: no file, not explicitly cleared -> keep as-is
                continue

            serialized = serialize_response_value(cleaned.get(f'response_{qi.id}'))
            if serialized in (None, ''):
                QuestionnaireItemResponse.objects.filter(
                    questionnaire_submission=submission,
                    questionnaire_item=qi).delete()
            else:
                QuestionnaireItemResponse.objects.update_or_create(
                    questionnaire_submission=submission,
                    questionnaire_item=qi,
                    defaults={'response_value': serialized})

        if current_qid in item_by_id:
            submission.current_question = item_by_id[current_qid]
        submission.save(update_fields=['current_question', 'modified_date'])

    logger.info(f"Draft saved for questionnaire {patient_questionnaire.questionnaire.id} "
                f"(submission {submission.id}) by patient {patient.id}")
    return JsonResponse({
        'ok': True,
        'modified': submission.modified_date.isoformat(),
        'attempt_id': str(submission.id),
    })
```

Notes: `@require_POST` → 405 for GET; CSRF via default middleware (token in the FormData body + `X-CSRFToken` header — same pattern as `evaluate_question_rules`); the Django test client does not enforce CSRF, so tests post plain `data`.

Also implement in the same file (same patient-ownership/permission guard block — factor it into a small helper if you prefer):

```python
@login_required
@require_POST
def discard_questionnaire_draft(request, pk):
    """
    AJAX endpoint: delete the logged-in patient's in-progress (draft)
    submission for their own PatientQuestionnaire so they can start over
    with a clean form. Idempotent: no in-progress row -> 200 (nothing to
    discard). NEVER touches final submissions.
    """
    logger = logging.getLogger("promapp.questionnaire_responses")

    patient = getattr(request.user, 'patient', None)
    if patient is None:
        return JsonResponse({'ok': False, 'error': 'Not found.'}, status=404)

    try:
        patient_questionnaire = PatientQuestionnaire.objects.get(
            pk=pk, patient=patient, display_questionnaire=True)
    except PatientQuestionnaire.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Not found.'}, status=404)

    for perm in ('promapp.view_patientquestionnaire',
                 'promapp.add_questionnaireitemresponse'):
        if not request.user.has_perm(perm):
            return JsonResponse({'ok': False, 'error': 'Forbidden.'}, status=403)

    draft = QuestionnaireSubmission.objects.filter(
        patient_questionnaire=patient_questionnaire,
        submission_state=SubmissionStateChoices.IN_PROGRESS,
    ).first()
    if draft is not None:
        # Explicit media-file cleanup (Django does not delete files on row
        # deletion) — same pattern as the autosave endpoint's replace/clear.
        for row in draft.item_responses.filter(response_media__isnull=False):
            if row.response_media:
                row.response_media.delete(save=False)
        draft.delete()  # CASCADE removes the item-response rows
        logger.info(f"Draft discarded for questionnaire "
                    f"{patient_questionnaire.questionnaire.id} "
                    f"(submission {draft.id}) by patient {patient.id}")
    return JsonResponse({'ok': True, 'discarded': draft is not None})
```

- [x] **Step 5: Run the tests to verify they pass**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2` → all PASS.

- [x] **Step 6: Commit**

```bash
git add promapp/urls.py promapp/views.py promapp/tests/test_questionnaire_drafts.py
git commit -m "feat(drafts): save_questionnaire_draft autosave endpoint (in-progress submission upserts)"
```

### Task 4: Patient response view — prefill on GET, finalize-or-create on POST

**Files:**
- Modify: `promapp/views.py` — `QuestionnaireResponseView.get_context_data` (~line 1749) and `.post` (~line 1793)
- Test: `promapp/tests/test_questionnaire_drafts.py` (append class)

**Interfaces:**
- Consumes: Task 1 (state, `final_submissions`), Task 2 (`check_questionnaire_interval`), Task 3 (in-progress rows may exist).
- Produces: template context — `draft` (the in-progress `QuestionnaireSubmission` or None), `draft_data` dict `{'responses': {item_id_str: value_or_sentinel}, 'media': {item_id_str: {'url', 'type'}}, 'resume_index': int (index of the LAST ANSWERED draft item; 0 if none), 'saved_at': iso|None, 'attempt_id': str|None}`, and per-item `item_data['draft_value']`, `item_data['draft_media_url']`, `item_data['draft_media_type']`. POST contract: (a) an in-progress submission exists → finalize it (state flip + `submission_date` + `current_question=None`), (b) none → create a final one directly (today's path); then upsert ALL item rows (answered values, kept/fresh media, None for unanswered), then compute scores exactly once.

- [x] **Step 1: Write the failing tests**

Append:

```python
@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class DraftViewTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'view', grant_perms=True)
        self.q = make_questionnaire('View')
        self.qi1 = make_item(self.q, 1, 'Q1', ResponseTypeChoices.TEXT)
        self.qi2 = make_item(self.q, 2, 'Q2', ResponseTypeChoices.NUMBER)
        self.qi_media = make_item(self.q, 3, 'Q3 media', ResponseTypeChoices.MEDIA)
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )
        self.url = reverse('questionnaire_response', args=[self.pq.id])
        self.client.force_login(self.patient.user)

    def _make_draft(self, with_media=False):
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
        sub = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            current_question=self.qi2)
        QuestionnaireItemResponse.objects.create(
            questionnaire_submission=sub, questionnaire_item=self.qi1,
            response_value='hello')
        if with_media:
            QuestionnaireItemResponse.objects.create(
                questionnaire_submission=sub,
                questionnaire_item=self.qi_media,
                response_media=make_media_file())
        return sub

    def test_get_prefills_draft_resume_and_media(self):
        self._make_draft(with_media=True)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        dd = r.context['draft_data']
        self.assertEqual(dd['responses'][str(self.qi1.id)], 'hello')
        self.assertEqual(dd['responses'][str(self.qi_media.id)], 'media_file_uploaded')  # rule sentinel
        # UX: resume lands on the LAST ANSWERED question — answers are on
        # qi1 (idx 0) and the media item (idx 2) -> 2 (skips the earlier ones;
        # back navigation still reaches them for editing)
        self.assertEqual(dd['resume_index'], 2)
        self.assertEqual(dd['media'][str(self.qi_media.id)]['type'], 'video')
        self.assertIsNotNone(dd['attempt_id'])
        self.assertEqual(r.context['items_with_translations'][0]['draft_value'], 'hello')

    def test_get_without_draft(self):
        r = self.client.get(self.url)
        self.assertIsNone(r.context['draft'])
        self.assertIsNone(r.context['draft_data']['attempt_id'])
        self.assertEqual(r.context['draft_data']['resume_index'], 0)

    def test_post_finalizes_existing_draft_submission(self):
        draft = self._make_draft()
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
        r = self.client.post(self.url, data={
            f'response_{self.qi1.id}': 'final answer',
            f'response_{self.qi2.id}': '5',
        })
        self.assertEqual(r.status_code, 302)  # redirect on success
        subs = list(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=self.pq).order_by('created_date'))
        self.assertEqual(len(subs), 1)  # NO new row: the draft was finalized
        self.assertEqual(subs[0].submission_state, 'final')
        self.assertIsNotNone(subs[0].submission_date)
        self.assertIsNone(subs[0].current_question)
        # one row per item (unanswered items get None rows as today)
        self.assertEqual(QuestionnaireItemResponse.objects.count(), 3)
        self.assertEqual(subs[0].id, draft.id)

    def test_post_without_draft_creates_final_directly(self):
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
        r = self.client.post(self.url, data={
            f'response_{self.qi1.id}': 'final answer',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(QuestionnaireSubmission.objects.count(), 1)
        sub = QuestionnaireSubmission.objects.first()
        self.assertEqual(sub.submission_state, 'final')
        self.assertIsNotNone(sub.submission_date)
        self.assertEqual(QuestionnaireItemResponse.objects.count(), 3)

    def test_post_keeps_saved_recording_when_no_fresh_upload(self):
        from django.core.files.storage import default_storage
        draft = self._make_draft(with_media=True)
        from promapp.models import QuestionnaireItemResponse
        kept_path = QuestionnaireItemResponse.objects.get(
            questionnaire_item=self.qi_media).response_media.name
        r = self.client.post(self.url, data={
            f'response_{self.qi1.id}': 'final',
        })  # no media upload: patient kept the saved recording
        self.assertEqual(r.status_code, 302)
        prod = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=QuestionnaireSubmission.objects.first(),
            questionnaire_item=self.qi_media)
        self.assertEqual(prod.response_media.name, kept_path)  # same file, no copy
        self.assertTrue(default_storage.exists(kept_path))

    def test_post_fresh_upload_replaces_draft_recording_and_deletes_old_file(self):
        from django.core.files.storage import default_storage
        self._make_draft(with_media=True)
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
        old_path = QuestionnaireItemResponse.objects.get(
            questionnaire_item=self.qi_media).response_media.name
        r = self.client.post(self.url, data={
            f'response_{self.qi1.id}': 'final',
            f'response_media_{self.qi_media.id}': make_media_file('new.mp4', b'fresh'),
        })
        self.assertEqual(r.status_code, 302)
        sub = QuestionnaireSubmission.objects.first()
        prod = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=sub, questionnaire_item=self.qi_media)
        self.assertEqual(prod.response_media.size, 5)
        self.assertFalse(default_storage.exists(old_path))

    def test_post_deleted_recording_stores_no_media(self):
        self._make_draft(with_media=True)
        from promapp.models import QuestionnaireItemResponse
        r = self.client.post(self.url, data={
            f'response_{self.qi1.id}': 'final',
            f'media_cleared_{self.qi_media.id}': '1',
        })
        self.assertEqual(r.status_code, 302)
        from promapp.models import QuestionnaireSubmission
        sub = QuestionnaireSubmission.objects.first()
        row = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=sub, questionnaire_item=self.qi_media)
        self.assertIsNone(row.response_media)
```

(If the final-submit form doesn't currently tolerate the extra `media_cleared_*` field it simply ignores unknown fields — the form is `forms.Form`-based and only knows `response_*`/`response_media_*` fields; `request.POST` extras are ignored. For the deleted-recording case, the final view must read `media_cleared_<id>` directly from `request.POST` — see Step 3.)

- [x] **Step 2: Run the tests to verify they fail**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts.DraftViewTests -v 2`
Expected: FAIL — `KeyError: 'draft_data'` / new row created instead of finalize / adoption missing.

- [x] **Step 3: Modify `get_context_data`**

Replace the body of `QuestionnaireResponseView.get_context_data` (`promapp/views.py` ~line 1749) with:

```python
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        questionnaire = self.object.questionnaire

        # Get all items for this questionnaire with translations
        questionnaire_items, items_with_translations = self.get_translated_items(questionnaire)

        # Create the form with the questionnaire items
        form = QuestionnaireResponseForm(questionnaire_items=questionnaire_items)

        # The patient's in-progress (draft) submission for this questionnaire,
        # if any: partially completed answers prefill the form and the
        # patient resumes where they left off, on any device.
        draft = QuestionnaireSubmission.objects.filter(
            patient_questionnaire=self.object,
            submission_state=SubmissionStateChoices.IN_PROGRESS,
        ).select_related('current_question').first()

        draft_map = {}
        draft_media = {}
        if draft:
            for d in QuestionnaireItemResponse.objects.filter(
                    questionnaire_submission=draft).prefetch_related():
                if d.response_media:
                    # In-session, a media answer sets responses[id] to this
                    # sentinel; keep resume consistent with mid-session rules.
                    draft_map[str(d.questionnaire_item_id)] = 'media_file_uploaded'
                    ext = os.path.splitext(d.response_media.name)[1].lower()
                    draft_media[str(d.questionnaire_item_id)] = {
                        'url': d.response_media.url,
                        'type': 'video' if ext in VIDEO_EXTENSIONS else 'audio',
                    }
                elif d.response_value:
                    draft_map[str(d.questionnaire_item_id)] = d.response_value

        for item_data in items_with_translations:
            item_data['draft_value'] = draft_map.get(
                str(item_data['questionnaire_item'].id))
            item_data['draft_media_url'] = (
                draft_media.get(str(item_data['questionnaire_item'].id)) or {}).get('url')
            item_data['draft_media_type'] = (
                draft_media.get(str(item_data['questionnaire_item'].id)) or {}).get('type')

        # UX requirement: when opening a partially filled questionnaire the
        # patient lands DIRECTLY on the last answered question — earlier
        # answered questions are skipped (no clicking through old answers),
        # and the existing Back button still walks them back for editing.
        # All items answered -> last question (ready to submit). None
        # answered -> 0.
        resume_index = 0
        if draft and draft_map:
            last_answered = -1
            for i, item_data in enumerate(items_with_translations):
                if str(item_data['questionnaire_item'].id) in draft_map:
                    last_answered = i
            resume_index = max(last_answered, 0)

        context.update({
            'form': form,
            'questionnaire_items': questionnaire_items,
            'items_with_translations': items_with_translations,
            'can_answer': True,
            'draft': draft,
            'draft_data': {
                'responses': draft_map,
                'media': draft_media,
                'resume_index': resume_index,
                'saved_at': draft.modified_date.isoformat() if draft else None,
                'attempt_id': str(draft.id) if draft else None,
            },
        })
        return context
```

(Add `VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm', '.m4v', '.wmv', '.flv'}` at module level, and `import os` if absent. `QuestionnaireItemResponse` has no `related_name` back to the submission, so the response rows are queried directly as shown.)

- [x] **Step 4: Modify `post`**

Inside the existing `with transaction.atomic():` in `QuestionnaireResponseView.post` (~line 1800), replace the block from "# Create a new submission record" through the response-creation loop with:

```python
                cleared_media_ids = {
                    qi.id for qi in questionnaire_items
                    if request.POST.get(f'media_cleared_{qi.id}') == '1'
                    and qi.item.response_type == 'Media'
                }

                # Finalize the patient's in-progress draft submission if one
                # exists; otherwise create a fresh final submission directly.
                submission = QuestionnaireSubmission.objects.filter(
                    patient_questionnaire=patient_questionnaire,
                    patient=request.user.patient,
                    submission_state=SubmissionStateChoices.IN_PROGRESS,
                ).first()
                if submission:
                    submission.submission_state = SubmissionStateChoices.FINAL
                    submission.submission_date = timezone.now()
                    submission.current_question = None
                    submission.save(update_fields=[
                        'submission_state', 'submission_date',
                        'current_question', 'modified_date'])
                else:
                    submission = QuestionnaireSubmission.objects.create(
                        patient=request.user.patient,
                        patient_questionnaire=patient_questionnaire,
                        user_submitting_questionnaire=request.user,
                        submission_state=SubmissionStateChoices.FINAL,
                        submission_date=timezone.now(),
                    )

                # Upsert responses for all items, including unanswered ones
                # (final submissions keep today's one-row-per-item invariant).
                for qi in questionnaire_items:
                    response_value = form.cleaned_data.get(f'response_{qi.id}')
                    response_media = None

                    # Handle media files for Media response type
                    if qi.item.response_type == 'Media':
                        response_media = form.cleaned_data.get(f'response_media_{qi.id}')
                        if qi.id in cleared_media_ids:
                            response_media = None  # patient deleted the recording

                    existing = QuestionnaireItemResponse.objects.filter(
                        questionnaire_submission=submission,
                        questionnaire_item=qi).first()

                    if qi.item.response_type == 'Media' and response_media is None:
                        if existing and existing.response_media:
                            # kept the saved recording: keep the existing row/file
                            continue
                        if existing:
                            existing.response_value = serialize_response_value(response_value)
                            existing.save()
                        else:
                            QuestionnaireItemResponse.objects.create(
                                questionnaire_submission=submission,
                                questionnaire_item=qi,
                                response_value=serialize_response_value(response_value))
                        continue

                    if existing and qi.item.response_type == 'Media' and response_media is not None and existing.response_media and existing.response_media.name != response_media.name:
                        existing.response_media.delete(save=False)  # replaced: Django won't

                    defaults = {
                        'response_value': serialize_response_value(response_value),
                    }
                    if response_media is not None:
                        defaults['response_media'] = response_media
                    QuestionnaireItemResponse.objects.update_or_create(
                        questionnaire_submission=submission,
                        questionnaire_item=qi,
                        defaults=defaults,
                    )

                # Scores: computed exactly once, on the final transition.
                # (The post_save signal is state-guarded; this explicit call
                # covers the "every item was already saved during the draft"
                # case where no new row triggers the signal.)
                if not QuestionnaireConstructScore.objects.filter(
                        questionnaire_submission=submission).exists():
                    calculate_scores_for_submission(submission)
```

(Keep everything after the loop in the existing `post` — logging, next-questionnaire redirect — as-is, now referencing the same `submission` variable.)

- [x] **Step 5: Run the tests to verify they pass**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2` → all PASS.

- [x] **Step 6: Commit**

```bash
git add promapp/views.py promapp/tests/test_questionnaire_drafts.py
git commit -m "feat(drafts): prefill patient form from in-progress submission; finalize-or-create on submit"
```

### Task 5: Patient template — prefill, rule-checked resume, save UI + multipart autosave JS

**Files:**
- Modify: `templates/promapp/questionnaire_response.html`
- No new automated tests (browser behaviour); verified by the manual checklist in Step 6 plus the existing Task 4 tests (server-side prefill/finalize already covered).

**Interfaces:**
- Consumes: `draft_data` (`responses` incl. media sentinels, `media` map, `resume_index`, `saved_at`, `attempt_id`), per-item `draft_value`/`draft_media_url`/`draft_media_type` (Task 4); URL `save_questionnaire_draft` (Task 3); the recorder's hidden input `.media-file-input` (name `response_media_<id>`, holds a `File` once recorded — `media_recorder_script.html:189`) and its `recordedBlob`.
- Produces: nothing for later tasks (UI leaf).

Client contract:
- `responses[questionId]` keeps holding the *combined* value for Date/Time/DateTime (the hidden `.dt-combined`) and the sentinel `'media_file_uploaded'` for media — same as today, feeding the rule endpoint.
- Draft saves are **multipart**: full text map + only *changed* media files (never re-POST an unchanged recording) + `media_cleared_*` sentinels + `current_question` + `attempt_id`.
- `attemptId` starts as `draftData.attempt_id`; every successful save updates it from the response. A successful final submit sets `submissionFinalized` so no further autosave can fire; a 409 from the draft endpoint (stale attempt or interval lockout) stops autosaving and shows a gentle notice.
- **Existing prev/next/back navigation is UNCHANGED** — resume only sets the initial index (`resume_index` = last answered question, Task 4); the patient can click Back and edit earlier prefilled answers exactly as in a normal session (values are just pre-populated `responses` entries; rule re-evaluation on navigation already works mid-session and works identically here).
- **Autosave is visible (UX requirement):** a persistent indicator near the progress bar says "Your answers are saved automatically"; while a save is in flight it shows "Saving…", and after success "Auto-saved HH:MM"; on failure a red "Could not save". This complements — not replaces — the explicit "Save & Continue" button.

- [x] **Step 1: Draft data blob + status line**

Inside `{% block content %}`, right after the `{% csrf_token %}` line in the form, add:

```html
      <!-- In-progress draft (partially filled answers) for JS restore/autosave -->
      {% json_script draft_data as draft_data_json %}
      <!-- Persistent autosave indicator (UX: user must always be able to see
           that answers are saved automatically, in addition to the
           "Save & Continue" button). Place it inside the progress header
           block, next to the progress bar. -->
      <div id="draft-autosave" class="flex items-center space-x-2 text-xs text-gray-500" aria-live="polite">
        <span id="draft-autosave-label">{% translate "Your answers are saved automatically" %}</span>
        <span id="draft-status" class="font-medium"></span>
      </div>
```

- [x] **Step 2: Prefill the answer fields (server-side, works without JS)**

In the `{% for item_data in items_with_translations %}` loop:

- **Text**: add `value="{{ item_data.draft_value|default:'' }}"` to the textarea.
- **Number**: add `value="{{ item_data.draft_value|default:'' }}"` to the number input.
- **Likert** (both grid variants — there are two copies of the radio markup): on `<input type="radio" ...>` add
  ```html
  {% if item_data.draft_value == option.option_value|stringformat:"s" %}checked{% endif %}
  ```
  (draft values are strings; `option_value` is numeric, hence the cast. The `peer-checked` CSS picks the restored state up automatically.)
- **Range**: add `value="{{ item_data.draft_value|default:'' }}"` to `<input type="range">` and prefill the sibling `<output>` with the same (the `oninput` handler keeps them in sync afterwards).
- **Date/Time/DateTime**: add `value="{{ item_data.draft_value|default:'' }}"` to the hidden `.dt-combined` field; the component-boxes script (Step 4h) splits it into the visible boxes on load. With JS off, the boxes stay empty and the server assembles from the hidden field (existing `clean()` path) — a restored value still submits correctly.
- **Media**: inside the `{% elif qi.item.response_type == 'Media' %}` branch, above the `{% include 'promapp/components/media_recorder.html' ... %}` line, add the saved-recording preview:

```html
                {% if item_data.draft_media_url %}
                  <div class="saved-media-preview mb-4 p-4 bg-green-50 border border-green-200 rounded-md">
                    <p class="text-sm font-medium text-green-800 mb-2">{% translate "You have a saved recording for this question." %}</p>
                    {% if item_data.draft_media_type == 'video' %}
                      <video controls class="w-full max-w-md h-auto rounded" src="{{ item_data.draft_media_url }}"></video>
                    {% else %}
                      <audio controls class="w-full max-w-md"><source src="{{ item_data.draft_media_url }}" type="audio/mpeg"></audio>
                    {% endif %}
                    <p class="text-xs text-gray-500 mt-2">{% translate "Keep this recording, or record a new one to replace it." %}</p>
                  </div>
                {% endif %}
```

(Keep it: the hidden `.media-file-input` stays empty and the final submit keeps the existing file server-side (Task 4). Re-record: the new `File` replaces it end-to-end. Delete: covered by the `media_cleared_` derivation in Step 4d — the same sentinel also travels in the final submit and is read server-side there.)

- [x] **Step 3: "Save & Continue" button**

In the per-question Navigation Buttons block, inside the right-hand `<div class="flex space-x-3">`, before the Next button add:

```html
              <button type="button" class="save-draft-btn px-4 py-2 text-base font-medium text-white bg-gray-600 rounded-md hover:bg-gray-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500 flex items-center">
                {% translate "Save & Continue" %}
                <svg class="w-5 h-5 ml-2" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4"></path>
                </svg>
              </button>
```

Behaviour: save the draft now (await), then do exactly what Next does (or show thank-you on the last question).

- [x] **Step 4: JS changes in the first `<script>` block**

4a. Replace the initialization lines (currently `const questions = ...; ... let currentQuestionIndex = 0; const responses = {};`) with one block:

```js
    const draftDataEl = document.getElementById('draft_data_json');
    const draftData = draftDataEl ? JSON.parse(draftDataEl.textContent) : {responses: {}, media: {}};
    const questions = document.querySelectorAll('.question-item');
    const thankYouSection = document.getElementById('thank-you-section');
    const backToQuestionnaireBtn = document.getElementById('back-to-questionnaire-btn');
    const progressBar = document.getElementById('progress-bar');
    const progressText = document.getElementById('current-question-number');
    const draftStatusEl = document.getElementById('draft-status');
    const draftUrl = "{% url 'save_questionnaire_draft' patient_questionnaire.id %}";
    let currentQuestionIndex = Math.min(draftData.resume_index || 0, questions.length - 1);
    let submissionFinalized = false;   // set after successful final submit
    let attemptId = draftData.attempt_id || null;  // in-progress submission id
    const responses = {};
    // Seed in-memory answers from the in-progress submission (incl.
    // 'media_file_uploaded' sentinels for saved recordings) so skip-logic
    // rules evaluate the same as mid-session, even before edits.
    Object.keys(draftData.responses || {}).forEach(function(id) {
      responses[id] = draftData.responses[id];
    });
    const draftMediaIds = Object.keys(draftData.media || {});   // items with a saved recording
    const savedMediaIds = [];                                   // items whose recording we uploaded ourselves this session
    const mediaFileState = {};                                  // id -> identity of last-saved file
```

(Remove the now-duplicate declarations that currently follow — keep the single set above.)

4b. If a draft was restored, note it:

```js
    if (draftData.saved_at && Object.keys(draftData.responses || {}).length) {
      if (draftStatusEl) {
        draftStatusEl.textContent = '{% translate "Welcome back — your saved answers were restored." %}';
      }
    }
```

4c. File identity + media helpers (after `evaluateRules`):

```js
    function fileIdentity(f) { return f.name + ':' + f.size + ':' + (f.lastModified || 0); }
    function currentMediaFile(qid) {
      const qEl = Array.prototype.find.call(questions, q => q.dataset.questionId === qid);
      const input = qEl ? qEl.querySelector('.media-file-input') : null;
      return (input && input.files && input.files[0]) ? input.files[0] : null;
    }
```

4d. Draft save (multipart; only changed media files sent; deletion derived, not tracked):

```js
    let draftSaveTimer = null;
    function setDraftStatus(text, ok) {
      if (!draftStatusEl) return;
      draftStatusEl.textContent = text;
      draftStatusEl.className = 'text-xs ' + (ok === false ? 'text-red-600' : 'text-gray-500');
    }
    function buildDraftFormData() {
      const fd = new FormData();
      fd.append('csrfmiddlewaretoken', window.getCsrfToken());
      // Full map of current non-media answers (absent = no answer).
      questions.forEach(function(qEl) {
        const qid = qEl.dataset.questionId;
        const val = responses[qid];
        if (val && val !== 'media_file_uploaded') fd.append('response_' + qid, val);
      });
      // Media: only files that changed since the last successful save.
      questions.forEach(function(qEl) {
        const qid = qEl.dataset.questionId;
        if (responses[qid] !== 'media_file_uploaded') return;
        const f = currentMediaFile(qid);
        if (f && mediaFileState[qid] !== fileIdentity(f)) {
          fd.append('response_media_' + qid, f);
        }
      });
      // Explicit deletions: a recording used to exist (in the draft or was
      // uploaded this session) and the input is now empty (patient used the
      // recorder's Delete button, or restored-then-deleted).
      draftMediaIds.concat(savedMediaIds).forEach(function(qid) {
        if (!currentMediaFile(qid) && responses[qid] === 'media_file_uploaded') {
          fd.append('media_cleared_' + qid, '1');
        }
      });
      fd.append('current_question',
        questions[currentQuestionIndex] ? questions[currentQuestionIndex].dataset.questionId : '');
      if (attemptId) fd.append('attempt_id', attemptId);
      return fd;
    }
    function saveDraft() {
      if (submissionFinalized) return Promise.resolve(null);
      setDraftStatus('{% translate "Saving…" %}');  // visible feedback: autosave running
      return fetch(draftUrl, {
        method: 'POST',
        headers: { 'X-CSRFToken': window.getCsrfToken() },
        body: buildDraftFormData()
      }).then(function(r) {
        if (r.status === 409) {
          // 'stale' (attempt finalized - this or another tab submitted) or
          // 'not_available' (interval). Stop autosaving, gentle notice.
          submissionFinalized = true;
          setDraftStatus('{% translate "Your progress is no longer available. Please reload the page." %}', false);
          return null;
        }
        if (r.status === 413) {
          setDraftStatus('{% translate "The recorded file is too large to save. Please record a shorter file." %}', false);
          return null;
        }
        if (!r.ok) { setDraftStatus('{% translate "Could not save your progress." %}', false); return null; }
        return r.json().catch(function(){ return {}; }).then(function(data) {
          if (data && data.attempt_id) attemptId = data.attempt_id;
          // Bookkeep: every media file now on the server gets its identity.
          questions.forEach(function(qEl) {
            const qid = qEl.dataset.questionId;
            if (responses[qid] === 'media_file_uploaded') {
              const f = currentMediaFile(qid);
              if (f && mediaFileState[qid] !== fileIdentity(f)) {
                mediaFileState[qid] = fileIdentity(f);
                if (savedMediaIds.indexOf(qid) === -1) savedMediaIds.push(qid);
              }
            }
          });
          setDraftStatus('{% translate "Auto-saved" %} ' + new Date().toLocaleTimeString());
        });
      }).catch(function() {
        setDraftStatus('{% translate "Could not save your progress — check your connection." %}', false);
      });
    }
    function scheduleDraftSave() {
      clearTimeout(draftSaveTimer);
      draftSaveTimer = setTimeout(function() { saveDraft(); }, 1500);
    }
```

4e. Hook autosave into the existing answer-change handler: in the `input.addEventListener('change', ...)` callback that writes `responses[questionId] = this.value;` (and the file-sentinel branch), after the assignment add:

```js
          scheduleDraftSave();
```

4f. Media delete detection needs no dedicated hook: the recorder's Delete button empties the hidden input (and clears `recordedBlob`); `buildDraftFormData()` derives `media_cleared_<id>` from "a recording used to exist and the input is now empty" — stateless, covering restore-then-delete and saved-then-delete uniformly. Do NOT add extra listeners to the recorder component.

4g. Wire the Save & Continue button (inside the existing `questions.forEach` binding prev/next/skip):

```js
      const saveBtn = question.querySelector('.save-draft-btn');
      if (saveBtn) saveBtn.addEventListener('click', async function() {
        await saveDraft();
        await handleQuestionAnswer();
      });
```

4h. Date/time component boxes — restore a saved value. In the second `<script>` block (date/time component), after the existing initial pass line `setAdvance(assemble(container).ready);` add:

```js
      // Restore a saved draft value (canonical form) into the component boxes
      if (hidden.value) {
        const parts = {};
        container.querySelectorAll('[data-dt-part]').forEach(el => { parts[el.dataset.dtPart] = el; });
        const bits = hidden.value.split(' ');
        if (bits[0]) {
          const [y, m, d] = bits[0].split('-');
          if (parts.year) parts.year.value = y;
          if (parts.month) parts.month.value = String(parseInt(m, 10));
          if (parts.day) parts.day.value = String(parseInt(d, 10));
        }
        if (bits[1]) {
          const [h, mi, s] = bits[1].split(':');
          if (parts.hour) parts.hour.value = String(parseInt(h, 10));
          if (parts.minute) parts.minute.value = String(parseInt(mi, 10));
          if (parts.second) parts.second.value = String(parseInt(s, 10));
        }
        refresh(false); // re-run validation/echoes with the restored parts
      }
```

4i. Rule-checked resume. Replace the final `showQuestion(0);` in the first script block with:

```js
    // Show the resume question; but if the restored answers now hide it via
    // skip-logic, advance to the first visible later question (or thank-you
    // if none) - exactly the rule flow used mid-session.
    (async function initialShow() {
      const start = currentQuestionIndex;
      if (start > 0) {
        const shouldShow = await evaluateRules(questions[start].dataset.questionId);
        if (!shouldShow) {
          for (let i = start + 1; i < questions.length; i++) {
            if (await evaluateRules(questions[i].dataset.questionId)) {
              showQuestion(i);
              return;
            }
          }
          showThankYouSection();
          return;
        }
      }
      showQuestion(start);
    })();
```

4j. Final submit: (1) the existing submit handler's FormData builder must also append `media_cleared_<id>` sentinels (same derivation as `buildDraftFormData`'s deletion block) so the server can honor a delete on the final POST; (2) at the top of the success handling (the `if (response.redirected)` / `else if (response.ok)` branch, before navigation/reload) set:

```js
      submissionFinalized = true;
      clearTimeout(draftSaveTimer);
```

so a pending debounced autosave can never fire after a successful submission.

4k. Best-effort save on tab close: browsers cannot reliably finish an async request in `beforeunload`; the debounced autosave is the reliable path. Add a ~10-line synchronous-XHR fallback using the same FormData builder (sync XHR is deprecated but functional in all current browsers; wrap in try/catch, swallow all failures). Do not spend more effort here.

4l. "Start over" (discard the draft) — shown only when a draft was restored (`draftData.attempt_id` truthy). Add to the resume/status area (Step 1) a small link-button next to the autosave indicator:

```html
        {% if draft %}<button type="button" id="start-over-draft"
              class="text-xs text-gray-500 underline hover:text-gray-700 ml-2">
          {% translate "Start over" %}
        </button>{% endif %}
```

Wiring in the first script block:

```js
    const startOverBtn = document.getElementById('start-over-draft');
    if (startOverBtn) {
      startOverBtn.addEventListener('click', async function () {
        if (!window.confirm('{% translate "Discard your saved answers and start over?" %}')) return;
        try {
          const res = await fetch("{% url 'discard_questionnaire_draft' patient_questionnaire.id %}", {
            method: 'POST',
            headers: { 'X-CSRFToken': window.getCsrfToken() },
          });
          if (res.ok) {
            // Mirror the server-side discard locally: clean form, fresh attempt.
            attemptId = null;
            Object.keys(responses).forEach(function (qid) { delete responses[qid]; });
            questions.forEach(function (qEl) {
              const qid = qEl.dataset.questionId;
              const input = qEl.querySelector('.media-file-input');
              if (input) { input.value = ''; delete mediaFileState[qid]; }
              qEl.querySelectorAll('input:not(.media-file-input), textarea, select').forEach(function (el) {
                if (el.type === 'checkbox' || el.type === 'radio') el.checked = false;
                else el.value = '';
              });
              const out = qEl.querySelector('output');
              if (out) out.textContent = out.defaultValue || '';
            });
            savedMediaIds.length = 0;
            currentQuestionIndex = 0;
            showQuestion(0);
            startOverBtn.parentElement.remove();  // no draft anymore
            setDraftStatus('');
          } else {
            setDraftStatus('{% translate "Could not discard the saved answers. Please reload." %}', false);
          }
        } catch (err) {
          setDraftStatus('{% translate "Could not discard the saved answers." %}', false);
        }
      });
    }
```

(After a failed request the draft is still on the server — the banner/indicator simply stays; no data loss. The server endpoint is the source of truth; the JS only mirrors it locally.)

- [x] **Step 5: Manual verification checklist (browser, two "devices")**

1. Patient answers Q1 (text) + Q2 (Likert) on device A, waits 2 s → indicator shows "Auto-saved HH:MM".
2. Reopen from device B → values pre-filled; **lands directly on the LAST ANSWERED question** (earlier answered questions skipped — not Q1); if that question is rule-hidden, the first visible later question shows (or thank-you if none); clicking **Back** walks through the prefilled earlier answers, all editable, exactly like a normal session (existing navigation unchanged).
3. Autosave visibility: while answering on device A the persistent indicator shows "Your answers are saved automatically"; each autosave shows "Saving…" then "Auto-saved HH:MM"; on a simulated network failure it shows the red "Could not save…" message.
4. Start over: on device B click **Start over** → confirm → form fully cleared (text/radio/range/dt boxes/media preview), indicator shows no draft, next autosave creates a FRESH in-progress attempt; the old draft row + media files are gone from the DB.
5. Record audio/video, leave, reopen on device B → green "saved recording" preview plays; Keep-it path: final submit keeps the SAME file (no copy, no re-upload); Re-record path: new file replaces (old file deleted); Delete-button path: recording gone, final submit stores no media.
6. "Save & Continue" saves and advances; on the last question it saves then shows thank-you.
7. Final submit → exactly ONE submission row for the attempt, now `final` with `submission_date` set; reopen: fresh empty form.
8. Interval still enforced exactly as before (an in-progress draft never blocks or unlocks; only finals do).
9. Without JS: pre-filled text/Likert/Range/dt values submit correctly via the classic form POST.
10. Two tabs, same browser: tab A final-submits; tab B's next autosave gets the 409 'stale' → gentle "no longer available" notice, no data corruption, no new in-progress row created.

- [x] **Step 6: Re-run server tests + commit**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2` → all PASS.

```bash
git add templates/promapp/questionnaire_response.html
git commit -m "feat(drafts): prefill + rule-checked resume + multipart autosave with attempt tracking"
```

### Task 6: "In progress — resume" badge in the patient's questionnaire list

**Files:**
- Modify: `promapp/views.py` — `MyQuestionnaireListView.get_context_data` (~line 2123)
- Modify: `templates/promapp/my_questionnaire_list.html`
- Test: `promapp/tests/test_questionnaire_drafts.py` (append class)

**Interfaces:**
- Consumes: Task 1 state field.
- Produces: `pq.in_progress` (the in-progress `QuestionnaireSubmission` or `None`) on every `PatientQuestionnaire` in the list context; template renders the badge. The list's existing `last_submission`/`can_answer` logic already reads finals only after Task 2 — a draft never marks a schedule "completed" and never blocks answering. **User-visible guarantee:** when an incomplete draft exists, the list card says "In progress / last saved …" and the primary button reads **"Resume answering"** (not "Answer Questionnaire") — and clicking it can never start a new submission, because `QuestionnaireResponseView.post` finalizes the existing in-progress row (Task 4) instead of creating a second one (also enforced by the partial unique constraint).

- [x] **Step 1: Write the failing tests**

Append:

```python
@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class DraftListBadgeTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'list', grant_perms=True)
        self.q = make_questionnaire('List')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q, display_questionnaire=True)
        self.client.force_login(self.patient.user)

    def _submission(self, state):
        from promapp.models import QuestionnaireSubmission
        kwargs = dict(patient=self.patient, patient_questionnaire=self.pq)
        if state == SubmissionStateChoices.FINAL:
            kwargs.update(submission_state=state, submission_date='2026-06-01 10:00:00')
        return QuestionnaireSubmission.objects.create(**kwargs)

    def test_in_progress_shown(self):
        self._submission(SubmissionStateChoices.IN_PROGRESS)
        r = self.client.get(reverse('my_questionnaire_list'))
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(r.context['patient_questionnaires'][0].in_progress)

    def test_final_only_shows_nothing(self):
        self._submission(SubmissionStateChoices.FINAL)
        r = self.client.get(reverse('my_questionnaire_list'))
        self.assertIsNone(r.context['patient_questionnaires'][0].in_progress)

    def test_final_submission_still_drives_can_answer(self):
        q2 = make_questionnaire('ListInt', answer_interval=3600)
        pq2 = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=q2, display_questionnaire=True)
        from promapp.models import QuestionnaireSubmission
        QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=pq2,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-22 00:00:00')
        r = self.client.get(reverse('my_questionnaire_list'))
        pq = [p for p in r.context['patient_questionnaires'] if p.id == pq2.id][0]
        self.assertFalse(pq.can_answer)  # interval from the FINAL only
        self.assertIsNone(pq.in_progress)
```

- [x] **Step 2: Run to verify failures, then implement.**

In `MyQuestionnaireListView.get_context_data`, after `context['patient'] = ...` (~line 2126), add:

```python
        # Attach any in-progress (draft) submission so the template can show
        # a "resume" state. Drafts never affect can_answer (finals-only).
        in_progress = {
            s.patient_questionnaire_id: s
            for s in QuestionnaireSubmission.objects.filter(
                patient__user=self.request.user,
                patient_questionnaire__in=[
                    pq.id for pq in context['patient_questionnaires']],
                submission_state=SubmissionStateChoices.IN_PROGRESS,
            ).select_related('current_question')
        }
        for pq in context['patient_questionnaires']:
            pq.in_progress = in_progress.get(pq.id)
```

- [x] **Step 3: Template change** (`templates/promapp/my_questionnaire_list.html`)

Next to the questionnaire title (card around line 64, after the `<h2>`), add:

```html
                {% if pq.in_progress %}
                <div class="mt-2 flex items-center gap-2">
                  <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-300">
                    {% translate "In progress" %}
                  </span>
                  <span class="text-xs text-gray-500">{% translate "Last saved" %} {{ pq.in_progress.modified_date|timesince }} {% translate "ago" %}</span>
                </div>
                {% endif %}
```

And where the existing "Answer Questionnaire" action button is rendered for `pq.can_answer` (template lines ~97–103 — there are two label variants of the same button; change both), make the label state-aware: **when `pq.in_progress` exists the button must read "Resume answering"** (same `questionnaire_response` URL — do NOT point it anywhere else, do NOT add a "start over" path):

```html
              {% if pq.can_answer %}
              <a href="{% url 'questionnaire_response' pq.id %}" class="inline-block {% if pq.in_progress %}bg-amber-600 hover:bg-amber-700{% else %}bg-green-600 hover:bg-green-700{% endif %} text-white text-sm font-semibold py-1.5 px-3 rounded transition-colors">
                {% if pq.in_progress %}{% translate "Resume answering" %}{% else %}{% translate "Answer Questionnaire" %}{% endif %}
              </a>
              {% endif %}
```

(If the card already has a single primary answer button when `pq.can_answer`, apply the same conditional label/style there instead of adding a second button. When `pq.can_answer` is False, show the badge without a link. Note for the implementer: the consolidated schedule rows' "Answer" links (~line 171) can use the same label logic if they point at the same PQ; otherwise leave them.)

- [x] **Step 4: Run tests, commit**

```bash
venv/bin/python manage.py test promapp.tests.test_questionnaire_drafts -v 2
git add promapp/views.py templates/promapp/my_questionnaire_list.html promapp/tests/test_questionnaire_drafts.py
git commit -m "feat(drafts): show in-progress/resume state in patient questionnaire list"
```

---

### Task 7: Full regression + manual E2E sign-off

- [ ] **Step 1: Full test suite**

Run: `venv/bin/python manage.py test promapp patientapp -v 1`
Expected: all PASS — in particular the existing `test_temporal_responses.py`, `test_legacy_time_responses.py` (unchanged final-submit behaviour, same one-row-per-item invariant), scoring tests, and any export tests.

- [ ] **Step 2: Manual E2E sign-off** (two browser sessions, different "devices")

Execute the Step 5 checklist of Task 5, plus:
1. Staff (provider account) enters a final submission for the same patient + questionnaire → the patient's in-progress row is **untouched** (coexists as a sibling row; staff never sees it in their flows); patient's next cycle resumes their own in-progress answers; staff submission rows complete and scored as before.
2. List view: "In progress" badge while a draft exists (with "last saved … ago"); the primary button reads **"Resume answering"** (amber) instead of "Answer Questionnaire"; clicking it resumes — verify in the DB that the eventual final submit produced exactly ONE submission row for the attempt, never two; "Resume" only when answerable; a draft never marks a scheduled assessment "completed".
3. Abandoned attempt: patient leaves mid-draft → the in-progress row + any recorded files persist (agreed design: valuable data, NOT pruned); visible in admin with the `In progress (draft)` state filter; the admin cannot edit `submission_state` (read-only).
4. Interval: patient saves a draft; staff records a final submission (interval > 0) → patient's autosaves get 409 `not_available` (no corruption); after the interval elapses, resume works and finalization produces a second, separate final submission.
5. Non-JS fallback: pre-filled draft (text/Likert/Range/dt) submits correctly via the classic form POST; a kept draft recording requires JS to keep (media answers require JS to submit anything today — no regression).
6. **Preview/plot system:** create a recognizable in-progress draft, then open `prom_review` (screen + **print preview** `prom_review_print`), the construct/composite/item plot views, the patient portal and statistics — the draft's values must appear in NONE of them; only finals render.
7. **REDCap UI:** project dashboard, patient-ids, match-submissions and export screens count/export finals only (verify the Task 2 tests + a manual CSV download + dashboard counts with a draft present).
8. **Finalization trigger audit:** run the Task 2 finalization grep gate — the only writers of `FINAL` are the two submit-button paths; confirm via the test suite that autosave never flips state.
9. **Resume UX:** opening a partially filled questionnaire lands directly on the last answered question (no clicking through old answers); Back/Next still edit earlier answers; the autosave indicator is always visible ("Saving…" / "Auto-saved HH:MM"); **Start over** discards the draft (confirm dialog → clean form → fresh attempt, old row + files gone from DB).

- [ ] **Step 3: i18n + final commit**

```bash
venv/bin/python manage.py makemessages -l en   # (or match the project's existing i18n workflow)
git add -A
git commit -m "chore(drafts): i18n pass and final cleanup"
```

---

## Edge Cases (design notes for the executor)

| Case | Handling |
|---|---|
| Autosave in flight when final submit commits | `attempt_id` mismatch after the state flip → 409 `stale`; client stops silently. Interval (finals-only) is the second layer. Residual: interval=0 + page rendered with no draft + cross-tab finalization + a delayed *first* autosave can start a new in-progress row — accepted (rare combination); the client `submissionFinalized` flag is the primary defense |
| Resume position is rule-hidden now | `initialShow()` re-evaluates rules from the saved index; advances to first visible question or thank-you (Task 5 Step 4i) |
| Stale draft after questionnaire definition change (items added/removed) | Prefill/autosave iterate current items only; missing ids simply not rendered/re-saved; extra historical rows are harmless (finalization upserts current items) |
| Two devices saving concurrently | Same in-progress row, last-write-wins per field/file; `modified_date` shown in UI; partial unique constraint prevents a second in-progress row (create race → IntegrityError → retry with get) |
| Kept draft recording on final submit (other device) | Existing file kept as-is (same `QuestionnaireItemResponse` row — no copy, no re-upload) |
| Re-recorded answer | New upload wins; old file explicitly deleted (replace paths in Tasks 3 and 4) |
| Patient deletes a saved recording | `media_cleared_<id>` sentinel in autosave AND final submit; deletes file + row / stores no media |
| Unchanged large recording across autosaves | File identity (name+size+lastModified) — never re-uploaded |
| Interval elapses / PQ hidden / staff user hits draft URL | 409 `not_available` / 404 / 404 respectively (Task 3 guards) |
| Abandoned attempts (rows + files) | KEPT by design (valuable data); visible in admin via the state filter; no prune job |
| Stale draft the patient no longer wants | "Start over" on the resume screen (Task 5 4l) → `discard_questionnaire_draft` deletes the in-progress row + media files; idempotent; finals never touched — the only patient-side deletion path |
| Rules (skip-logic) | Unchanged: seeded `responses` object (incl. media sentinels) feeds the existing `evaluate_question_rules` endpoint |
| Score calculation / REDCap / CSV export | Finals-only everywhere: `final_submissions()` at every production read-site (Task 2) + state guard in the scoring signal + explicit once-only `calculate_scores_for_submission()` at finalization |
| Staff entry | Creates `final` directly with the chosen `submission_date`; never reads/writes in-progress rows (Task 1 Step 4) |
| Two open tabs, one finalizes | Other tab's autosave: 409 'stale' → gentle "no longer available" notice, autosave stops; shared tabs use the same in-progress row via `attempt_id` |
| CSRF | Default middleware; `csrfmiddlewaretoken` in the FormData body + `X-CSRFToken` header |
| Pre-existing quirk (out of scope) | Unanswered Range slider submits the `min` value (browser reports a value for `input[type=range]`) — today's behaviour; do not "fix" inside this feature |

## Self-Review Notes

- Spec coverage (v3, re-audited 2026-07-22): per-question save into the existing models (Tasks 3+5), cross-device resume incl. media (Tasks 4+5), scores computed exactly once on the state→final transition (Tasks 1+4), `submission_date` only at finalization (Task 1), **complete** finals-only read-site audit with verified line numbers — promapp StatisticsView/CSV/dashboard (incl. the global `answered_counts_by_sub` aggregation at 2439), patientapp `prom_review` + print preview + all three plot views + `patient_portal` + `patient_list`, and all six REDCap dashboard/match/export functions + celery tasks (Task 2), staff path creates finals directly and never touches drafts (Task 1 Step 4), drafts fully visible through the FK everywhere (default manager unchanged; admin state filter, state read-only), **finalization only on the submit-button click** (global constraint + grep gate), **Answer/Resume never starts a new submission** (Task 6 label + Task 4 finalize-or-create + partial unique), abandoned data retained (no prune), patient **start-over/discard** of their own draft (`discard_questionnaire_draft`, idempotent, finals untouched), **resume UX** (lands on the last answered question, visible autosave indicator, back-navigation unchanged, Task 4/5), media on the existing `response_media` with explicit old-file deletion on replace, race closed via `attempt_id` + interval.
- Templates/preview audit conclusion: no template queries the database directly — all submission-consuming templates (`prom_review*.html`, statistics, `patient_portal.html`, `redcap_*.html`, `my_questionnaire_list.html`, both response templates) are context-driven, so the view-layer fixes in Task 2 fully cover the preview/print system; the only template edits are Task 5 (response screen) and Task 6 (list label).
- Invariant preserved: final submissions keep today's one-row-per-item shape (unanswered items get None rows at finalization), so downstream consumers of `QuestionnaireItemResponse` (REDCap mapping, CSV, plots) see the exact same shape as before.
- Naming consistency: `SubmissionStateChoices` (`in_progress`/`final`), `final_submissions()` (the only sanctioned finals-only accessor), `check_questionnaire_interval` (module fn), `save_questionnaire_draft` (URL), `attempt_id` (client field + response key), `draft_data`/`draft_value`/`draft_media_url`/`draft_media_type` (context), `draft_data_json` (script element id), `pq.in_progress` (list context), `submission_state`/`current_question` (model fields).
- Accepted limitations: media keep/replace/delete requires JS (media answers already require JS to submit); `beforeunload` sync save is best-effort; the interval=0 cross-tab first-autosave residual (table above); an in-progress row with all items answered is still a draft until the patient hits final submit (by design — only the submit transition scores).
