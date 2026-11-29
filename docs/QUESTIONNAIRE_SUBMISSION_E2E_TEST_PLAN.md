# Questionnaire Submission E2E Test Suite — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A complete end-to-end test suite that builds a realistic PROM instrument (construct scales, items of every response type, skip-logic rules, scoring formulae, a composite score) and drives the real patient-facing UI (views, templates, forms, signals) through the Django test client — verifying submissions, stored responses, media files, skip behaviour, score computation, validation failures, draft→final, and interval lockout.

**Architecture:** One self-contained test module, `promapp/tests/test_questionnaire_submission_e2e.py`. A shared `E2EBase(TestCase)` builds the full instrument fixture per test (DB rollback between tests). "UI" means the real `QuestionnaireResponseView` GET/POST + `questionnaire_response.html` + `QuestionnaireResponseForm` + the scoring signals — no JS is executed; where the UI delegates to endpoints (skip-rule evaluation, draft autosave) the tests call those exact endpoints the same way the template's JavaScript does.

**Tech Stack:** Django 6.1 test client, `SimpleUploadedFile`, `reverse()`, factories imported from `promapp/tests/test_questionnaire_drafts.py` (`TEST_ENCRYPTION_KEY`, `make_patient`).

**Spec:** `docs/QUESTIONNAIRE_DRAFT_RESPONSES_PLAN.md` (draft/final state machine that the suite must not regress), `promapp/equation_validation_rules.lark` (equation grammar), `templates/promapp/questionnaire_response.html` (form field naming, lines 45, 218-228, 395, 537, 580-628).

## Global Constraints

- Every test class in the module uses:
  `@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY, MEDIA_ROOT=E2E_MEDIA_ROOT)`
  where `E2E_MEDIA_ROOT = tempfile.mkdtemp(prefix='chavi_e2e_media_')` (module-level constant).
- URLs are always built with `reverse()` (handles the locale prefix):
  `reverse('questionnaire_response', args=[pq.id])`, `reverse('my_questionnaire_list')`,
  `reverse('save_questionnaire_draft', args=[pq.id])`,
  `reverse('evaluate_question_rules', args=[qi.id])`, `reverse('patient_portal')`.
- Login with `self.client.force_login(self.patient.user)`; the fixture patient is created with
  `make_patient(institution, 'e2e', grant_perms=True)` (grants `promapp.view_patientquestionnaire`,
  `promapp.add_questionnaireitemresponse`, `promapp.add_questionnairesubmission`).
- UI form field names (exactly as `questionnaire_response.html` submits them):
  - non-media answer: `response_<QuestionnaireItem.id>`
  - media upload: `response_media_<QuestionnaireItem.id>` (file)
  - media clear sentinel: `media_cleared_<QuestionnaireItem.id>` = `'1'`
  - temporal component boxes: `response_<id>_day`, `_month`, `_year`, `_hour`, `_minute`, `_second`
    (the hidden combined field `response_<id>` is left empty; the server assembles the parts).
- Canonical stored `response_value` formats (via `serialize_response_value`, `promapp/forms.py:544`):
  date `YYYY-MM-DD`, time `HH:MM:SS`, datetime `YYYY-MM-DD HH:MM:SS`, unanswered/skipped = `None`.
  **Number** and **Range** items use `IntegerField` in the form → stored as plain integer strings
  (`'1'`, `'4'`). **Likert** options carry `option_value` as `Decimal(10,2)` in the DB; Django's
  `ChoiceField.validate_value` compares `str(value) == str(choice)`, so the form POSTs (and stores)
  the *stringified decimal* — `'2.00'`, not `'2'`. The answer page renders `value="2.00"` and the
  Range slider `min="0.00" max="10.00" step="1.00"`. Score equations parse everything back with
  `float()`, so the math is unaffected.
- Scoring invariant: scores are computed **exactly once**, only when the submission transitions
  to `final`. An `in_progress` submission must never produce `QuestionnaireConstructScore` rows.
- Happy-path expected values for the shared fixture (reused by many tasks — derive them, do not re-guess):
  - Construct A "Pain construct", equation `({q1} + {q2} + {q3}) / 3`, min 3 items.
    Happy path answers q1=2, q2=3, q3=1 → **A = 2.00** (items: 4 total, q4 skipped →
    `items_answered=3`, `items_not_answered=1`).
  - Construct B "Mood construct", equation `(({q1} + {q2}) / 20) * 100`, min 2 items.
    **`{qN}` references an item's `item_number` WITHIN the construct, not the
    questionnaire question number** — construct B's items are item_numbers 1-2.
    q5=4, q6=6 → **B = 50.00** (`items_answered=2`, `items_not_answered=0`).
  - Composite "E2E composite" (Average of A and B) → **26.00**.
  - Stored values for the happy path (exact strings, Task 4 asserts these):
    q1 `'2.00'`, q2 `'3.00'` (Likert), q3 `'1'` (Number), q4 `None` (skipped),
    q5 `'4'`, q6 `'6'` (Range), q7 `'feeling ok'` (Text), q8 `'2026-03-15'` (Date),
    q9 `'08:30:00'` (Time), q10 `'2026-03-15 09:15:00'` (DateTime), q11 media file only.
- Run command for the module: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e`
- Run a single class: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.<ClassName>`
- A full-suite regression check (must stay green, currently 269 tests):
  `venv/bin/python manage.py test promapp.tests patientapp.tests chaviprom`

---

## The shared instrument (fixture reference for every task)

Built by `E2EBase.setUp` (full code in Task 1). All later tasks consume these attributes:

| Attribute | What it is |
|---|---|
| `self.likert_0_4` | LikertScale, options: 0 Never, 1 Rarely, 2 Sometimes, 3 Often, 4 Always |
| `self.likert_yn` | LikertScale, options: 1 No, 2 Yes |
| `self.range_0_10` | RangeScale, min 0, max 10, increment 1 |
| `self.i1` … `self.i11` | `Item` objects (see table below) |
| `self.qi1` … `self.qi11` | `QuestionnaireItem` objects, `question_number` 1..11 |
| `self.construct_a` | ConstructScale "Pain construct", equation `({q1} + {q2} + {q3}) / 3`, `minimum_number_of_items=3` |
| `self.construct_b` | ConstructScale "Mood construct", equation `(({q1} + {q2}) / 20) * 100` (item_numbers 1-2 within the construct), `minimum_number_of_items=2` |
| `self.composite` | `CompositeConstructScaleScoring` "E2E composite", scales A+B, `scoring_type='Average'` |
| `self.questionnaire` | Questionnaire "E2E instrument", `questionnaire_order=1`, `questionnaire_answer_interval=0` |
| `self.rule_q4` | `QuestionnaireItemRule`: q4 visible when q2 `EQUALS` `'4'` |
| `self.patient` | Patient with the three patient permissions |
| `self.pq` | `PatientQuestionnaire` (display_questionnaire=True) |
| `self.url_response` | `reverse('questionnaire_response', args=[self.pq.id])` |

Items:

| # | Item name | response_type | scale | construct | item_number | flags |
|---|---|---|---|---|---|---|
| 1 | Pain severity right now | Likert | likert_0_4 | A | 1 | is_required=True |
| 2 | How often do you have pain? | Likert | likert_0_4 | A | 2 | — |
| 3 | Hours per day affected by pain | Number | — | A | 3 | — |
| 4 | Would you recommend this treatment to others? | Likert | likert_yn | A | 4 | hidden by `self.rule_q4` |
| 5 | Mood today (0-10) | Range | range_0_10 | B | 1 | — |
| 6 | Mood this week (0-10) | Range | range_0_10 | B | 2 | — |
| 7 | Describe your pain | Text | — | — | — | — |
| 8 | Date of your last flare-up | Date | — | — | — | — |
| 9 | Time you took your medication | Time | — | — | — | — |
| 10 | Date and time of your last visit | DateTime | — | — | — | — |
| 11 | Voice note about your mood | Media | — | — | — | — |

Construction order note: `ConstructScale.save()` validates `scale_equation` against the
item_numbers of items already linked to the construct, so constructs are created **first
with no equation**, items are created and linked via `item.construct_scale.add(construct)`,
then `construct.scale_equation` / `minimum_number_of_items` are set and `save()` is called
again to run validation.

---

### Task 1: Fixture factory + sanity smoke

**Files:**
- Create: `promapp/tests/test_questionnaire_submission_e2e.py`

**Interfaces:**
- Consumes: `promapp.tests.test_questionnaire_drafts.TEST_ENCRYPTION_KEY`, `make_patient(institution, tag, grant_perms=False)`
- Produces: module constants `E2E_MEDIA_ROOT`, `E2E_OVERRIDE` (dict for `@override_settings`); class `E2EBase(TestCase)` with the attributes in the "shared instrument" table; class `FixtureSanityTests` (all later tasks inherit `E2EBase`).

- [ ] **Step 1: Write the module header, constants, and `E2EBase`**

```python
"""
End-to-end tests for the patient questionnaire submission UI.

Builds a full instrument (construct scales, items of every response type,
skip-logic rules, scoring formulae, a composite score) and drives the real
patient-facing pages through the Django test client: the GET answer page,
the POST finalization, the evaluate-rules endpoint the UI's JS calls, and
the draft autosave endpoint.

JS is not executed; every assertion is against what the UI's form submits
and what the server stores/computes. See
docs/QUESTIONNAIRE_SUBMISSION_E2E_TEST_PLAN.md for the shared fixture and
expected values.
"""
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from promapp.models import (
    CompositeConstructScaleScoring,
    ConstructScale,
    Item,
    LikertScale,
    LikertScaleResponseOption,
    PatientQuestionnaire,
    Questionnaire,
    QuestionnaireConstructScore,
    QuestionnaireConstructScoreComposite,
    QuestionnaireItem,
    QuestionnaireItemResponse,
    QuestionnaireItemRule,
    QuestionnaireSubmission,
    ResponseTypeChoices,
    SubmissionStateChoices,
)
from promapp.tests.test_questionnaire_drafts import (
    TEST_ENCRYPTION_KEY,
    make_patient,
)
from patientapp.models import Institution

# Media written by these tests goes to a throwaway dir, never the repo.
E2E_MEDIA_ROOT = tempfile.mkdtemp(prefix='chavi_e2e_media_')
E2E_OVERRIDE = {
    'FIELD_ENCRYPTION_KEY': TEST_ENCRYPTION_KEY,
    'MEDIA_ROOT': E2E_MEDIA_ROOT,
}


def make_likert(name, pairs):
    """pairs: iterable of (option_value, option_text, option_order)."""
    scale = LikertScale.objects.create(likert_scale_name=name)
    for value, text, order in pairs:
        LikertScaleResponseOption.objects.create(
            likert_scale=scale, option_text=text,
            option_value=value, option_order=order,
        )
    return scale


def make_item(name, response_type, item_number=None, construct=None, **kwargs):
    item = Item.objects.create(
        name=name,
        response_type=response_type,
        item_number=item_number,
        **kwargs,
    )
    if construct is not None:
        item.construct_scale.add(construct)
    return item


@override_settings(**E2E_OVERRIDE)
class E2EBase(TestCase):
    """Shared fixture: a full instrument + patient (see plan doc table)."""

    def _build_instrument(self):
        # --- scales -------------------------------------------------------
        self.likert_0_4 = make_likert('0-4', [
            (0, 'Never', 1), (1, 'Rarely', 2), (2, 'Sometimes', 3),
            (3, 'Often', 4), (4, 'Always', 5),
        ])
        self.likert_yn = make_likert('Yes/No', [
            (1, 'No', 1), (2, 'Yes', 2),
        ])
        self.range_0_10 = RangeScale.objects.create(
            range_scale_name='0-10 NRS',
            min_value=0, max_value=10, increment=1,
        )

        # --- constructs (equation set AFTER items are linked, because
        #     ConstructScale.save() validates {qN} refs against linked items)
        self.construct_a = ConstructScale.objects.create(
            name='Pain construct', instrument_name='E2E instrument')
        self.construct_b = ConstructScale.objects.create(
            name='Mood construct', instrument_name='E2E instrument')

        # --- items ---------------------------------------------------------
        self.i1 = make_item('Pain severity right now', 'Likert',
                            item_number=1, construct=self.construct_a,
                            likert_response=self.likert_0_4, is_required=True)
        self.i2 = make_item('How often do you have pain?', 'Likert',
                            item_number=2, construct=self.construct_a,
                            likert_response=self.likert_0_4)
        self.i3 = make_item('Hours per day affected by pain', 'Number',
                            item_number=3, construct=self.construct_a)
        self.i4 = make_item('Would you recommend this treatment to others?',
                            'Likert', item_number=4, construct=self.construct_a,
                            likert_response=self.likert_yn)
        self.i5 = make_item('Mood today (0-10)', 'Range',
                            item_number=1, construct=self.construct_b,
                            range_response=self.range_0_10)
        self.i6 = make_item('Mood this week (0-10)', 'Range',
                            item_number=2, construct=self.construct_b,
                            range_response=self.range_0_10)
        self.i7 = make_item('Describe your pain', 'Text')
        self.i8 = make_item('Date of your last flare-up', 'Date')
        self.i9 = make_item('Time you took your medication', 'Time')
        self.i10 = make_item('Date and time of your last visit', 'DateTime')
        self.i11 = make_item('Voice note about your mood', 'Media')

        # --- scoring formulae (now that items are linked) ------------------
        self.construct_a.scale_equation = '({q1} + {q2} + {q3}) / 3'
        self.construct_a.minimum_number_of_items = 3
        self.construct_a.save()
        self.construct_b.scale_equation = '(({q1} + {q2}) / 20) * 100'
        self.construct_b.minimum_number_of_items = 2
        self.construct_b.save()

        self.composite = CompositeConstructScaleScoring.objects.create(
            composite_construct_scale_name='E2E composite',
            scoring_type='Average',
        )
        self.composite.construct_scales.add(self.construct_a, self.construct_b)

        # --- questionnaire -------------------------------------------------
        self.questionnaire = Questionnaire.objects.create(
            name='E2E instrument',
            questionnaire_answer_interval=0,
            questionnaire_order=1,
        )
        self.qi1 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=1, item=self.i1)
        self.qi2 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=2, item=self.i2)
        self.qi3 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=3, item=self.i3)
        self.qi4 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=4, item=self.i4)
        self.qi5 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=5, item=self.i5)
        self.qi6 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=6, item=self.i6)
        self.qi7 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=7, item=self.i7)
        self.qi8 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=8, item=self.i8)
        self.qi9 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=9, item=self.i9)
        self.qi10 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=10, item=self.i10)
        self.qi11 = QuestionnaireItem.objects.create(
            questionnaire=self.questionnaire, question_number=11, item=self.i11)

        # --- skip-logic rule: q4 is only shown when q2 == '4' (Always) -----
        self.rule_q4 = QuestionnaireItemRule.objects.create(
            questionnaire_item=self.qi4,
            dependent_item=self.qi2,
            operator='EQUALS',
            comparison_value='4',
            rule_order=1,
        )

        # --- patient --------------------------------------------------------
        self.patient = make_patient(self.institution, 'e2e', grant_perms=True)
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.questionnaire,
            display_questionnaire=True,
        )
        self.url_response = reverse('questionnaire_response', args=[self.pq.id])

    def setUp(self):
        self.institution = Institution.objects.create(name='E2E Inst')
        self._build_instrument()
        self.client.force_login(self.patient.user)

    # convenience ---------------------------------------------------------
    def _responses(self, submission):
        """{str(qi.id): response_value} for one submission."""
        return {
            str(r.questionnaire_item_id): r.response_value
            for r in QuestionnaireItemResponse.objects.filter(
                questionnaire_submission=submission)
        }

    def _final_submission(self):
        return QuestionnaireSubmission.objects.get(
            patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
        )

    def _score(self, construct):
        return QuestionnaireConstructScore.objects.get(
            questionnaire_submission=self._final_submission(),
            construct=construct,
        )


def media_upload(name='note.mp4', content=b'fake-video-bytes'):
    return SimpleUploadedFile(name, content, content_type='video/mp4')
```

Also import `RangeScale` at the top of the module (add to the `promapp.models` import list shown above: `RangeScale`).

- [ ] **Step 2: Write the sanity smoke tests**

```python
class FixtureSanityTests(E2EBase):
    """The fixture itself is valid: equations validate, rules validate,
    the page renders."""

    def test_construct_equations_validate_on_save(self):
        # Re-saving runs ConstructScale.validate_scale_equation(); an invalid
        # {qN} reference or Lark syntax would raise here.
        self.construct_a.save()
        self.construct_b.save()

    def test_answer_page_renders_all_eleven_questions(self):
        r = self.client.get(self.url_response)
        self.assertEqual(r.status_code, 200)
        for item in (self.i1, self.i2, self.i3, self.i4, self.i5, self.i6,
                     self.i7, self.i8, self.i9, self.i10, self.i11):
            self.assertContains(r, item.name)

    def test_no_submission_exists_before_answering(self):
        self.assertFalse(
            QuestionnaireSubmission.objects.filter(
                patient_questionnaire=self.pq).exists())
```

- [ ] **Step 3: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e`
Expected: `Ran 3 tests ... OK`. If `make_item`/`Item.objects.create` raises on
`is_required` or a missing scale, check the `Item` model fields in
`promapp/models.py` (line ~538) and adjust kwargs — the table in the plan doc
is the source of truth for the fixture.

- [ ] **Step 4: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): full-instrument fixture + sanity smoke for submission UI tests"
```

---

### Task 2: Answer-page rendering (widgets, options, rule data, list card)

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1)
- Produces: `RenderTests` (no other task depends on it)

- [ ] **Step 1: Write the tests**

```python
class RenderTests(E2EBase):
    """GET /promapp/questionnaire/<pq>/response/ renders every widget type
    exactly as the UI expects it."""

    def _page(self):
        return self.client.get(self.url_response)

    def test_likert_options_render_with_numeric_values(self):
        html = self._page().content.decode()
        # 0-4 scale options carry their option_value (Decimal(10,2)) as the
        # input value — stringified decimal, e.g. value="2.00"
        for value in ('0.00', '1.00', '2.00', '3.00', '4.00'):
            self.assertIn(f'value="{value}"', html)
        # and the human labels are present
        for label in ('Never', 'Rarely', 'Sometimes', 'Often', 'Always',
                      'No', 'Yes'):
            self.assertIn(label, html)

    def test_range_input_carries_min_max_step(self):
        html = self._page().content.decode()
        self.assertIn(f'name="response_{self.qi5.id}"', html)
        self.assertIn('type="range"', html)
        # RangeScale min/max/increment are Decimal(10,2)
        self.assertIn('min="0.00"', html)
        self.assertIn('max="10.00"', html)

    def test_temporal_component_boxes_render(self):
        html = self._page().content.decode()
        # date parts for q8, time parts for q9, both for q10
        for part in ('day', 'month', 'year'):
            self.assertIn(f'name="response_{self.qi8.id}_{part}"', html)
        for part in ('hour', 'minute', 'second'):
            self.assertIn(f'name="response_{self.qi9.id}_{part}"', html)
            self.assertIn(f'name="response_{self.qi10.id}_{part}"', html)

    def test_media_recorder_block_renders(self):
        r = self._page()
        self.assertContains(r, f'response_media_{self.qi11.id}')

    def test_skip_rule_count_attached_to_q4(self):
        # questionnaire_response.html stamps data-rules on the question block
        r = self._page()
        self.assertContains(r, f'data-rules="1"')

    def test_list_page_shows_available_card(self):
        r = self.client.get(reverse('my_questionnaire_list'))
        self.assertContains(r, 'E2E instrument')
        self.assertContains(r, 'Available now')
        self.assertContains(r, self.url_response)
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.RenderTests`
Expected: `Ran 6 tests ... OK`. If `data-rules` is stamped differently
(see `templates/promapp/questionnaire_response.html` line ~67), assert on
the actual attribute value the template emits — the point is that the rule
metadata reaches the client.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): answer page renders all widget types, options, rule data, list card"
```

---

### Task 3: Skip-rule endpoint matrix (the endpoint the UI's JS calls)

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1)
- Produces: helper pattern `_rules(qi, responses)` used only within this task

- [ ] **Step 1: Write the tests**

```python
import json  # add to the module imports

class RuleEndpointTests(E2EBase):
    """POST /promapp/questionnaire/<qi>/evaluate-rules/ with a JSON body
    {dependent_qi_id: response_value} — the exact call the UI makes (see
    evaluateRules() in questionnaire_response.html)."""

    def _rules(self, qi, responses):
        return self.client.post(
            reverse('evaluate_question_rules', args=[qi.id]),
            data=json.dumps(responses),
            content_type='application/json',
        )

    def test_q4_hidden_when_q2_is_not_always(self):
        # the UI POSTs the option's stringified decimal value
        r = self._rules(self.qi4, {str(self.qi2.id): '3.00'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['should_show'])

    def test_q4_shown_when_q2_is_always(self):
        r = self._rules(self.qi4, {str(self.qi2.id): '4.00'})
        self.assertTrue(r.json()['should_show'])

    def test_q4_shown_when_dependent_is_unanswered(self):
        # No response for the dependent item -> rule is skipped -> shown.
        r = self._rules(self.qi4, {})
        self.assertTrue(r.json()['should_show'])

    def test_q1_with_no_rules_is_always_shown(self):
        r = self._rules(self.qi1, {})
        self.assertTrue(r.json()['should_show'])

    def test_unknown_item_id_rejected(self):
        # get_object_or_404 raises inside the view's try/except, which
        # converts any error (including Http404) to a 400 with an error key
        r = self._rules(QuestionnaireItem(id=uuid4()), {})
        self.assertEqual(r.status_code, 400)
        self.assertIn('error', r.json())
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.RuleEndpointTests`
Expected: `Ran 5 tests ... OK`.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): skip-rule endpoint matrix (hide/show/unanswered/no-rule/404)"
```

---

### Task 4: Happy-path full submission (the core E2E)

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase`, `media_upload` (Task 1)
- Produces: helper `_post_full_submission(**overrides)` used by Tasks 5-9

- [ ] **Step 1: Write the payload helper and the core test**

```python
class FullSubmissionTests(E2EBase):
    """POST the answer form exactly as the UI submits it (one multipart
    form, every field), and verify the whole downstream chain."""

    def _post_full_submission(self, **overrides):
        """Build the happy-path payload; overrides replaces field values."""
        q = {self.qi1.id: '2.00', self.qi2.id: '3.00', self.qi3.id: '1',
             self.qi4.id: '',            # hidden by rule (q2=3)
             self.qi5.id: '4', self.qi6.id: '6',
             self.qi7.id: 'feeling ok'}
        # temporal questions: hidden combined field empty + component boxes
        q[self.qi8.id] = ''
        q.update({f'{self.qi8.id}_{p}': v for p, v in
                  [('day', '15'), ('month', '03'), ('year', '2026')]})
        q[self.qi9.id] = ''
        q.update({f'{self.qi9.id}_{p}': v for p, v in
                  [('hour', '08'), ('minute', '30'), ('second', '')]})
        q[self.qi10.id] = ''
        q.update({f'{self.qi10.id}_{p}': v for p, v in
                  [('day', '15'), ('month', '03'), ('year', '2026'),
                   ('hour', '09'), ('minute', '15'), ('second', '')]})
        q.update(overrides)
        payload = {f'response_{qi_id}': value
                   for qi_id, value in q.items()}
        payload[f'response_media_{self.qi11.id}'] = media_upload()
        return self.client.post(self.url_response, payload)

    def test_full_submission_finalizes_and_computes_every_score(self):
        r = self._post_full_submission()
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers['Location'],
                         reverse('my_questionnaire_list'))

        # exactly one submission, final, dated
        sub = self._final_submission()
        self.assertEqual(
            QuestionnaireSubmission.objects.filter(
                patient_questionnaire=self.pq).count(), 1)
        self.assertIsNotNone(sub.submission_date)
        self.assertIsNone(sub.current_question)

        # one response row per item (11), canonical serializations
        values = self._responses(sub)
        self.assertEqual(len(values), 11)
        self.assertEqual(values[str(self.qi1.id)], '2.00')
        self.assertEqual(values[str(self.qi2.id)], '3.00')
        self.assertEqual(values[str(self.qi3.id)], '1')
        self.assertIsNone(values[str(self.qi4.id)])   # skipped
        self.assertEqual(values[str(self.qi5.id)], '4')
        self.assertEqual(values[str(self.qi6.id)], '6')
        self.assertEqual(values[str(self.qi7.id)], 'feeling ok')
        self.assertEqual(values[str(self.qi8.id)], '2026-03-15')
        self.assertEqual(values[str(self.qi9.id)], '08:30:00')
        self.assertEqual(values[str(self.qi10.id)], '2026-03-15 09:15:00')

        # media stored
        from django.core.files.storage import default_storage
        media_row = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=sub, questionnaire_item=self.qi11)
        self.assertIsNotNone(media_row.response_media)
        self.assertTrue(default_storage.exists(media_row.response_media.name))

        # construct A: (2 + 3 + 1) / 3 = 2.00, q4 skipped -> 1 unanswered
        score_a = self._score(self.construct_a)
        self.assertEqual(float(score_a.score), 2.00)
        self.assertEqual(score_a.items_answered, 3)
        self.assertEqual(score_a.items_not_answered, 1)
        self.assertIn('CALCULATION COMPLETED SUCCESSFULLY',
                      score_a.calculation_log)

        # construct B: ((4 + 6) / 20) * 100 = 50.00
        score_b = self._score(self.construct_b)
        self.assertEqual(float(score_b.score), 50.00)
        self.assertEqual(score_b.items_answered, 2)
        self.assertEqual(score_b.items_not_answered, 0)

        # composite: Average(2.00, 50.00) = 26.00
        comp = QuestionnaireConstructScoreComposite.objects.get(
            questionnaire_submission=sub,
            composite_construct_scale=self.composite)
        self.assertEqual(float(comp.score), 26.00)

        # scoring happened exactly once (no duplicate rows)
        self.assertEqual(
            QuestionnaireConstructScore.objects.filter(
                questionnaire_submission=sub).count(), 2)

    def test_list_shows_last_answered_after_submission(self):
        self._post_full_submission()
        r = self.client.get(reverse('my_questionnaire_list'))
        self.assertContains(r, 'E2E instrument')
        # a final submission exists -> the card shows the last-answered date
        self.assertContains(r, 'Last answered')
```

(Delete the accidental dead line `self.assertNotContains(...) if False else None` — keep only the two assertions in the comment block.)

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.FullSubmissionTests`
Expected: `Ran 2 tests ... OK`. If the redirect goes to a *next* questionnaire instead of the list, the fixture must have no other displayed questionnaires (it has none — check the assertion against `r.headers['Location']`).

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): happy-path full submission finalizes, stores all answers, computes A/B/composite scores"
```

---

### Task 5: Skip logic through the full answer→submit flow

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1); the payload pattern from Task 4 (re-implemented
  locally as `_post(values)` — a minimal payload with only the fields under
  test; all other items are absent, which the form treats as unanswered)
- Produces: `SkipLogicTests`

- [ ] **Step 1: Write the tests**

```python
class SkipLogicTests(E2EBase):
    """Skip behaviour end-to-end: the UI hides q4 unless q2 == '4'; the
    server stores whatever the form submits (skipped = absent/empty)."""

    def _post(self, values):
        payload = {f'response_{qi_id}': v for qi_id, v in values.items()}
        return self.client.post(self.url_response, payload)

    def test_skipped_item_stores_none_and_score_is_unchanged(self):
        # q2 = '3.00' (Often) -> q4 hidden -> UI would not send an answer for it
        r = self._post({self.qi1.id: '2.00', self.qi2.id: '3.00',
                        self.qi3.id: '1',
                        self.qi5.id: '4', self.qi6.id: '6'})
        self.assertEqual(r.status_code, 302)
        sub = self._final_submission()
        values = self._responses(sub)
        self.assertIsNone(values[str(self.qi4.id)])
        # score still (2+3+1)/3 = 2.00; the skipped item counts as unanswered
        score_a = self._score(self.construct_a)
        self.assertEqual(float(score_a.score), 2.00)
        self.assertEqual(score_a.items_not_answered, 1)

    def test_shown_item_answered_is_stored_and_counted(self):
        # q2 = '4.00' (Always) -> q4 visible -> answered '2.00' (Yes)
        r = self._post({self.qi1.id: '2.00', self.qi2.id: '4.00',
                        self.qi3.id: '1', self.qi4.id: '2.00',
                        self.qi5.id: '4', self.qi6.id: '6'})
        self.assertEqual(r.status_code, 302)
        values = self._responses(self._final_submission())
        self.assertEqual(values[str(self.qi4.id)], '2.00')
        # q4 is in construct A but not in its equation; q2 itself changed
        # 3 -> 4, so A = (2 + 4 + 1) / 3 = 2.33; all four items answered
        score_a = self._score(self.construct_a)
        self.assertEqual(float(score_a.score), 2.33)
        self.assertEqual(score_a.items_answered, 4)
        self.assertEqual(score_a.items_not_answered, 0)

    def test_server_does_not_enforce_skip_rules(self):
        # Documents current behaviour: if JS is off (or the client is
        # hand-crafted) and submits a value for a rule-hidden question, the
        # server stores it — skip logic is a presentation-layer concern.
        r = self._post({self.qi1.id: '2.00', self.qi2.id: '3.00',
                        self.qi3.id: '1',
                        self.qi4.id: '1.00'})  # q4 hidden (q2=3) but answered
        self.assertEqual(r.status_code, 302)
        values = self._responses(self._final_submission())
        self.assertEqual(values[str(self.qi4.id)], '1')
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.SkipLogicTests`
Expected: `Ran 3 tests ... OK`.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): skip logic through the full answer-to-submit flow"
```

---

### Task 6: Scoring edge cases driven through the UI

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1)
- Produces: `ScoringEdgeCasesTests`

- [ ] **Step 1: Write the tests**

```python
from decimal import Decimal  # add to the module imports

class ScoringEdgeCasesTests(E2EBase):
    """minimum_number_of_items, required items, and item_missing_value —
    all exercised through a real UI submission."""

    def _post(self, values):
        return self.client.post(self.url_response,
                                {f'response_{k}': v for k, v in values.items()})

    def test_minimum_items_not_met_produces_null_score(self):
        # only q1 answered -> construct A has 1 valid value < 3 minimum
        r = self._post({self.qi1.id: '2.00'})
        self.assertEqual(r.status_code, 302)
        sub = self._final_submission()
        score_a = QuestionnaireConstructScore.objects.get(
            questionnaire_submission=sub, construct=self.construct_a)
        self.assertIsNone(score_a.score)
        self.assertIn('CALCULATION FAILED: Insufficient valid responses',
                      score_a.calculation_log)
        # construct B also below its minimum (0 valid < 2)
        score_b = QuestionnaireConstructScore.objects.get(
            questionnaire_submission=sub, construct=self.construct_b)
        self.assertIsNone(score_b.score)
        # Both constructs were PROCESSED (score rows exist, score None), so
        # a composite row is created too; both missing components are
        # treated as 0 -> Average(0, 0) = 0.00. (Documented behaviour: the
        # composite is skipped only when NO construct score rows exist.)
        comp = QuestionnaireConstructScoreComposite.objects.get(
            questionnaire_submission=sub,
            composite_construct_scale=self.composite)
        self.assertEqual(float(comp.score), 0.00)
        self.assertIn('MISSING (using 0)', comp.calculation_log)

    def test_required_item_missing_blocks_score(self):
        # q1 is is_required and is left blank; q2/q3 answered -> A cannot score
        r = self._post({self.qi2.id: '3.00', self.qi3.id: '1',
                        self.qi5.id: '4', self.qi6.id: '6'})
        self.assertEqual(r.status_code, 302)
        sub = self._final_submission()
        score_a = QuestionnaireConstructScore.objects.get(
            questionnaire_submission=sub, construct=self.construct_a)
        self.assertIsNone(score_a.score)
        self.assertIn('REQUIRED - MISSING', score_a.calculation_log)
        # B is unaffected
        score_b = QuestionnaireConstructScore.objects.get(
            questionnaire_submission=sub, construct=self.construct_b)
        self.assertEqual(float(score_b.score), 50.00)
        # composite exists (A was processed) and treats the missing A score
        # as 0: Average(0, 50.00) = 25.00
        comp = QuestionnaireConstructScoreComposite.objects.get(
            questionnaire_submission=sub,
            composite_construct_scale=self.composite)
        self.assertEqual(float(comp.score), 25.00)

    def test_missing_value_substituted_into_equation(self):
        self.i3.item_missing_value = Decimal('0')
        self.i3.save()
        # q3 left blank -> missing value 0 substitutes in the equation
        r = self._post({self.qi1.id: '2.00', self.qi2.id: '3.00',
                        self.qi5.id: '4', self.qi6.id: '6'})
        self.assertEqual(r.status_code, 302)
        score_a = self._score(self.construct_a)
        self.assertEqual(float(score_a.score), 1.67)  # (2 + 3 + 0) / 3
        self.assertIn('missing value', score_a.calculation_log)
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.ScoringEdgeCasesTests`
Expected: `Ran 3 tests ... OK`. The composite `25.00` assertion encodes the
documented "missing construct scores are treated as 0" behaviour
(`calculate_composite_scores_for_submission`, `promapp/models.py:1589`). If
the observed behaviour differs, re-read that function and correct the
assertion to match the *documented* intent — do not paper over a regression.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): scoring edge cases (minimum items, required items, missing values, composite)"
```

---

### Task 7: Form validation failures through the UI

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1)
- Produces: `ValidationFailureTests`

- [ ] **Step 1: Write the tests**

```python
class ValidationFailureTests(E2EBase):
    """Invalid UI input re-renders the page (200, generic error message — the
    view does NOT render per-field errors) and MUST NOT create a submission
    or any score row."""

    ERROR_MSG = 'There was an error saving your responses. Please try again.'

    def _assert_rejected(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.ERROR_MSG)
        self.assertFalse(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=self.pq).exists())
        self.assertFalse(QuestionnaireConstructScore.objects.exists())

    def test_out_of_range_range_value_rejected(self):
        # q5 is a 0-10 Range; 11 violates the form's max_value
        self._assert_rejected(self.client.post(
            self.url_response, {f'response_{self.qi5.id}': '11'}))

    def test_non_numeric_number_value_rejected(self):
        self._assert_rejected(self.client.post(
            self.url_response, {f'response_{self.qi3.id}': 'abc'}))

    def test_invalid_likert_choice_rejected(self):
        # '3' is not a valid choice: the form compares str(value) == str(Decimal)
        self._assert_rejected(self.client.post(
            self.url_response, {f'response_{self.qi1.id}': '3'}))

    def test_incomplete_datetime_rejected(self):
        # date parts without a year -> assemble_temporal_from_parts errors
        payload = {
            f'response_{self.qi10.id}': '',
            f'response_{self.qi10.id}_day': '15',
            f'response_{self.qi10.id}_month': '03',
        }
        self._assert_rejected(self.client.post(self.url_response, payload))

    def test_invalid_calendar_date_rejected(self):
        payload = {
            f'response_{self.qi8.id}': '',
            f'response_{self.qi8.id}_day': '31',
            f'response_{self.qi8.id}_month': '02',
            f'response_{self.qi8.id}_year': '2026',
        }
        self._assert_rejected(self.client.post(self.url_response, payload))
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.ValidationFailureTests`
Expected: `Ran 5 tests ... OK`. The generic error message is the only
user-visible feedback for invalid input (the template does not render
per-field errors); if Django's exact wording ever changes, assert on a stable
fragment but keep the no-submission assertions unchanged.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): invalid UI input rejects without creating submissions or scores"
```

---

### Task 8: Draft autosave, then finalize through the UI

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1), `media_upload` (Task 1); the draft endpoint
  contract from `save_questionnaire_draft` (`promapp/views.py:3966`)
- Produces: `DraftToFinalTests`

- [ ] **Step 1: Write the tests**

```python
from django.core.files.storage import default_storage  # module import

class DraftToFinalTests(E2EBase):
    """Autosave (draft endpoint) + finalization (UI POST) on the SAME
    in-progress row; scoring exactly once; media lifecycle."""

    def _autosave(self, values=None, files=None, attempt_id=None):
        data = {'current_question': str(self.qi1.id)}
        data.update(values or {})
        if files:
            data.update(files)
        if attempt_id:
            data['attempt_id'] = attempt_id
        return self.client.post(
            reverse('save_questionnaire_draft', args=[self.pq.id]), data)

    def test_draft_then_ui_finalization_scores_exactly_once(self):
        r = self._autosave({f'response_{self.qi1.id}': '2.00',
                            f'response_{self.qi2.id}': '3.00'})
        payload = r.json()
        self.assertTrue(payload['ok'])
        attempt_id = payload['attempt_id']

        # draft state: in_progress, no date, and NO score rows
        draft = QuestionnaireSubmission.objects.get(id=attempt_id)
        self.assertEqual(draft.submission_state, 'in_progress')
        self.assertIsNone(draft.submission_date)
        self.assertFalse(QuestionnaireConstructScore.objects.exists())

        # the UI GET now shows the draft and resumes at the last answered q
        page = self.client.get(self.url_response)
        self.assertIsNotNone(page.context['draft'])
        draft_data = page.context['draft_data']
        self.assertEqual(draft_data['responses'].get(str(self.qi1.id)), '2.00')
        self.assertEqual(draft_data['resume_index'], 1)  # last answered = q2

        # finalize through the real UI form
        r = self.client.post(self.url_response, {
            f'response_{self.qi1.id}': '2.00',
            f'response_{self.qi2.id}': '3.00',
            f'response_{self.qi3.id}': '1',
            f'response_{self.qi5.id}': '4',
            f'response_{self.qi6.id}': '6',
        })
        self.assertEqual(r.status_code, 302)

        # the SAME row flipped to final — no second submission row
        self.assertEqual(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=self.pq).count(), 1)
        draft.refresh_from_db()
        self.assertEqual(draft.submission_state, 'final')
        self.assertIsNotNone(draft.submission_date)

        # exactly one score row per construct
        self.assertEqual(float(self._score(self.construct_a).score), 2.00)
        self.assertEqual(float(self._score(self.construct_b).score), 50.00)
        self.assertEqual(QuestionnaireConstructScore.objects.filter(
            questionnaire_submission=draft).count(), 2)

    def test_media_kept_when_finalized_without_reupload(self):
        r = self._autosave(files={
            f'response_media_{self.qi11.id}': media_upload('a.mp4', b'one')})
        attempt_id = r.json()['attempt_id']
        self.client.post(self.url_response, {f'response_{self.qi1.id}': '2.00'})
        row = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=QuestionnaireSubmission.objects.get(
                id=attempt_id),
            questionnaire_item=self.qi11)
        self.assertTrue(row.response_media.name.endswith('a.mp4'))
        self.assertTrue(default_storage.exists(row.response_media.name))

    def test_media_replaced_on_finalization_deletes_old_file(self):
        r = self._autosave(files={
            f'response_media_{self.qi11.id}': media_upload('a.mp4', b'one')})
        attempt_id = r.json()['attempt_id']
        draft = QuestionnaireSubmission.objects.get(id=attempt_id)
        old_name = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=draft,
            questionnaire_item=self.qi11).response_media.name
        self.assertTrue(default_storage.exists(old_name))
        r = self.client.post(self.url_response, {
            f'response_{self.qi1.id}': '2.00',
            f'response_media_{self.qi11.id}': media_upload('b.mp4', b'two'),
        })
        self.assertEqual(r.status_code, 302)
        row = QuestionnaireItemResponse.objects.get(
            questionnaire_submission=draft,
            questionnaire_item=self.qi11)
        self.assertTrue(row.response_media.name.endswith('b.mp4'))
        # the old draft file was explicitly deleted from storage
        self.assertFalse(default_storage.exists(old_name))

    def test_stale_autosave_after_finalization_is_rejected(self):
        r = self._autosave({f'response_{self.qi1.id}': '2.00'})
        attempt_id = r.json()['attempt_id']
        self.client.post(self.url_response, {f'response_{self.qi1.id}': '2.00'})
        r = self._autosave({f'response_{self.qi1.id}': '2.00'},
                           attempt_id=attempt_id)
        self.assertEqual(r.status_code, 409)  # stale attempt
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.DraftToFinalTests`
Expected: `Ran 4 tests ... OK`.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): draft autosave then UI finalization (single row, once-only scoring, media lifecycle, 409 stale)"
```

---

### Task 9: Interval lockout, re-availability, and post-submission UI

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (append)

**Interfaces:**
- Consumes: `E2EBase` (Task 1)
- Produces: `IntervalTests`, `PostSubmissionUiTests`

- [ ] **Step 1: Write the tests**

```python
from django.utils import timezone  # module import

class IntervalTests(E2EBase):
    """questionnaire_answer_interval: a final submission locks the
    questionnaire for the interval; in-progress rows never do."""

    def _set_interval(self, seconds):
        self.questionnaire.questionnaire_answer_interval = seconds
        self.questionnaire.save()

    def _submit_minimal(self):
        return self.client.post(self.url_response, {
            f'response_{self.qi1.id}': '2.00',
            f'response_{self.qi2.id}': '3.00',
            f'response_{self.qi3.id}': '1',
            f'response_{self.qi5.id}': '4',
            f'response_{self.qi6.id}': '6',
        })

    def test_answer_page_locked_after_final_submission(self):
        self._set_interval(4 * 86400)
        r = self._submit_minimal()
        self.assertEqual(r.status_code, 302)
        # while locked, dispatch bounces both GET and POST to the list
        # (no disabled-form page is rendered — see QuestionnaireResponseView.dispatch)
        page = self.client.get(self.url_response)
        self.assertEqual(page.status_code, 302)
        self.assertEqual(page.headers['Location'],
                         reverse('my_questionnaire_list'))
        post = self.client.post(self.url_response, {
            f'response_{self.qi1.id}': '2.00'})
        self.assertEqual(post.status_code, 302)
        self.assertEqual(post.headers['Location'],
                         reverse('my_questionnaire_list'))
        # nothing new was stored
        self.assertEqual(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=self.pq,
            submission_state='final').count(), 1)

    def test_list_shows_not_available_badge(self):
        self._set_interval(4 * 86400)
        self._submit_minimal()
        r = self.client.get(reverse('my_questionnaire_list'))
        self.assertContains(r, 'Not available')

    def test_draft_never_locks_the_questionnaire(self):
        self._set_interval(4 * 86400)
        # in-progress attempt only (no final)
        self.client.post(reverse('save_questionnaire_draft',
                                 args=[self.pq.id]),
                         {'current_question': str(self.qi1.id),
                          f'response_{self.qi1.id}': '2.00'})
        page = self.client.get(self.url_response)
        self.assertTrue(page.context['can_answer'])

    def test_reavailable_after_interval_elapsed(self):
        self._set_interval(4 * 86400)
        self._submit_minimal()
        sub = self._final_submission()
        sub.submission_date = timezone.now() - timezone.timedelta(
            seconds=4 * 86400 + 60)
        sub.save()
        page = self.client.get(self.url_response)
        self.assertTrue(page.context['can_answer'])

    def test_zero_interval_allows_immediate_second_submission(self):
        # fixture default interval = 0 -> a second final is allowed
        for _ in range(2):
            self.assertEqual(self._submit_minimal().status_code, 302)
        self.assertEqual(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=self.pq,
            submission_state='final').count(), 2)
        self.assertEqual(QuestionnaireConstructScore.objects.filter(
            questionnaire_submission__patient_questionnaire=self.pq,
            construct=self.construct_a).count(), 2)


class PostSubmissionUiTests(E2EBase):
    """After a final submission the patient can see their data."""

    def _submit_minimal(self):
        return self.client.post(self.url_response, {
            f'response_{self.qi1.id}': '2.00',
            f'response_{self.qi2.id}': '3.00',
            f'response_{self.qi3.id}': '1',
            f'response_{self.qi5.id}': '4',
            f'response_{self.qi6.id}': '6',
        })

    def test_portal_shows_response_history_after_submission(self):
        self._submit_minimal()
        r = self.client.get(reverse('patient_portal'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Response History')
        self.assertContains(r, 'E2E instrument')

    def test_answer_page_is_answerable_again_with_zero_interval(self):
        self._submit_minimal()
        page = self.client.get(self.url_response)
        self.assertTrue(page.context['can_answer'])
```

- [ ] **Step 2: Run the tests**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e.IntervalTests promapp.tests.test_questionnaire_submission_e2e.PostSubmissionUiTests`
Expected: `Ran 7 tests ... OK`.

- [ ] **Step 3: Commit**

```bash
git add promapp/tests/test_questionnaire_submission_e2e.py
git commit -m "test(e2e): interval lockout, draft-vs-final locking, re-availability, portal response history"
```

---

### Task 10: Full regression + suite documentation

**Files:**
- Modify: `promapp/tests/test_questionnaire_submission_e2e.py` (only if fixes needed)

**Interfaces:**
- Consumes: everything above
- Produces: a green full suite

- [ ] **Step 1: Run the new module end-to-end**

Run: `venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e`
Expected: `Ran 38 tests ... OK` (3 + 6 + 5 + 2 + 3 + 3 + 5 + 4 + 7).

- [ ] **Step 2: Run the whole project suite (no regressions in existing tests)**

Run: `venv/bin/python manage.py test promapp.tests patientapp.tests chaviprom`
Expected: all tests pass (the module adds 38 tests to the previous 269).

- [ ] **Step 3: Sanity-check test isolation**

Run the module a second time back-to-back:
`venv/bin/python manage.py test promapp.tests.test_questionnaire_submission_e2e`
Expected: same result (no leaked DB rows or stale media files affecting reruns —
`E2E_MEDIA_ROOT` is a fresh tempdir per process; DB rows roll back per test).

- [ ] **Step 4: Commit (only if Step 1-3 required fixes)**

```bash
git add -A promapp/tests/
git commit -m "test(e2e): stabilize submission E2E suite (isolation/final fixes)"
```

---

## Notes for the executor

- **Why `reverse()` and not raw paths:** the site serves locale-prefixed URLs
  (`/en-gb/promapp/...`); raw paths 302-redirect and would mask render
  assertions.
- **Why `MEDIA_ROOT` is overridden:** media answers are real files on disk;
  keeping them out of the repo's `media/` directory avoids test pollution.
- **Likert option values are `Decimal(10,2)`** in the DB (`option_value`); the
  template renders them as `value="2.00"`, the form POSTs that string, and the
  stored `response_value` is the stringified decimal (`'2.00'`). Number/Range
  items use `IntegerField` and store plain integers (`'1'`, `'4'`). Score
  equations parse everything back with `float()`.
- **Number items use `IntegerField` in the form** — non-numeric input is a
  form error, not a stored value.
- **Scoring is signal-guarded:** `trigger_score_calculation_on_response`
  (`promapp/models.py:1252`) fires only for `FINAL` submissions, and
  `QuestionnaireResponseView.post` calls `calculate_scores_for_submission`
  explicitly only when no score rows exist yet — the once-only invariant is
  asserted in Tasks 4 and 8.
- **Composite scores use the stored (rounded) component scores**, not the raw
  equation results: e.g. with A stored as 2.33 and B as 50.00, the Average
  composite is (2.33 + 50.00) / 2 = 26.165 — computed from the
  `QuestionnaireConstructScore.score` values (Decimal 10,2), verified by
  the calculation log.
- **Do not change production code to make a test pass** unless the test
  reveals a genuine bug; if it does, fix production code in a separate commit
  with a clear message describing the bug.
- **FileField has no `name` lookup** (`response_media__name__endswith` is a
  FieldError) — to assert file (non)existence, capture the stored name and
  use `default_storage.exists(name)`.
