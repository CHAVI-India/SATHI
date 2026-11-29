"""
Read-only JSON queries used by the browser (Playwright) E2E specs to assert
server-side state. Never writes anything.

Usage:
  manage.py e2e_browser_query --patient-questionnaire <pq_uuid>
  manage.py e2e_browser_query --submission <submission_uuid>
"""
import json

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from promapp.models import (
    PatientQuestionnaire,
    QuestionnaireConstructScore,
    QuestionnaireConstructScoreComposite,
    QuestionnaireItemResponse,
    QuestionnaireSubmission,
    SubmissionStateChoices,
)


class Command(BaseCommand):
    help = 'Read-only JSON queries for the browser E2E suite'

    def add_arguments(self, parser):
        parser.add_argument('--patient-questionnaire')
        parser.add_argument('--submission')

    def handle(self, *args, **opts):
        if opts['submission']:
            result = self.submission_report(opts['submission'])
        elif opts['patient_questionnaire']:
            result = self.patient_questionnaire_report(
                opts['patient_questionnaire'])
        else:
            self.stderr.write(
                'Provide --patient-questionnaire or --submission')
            raise SystemExit(2)
        self.stdout.write(json.dumps(result))

    @staticmethod
    def patient_questionnaire_report(pq_id):
        pq = PatientQuestionnaire.objects.get(pk=pq_id)
        finals = list(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=pq,
            submission_state=SubmissionStateChoices.FINAL
        ).order_by('submission_date'))
        in_progress = list(QuestionnaireSubmission.objects.filter(
            patient_questionnaire=pq,
            submission_state=SubmissionStateChoices.IN_PROGRESS))
        return {
            'final_count': len(finals),
            'in_progress_count': len(in_progress),
            'in_progress_ids': [str(s.id) for s in in_progress],
            'latest_final_id': str(finals[-1].id) if finals else None,
        }

    @staticmethod
    def submission_report(submission_id):
        sub = QuestionnaireSubmission.objects.get(pk=submission_id)
        responses = {}
        media = {}
        for row in QuestionnaireItemResponse.objects.filter(
                questionnaire_submission=sub):
            key = str(row.questionnaire_item_id)
            responses[key] = row.response_value
            if row.response_media:
                name = row.response_media.name
                exists = default_storage.exists(name)
                media[key] = {
                    'name': name,
                    'exists': exists,
                    'size': default_storage.size(name) if exists else None,
                }
        scores = [{
            'construct': s.construct.name,
            'score': str(s.score) if s.score is not None else None,
            'items_answered': s.items_answered,
            'items_not_answered': s.items_not_answered,
        } for s in QuestionnaireConstructScore.objects.filter(
            questionnaire_submission=sub)]
        composite = [{
            'name': c.composite_construct_scale.composite_construct_scale_name,
            'score': str(c.score) if c.score is not None else None,
        } for c in QuestionnaireConstructScoreComposite.objects.filter(
            questionnaire_submission=sub)]
        return {
            'responses': responses,
            'scores': scores,
            'composite': composite,
            'media': media,
            'state': sub.submission_state,
        }
