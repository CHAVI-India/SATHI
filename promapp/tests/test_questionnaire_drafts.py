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
