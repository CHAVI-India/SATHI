"""
Tests for partially-filled questionnaire responses (drafts, v3 design:
submission_state on QuestionnaireSubmission).

Implements the test surface of docs/QUESTIONNAIRE_DRAFT_RESPONSES_PLAN.md (v3).
"""
import json
import os

from django.db import transaction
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
            codename__in=PATIENT_PERMS,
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
            with transaction.atomic():  # nested savepoint keeps the test tx usable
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
        # One numeric item with a construct scale + equation so a score has
        # somewhere to go (same fixture pattern as
        # promapp/tests/test_temporal_responses.py ConstructScoreExclusionTests).
        from promapp.models import ConstructScale
        item = Item.objects.create(name='Q1', response_type=ResponseTypeChoices.NUMBER,
                                   item_number=1)
        self.construct = ConstructScale.objects.create(name='C1', minimum_number_of_items=1)
        item.construct_scale.add(self.construct)
        self.construct.scale_equation = '{q1}'
        self.construct.save()
        self.qi = QuestionnaireItem.objects.create(
            questionnaire=self.q, item=item, question_number=1)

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
        # (count == item count => signal fires; guard passes because final)
        from promapp.models import (QuestionnaireItemResponse,
                                    QuestionnaireConstructScore)
        sub = self._submission(SubmissionStateChoices.FINAL)
        QuestionnaireItemResponse.objects.create(
            questionnaire_submission=sub, questionnaire_item=self.qi,
            response_value='3')
        self.assertTrue(
            QuestionnaireConstructScore.objects.filter(
                questionnaire_submission=sub,
                construct=self.construct).exists())


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class IntervalFinalsOnlyTests(TestCase):
    """check_questionnaire_interval counts finals only: an in-progress draft
    never blocks answering, never starts the interval clock."""

    def setUp(self):
        from promapp.models import QuestionnaireSubmission
        self.QS = QuestionnaireSubmission
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'interval')
        # interval = 1 hour
        self.q = make_questionnaire('Interval', answer_interval=3600)
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )

    def test_draft_does_not_lock_interval(self):
        from promapp.views import check_questionnaire_interval
        self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq)
        can_answer, next_available = check_questionnaire_interval(self.pq)
        self.assertTrue(can_answer)
        self.assertIsNone(next_available)

    def test_final_locks_interval(self):
        from promapp.views import check_questionnaire_interval
        self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-22 00:00:00')
        can_answer, next_available = check_questionnaire_interval(self.pq)
        # interval is 1h; if the final is 'now-ish' it may or may not have
        # elapsed, so just assert the mechanics: a *recent* final blocks.
        self.QS.objects.all().delete()
        from django.utils import timezone
        self.QS.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date=timezone.now())
        can_answer, next_available = check_questionnaire_interval(self.pq)
        self.assertFalse(can_answer)
        self.assertIsNotNone(next_available)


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

    def _post(self, values=None, files=None, attempt_id=None):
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
        from promapp.models import QuestionnaireItemResponse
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
        from django.utils import timezone
        q2 = make_questionnaire('Lock', answer_interval=3600)
        pq2 = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=q2, display_questionnaire=True)
        from promapp.models import QuestionnaireSubmission
        QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=pq2,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date=timezone.now() - timezone.timedelta(seconds=60))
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
        # AJAX (in-page start-over) keeps the JSON contract
        r = self.client.post(url, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()['discarded'])
        self.assertFalse(QuestionnaireSubmission.objects.filter(pk=sub.pk).exists())
        self.assertFalse(default_storage.exists(row.response_media.name))

    def test_discard_is_idempotent_when_no_draft(self):
        url = reverse('discard_questionnaire_draft', args=[self.pq.id])
        r = self.client.post(url, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['discarded'])

    def test_discard_never_touches_final_rows(self):
        from promapp.models import QuestionnaireSubmission
        final = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-07-01 10:00:00')
        url = reverse('discard_questionnaire_draft', args=[self.pq.id])
        r = self.client.post(url, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(QuestionnaireSubmission.objects.filter(pk=final.pk).exists())

    def test_discard_form_post_redirects_to_fresh_response_page(self):
        from promapp.models import QuestionnaireSubmission
        # The "Answer New Questionnaire" button on the list page is a plain
        # form POST: after discarding the draft it redirects to a fresh
        # attempt of THIS questionnaire (?fresh= nonce defeats the browser
        # back/forward cache instead of returning to the list page).
        sub = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            user_submitting_questionnaire=self.patient.user)
        url = reverse('discard_questionnaire_draft', args=[self.pq.id])
        r = self.client.post(url)
        self.assertEqual(r.status_code, 302)
        expected = reverse('questionnaire_response', args=[self.pq.id])
        self.assertTrue(r.headers['Location'].startswith(expected + '?fresh='))
        self.assertFalse(QuestionnaireSubmission.objects.filter(pk=sub.pk).exists())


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
        # qi1 (idx 0) and the media item (idx 2) -> 2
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
        from promapp.models import QuestionnaireItemResponse, QuestionnaireSubmission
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
        self.assertFalse(row.response_media)  # row kept, media cleared


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class DraftListViewTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(name='Inst')
        self.patient = make_patient(self.institution, 'list', grant_perms=True)
        self.q = make_questionnaire('List')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True,
        )
        self.url = reverse('my_questionnaire_list')
        self.client.force_login(self.patient.user)

    def test_list_exposes_in_progress_draft(self):
        from promapp.models import QuestionnaireSubmission
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        pq = r.context['patient_questionnaires'][0]
        self.assertIsNone(pq.in_progress)
        self.assertTrue(pq.can_answer)
        sub = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        pq = r.context['patient_questionnaires'][0]
        self.assertEqual(pq.in_progress.id, sub.id)
        html = r.content.decode()
        self.assertIn('In progress', html)        # badge
        self.assertIn('Resume answering', html)  # state-aware button label
        # a draft never blocks answering
        self.assertTrue(pq.can_answer)
