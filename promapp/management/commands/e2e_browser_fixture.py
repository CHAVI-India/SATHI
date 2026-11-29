"""
Bootstrap the browser (Playwright) E2E fixture and emit fixture.json.

Creates N patient sets, each with the same 11-item instrument as
promapp/tests/test_questionnaire_submission_e2e.py, plus known login
credentials, and writes everything the specs need (URLs via reverse(),
question ids/types/options, expected scores) to a JSON file.

Read/write scope: creates rows only; intended for the dedicated
`chaviprom_browser` database that scripts/browser-tests/run.sh recreates
each run.
"""
import json
import os

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand
from django.urls import reverse

from patientapp.models import Institution, Patient
from promapp.models import (
    CompositeConstructScaleScoring,
    ConstructScale,
    Item,
    LikertScale,
    LikertScaleResponseOption,
    PatientQuestionnaire,
    Questionnaire,
    QuestionnaireItem,
    QuestionnaireItemRule,
    RangeScale,
)

SETS = ('main', 'skip', 'draft', 'media', 'locked')
INSTRUMENT = 'E2E browser instrument'
PATIENT_PERMS = (
    'view_patientquestionnaire',
    'add_questionnaireitemresponse',
    'add_questionnairesubmission',
)


def build_likert(name, pairs):
    scale = LikertScale.objects.create(likert_scale_name=name)
    for value, text, order in pairs:
        LikertScaleResponseOption.objects.create(
            likert_scale=scale, option_text=text,
            option_value=value, option_order=order)
    return scale


def build_instrument(construct_name_suffix):
    """Build scales, items, constructs, composite; return (items, qis-free
    construct refs). Mirrors the Django E2E fixture exactly."""
    likert_0_4 = build_likert('0-4', [
        (0, 'Never', 1), (1, 'Rarely', 2), (2, 'Sometimes', 3),
        (3, 'Often', 4), (4, 'Always', 5)])
    likert_yn = build_likert('Yes/No', [(1, 'No', 1), (2, 'Yes', 2)])
    range_0_10 = RangeScale.objects.create(
        range_scale_name='0-10 NRS', min_value=0, max_value=10,
        increment=1)

    construct_a = ConstructScale.objects.create(
        name=f'Pain construct ({construct_name_suffix})',
        instrument_name=INSTRUMENT)
    construct_b = ConstructScale.objects.create(
        name=f'Mood construct ({construct_name_suffix})',
        instrument_name=INSTRUMENT)

    items = [
        Item.objects.create(name='Pain severity right now',
                            response_type='Likert', item_number=1,
                            likert_response=likert_0_4, is_required=True),
        Item.objects.create(name='How often do you have pain?',
                            response_type='Likert', item_number=2,
                            likert_response=likert_0_4),
        Item.objects.create(name='Hours per day affected by pain',
                            response_type='Number', item_number=3),
        Item.objects.create(
            name='Would you recommend this treatment to others?',
            response_type='Likert', item_number=4,
            likert_response=likert_yn),
        Item.objects.create(name='Mood today (0-10)', response_type='Range',
                            item_number=1, range_response=range_0_10),
        Item.objects.create(name='Mood this week (0-10)',
                            response_type='Range', item_number=2,
                            range_response=range_0_10),
        Item.objects.create(name='Describe your pain', response_type='Text'),
        Item.objects.create(name='Date of your last flare-up',
                            response_type='Date'),
        Item.objects.create(name='Time you took your medication',
                            response_type='Time'),
        Item.objects.create(name='Date and time of your last visit',
                            response_type='DateTime'),
        Item.objects.create(name='Voice note about your mood',
                            response_type='Media'),
    ]
    for i in (0, 1, 2, 3):
        items[i].construct_scale.add(construct_a)
    for i in (4, 5):
        items[i].construct_scale.add(construct_b)

    # equations validated on save against item_numbers within the construct
    construct_a.scale_equation = '({q1} + {q2} + {q3}) / 3'
    construct_a.minimum_number_of_items = 3
    construct_a.save()
    construct_b.scale_equation = '(({q1} + {q2}) / 20) * 100'
    construct_b.minimum_number_of_items = 2
    construct_b.save()
    composite = CompositeConstructScaleScoring.objects.create(
        composite_construct_scale_name=(
            f'Browser E2E composite ({construct_name_suffix})'),
        scoring_type='Average')
    composite.construct_scales.add(construct_a, construct_b)
    return items


class Command(BaseCommand):
    help = 'Bootstrap the browser E2E fixture; emit fixture.json'

    def add_arguments(self, parser):
        parser.add_argument('--base-url', default='http://127.0.0.1:8765')
        parser.add_argument('--json-out',
                            default='scripts/browser-tests/fixture.json')

    def handle(self, *args, **opts):
        password = os.environ.get('E2E_BROWSER_PASSWORD', 'e2e-browser-pw-1')
        institution = Institution.objects.create(name='Browser E2E Inst')
        sets = {name: self.build_set(name, password, institution)
                for name in SETS}
        fixture = {
            'base_url': opts['base_url'],
            'expected': {
                'construct_a_q2_3': '2.00',
                'construct_b': '50.00',
                'composite': '26.00',
                'construct_a_q2_4': '2.33',
            },
            'sets': sets,
        }
        with open(opts['json_out'], 'w') as f:
            json.dump(fixture, f, indent=2)
        self.stdout.write(self.style.SUCCESS(
            f'fixture written to {opts["json_out"]}'))

    def build_set(self, name, password, institution):
        items = build_instrument(name)

        interval = 4 * 86400 if name == 'locked' else 0
        questionnaire = Questionnaire.objects.create(
            name=INSTRUMENT,
            questionnaire_answer_interval=interval,
            questionnaire_order=1)
        qis = [
            QuestionnaireItem.objects.create(
                questionnaire=questionnaire, question_number=n, item=item)
            for n, item in enumerate(items, start=1)
        ]
        # skip rule: q4 shown only when q2 EQUALS '4'
        QuestionnaireItemRule.objects.create(
            questionnaire_item=qis[3], dependent_item=qis[1],
            operator='EQUALS', comparison_value='4', rule_order=1)

        User = get_user_model()
        username = f'{name}_browser'
        user = User.objects.create_user(
            username=username, email=f'{name}_browser@example.com',
            password=password)
        EmailAddress.objects.create(user=user,
                                    email=f'{name}_browser@example.com',
                                    primary=True, verified=True)
        patient = Patient.objects.create(
            institution=institution, user=user, name=f'Browser {name}',
            patient_id=f'PID-BROWSER-{name.upper()}', age=42, gender='Male')
        for codename in PATIENT_PERMS:
            user.user_permissions.add(Permission.objects.get(
                codename=codename, content_type__app_label='promapp'))
        patient_questionnaire = PatientQuestionnaire.objects.create(
            patient=patient, questionnaire=questionnaire,
            display_questionnaire=True)

        questions = []
        for qi, item in zip(qis, items):
            entry = {'number': qi.question_number, 'qi_id': str(qi.id),
                     'type': item.response_type}
            if item.response_type == 'Likert':
                entry['options'] = [
                    {'value': str(o.option_value), 'text': o.option_text}
                    for o in item.likert_response
                    .likertscaleresponseoption_set.all()
                    .order_by('option_order')]
            if qi.question_number == 4:
                entry['rule'] = {'dependent_qi_id': str(qis[1].id),
                                 'operator': 'EQUALS', 'value': '4'}
            questions.append(entry)

        return {
            'username': username,
            'password': password,
            'login_url': reverse('patient_login'),
            'list_url': reverse('my_questionnaire_list'),
            'answer_url': reverse('questionnaire_response',
                                  args=[patient_questionnaire.id]),
            'portal_url': reverse('patient_portal'),
            'pq_id': str(patient_questionnaire.id),
            'questions': questions,
        }
