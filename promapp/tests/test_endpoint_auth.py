"""Regression tests: the four authoring endpoints must require auth + permission."""
import json

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from promapp.models import (
    ConstructScale, Item, LikertScale, Questionnaire, QuestionnaireItem,
    RangeScale,
)


def _user_with_perms(username, codenames, app='promapp'):
    user = User.objects.create_user(username, f'{username}@t.test', 'Pass123!')
    for c in codenames:
        user.user_permissions.add(Permission.objects.get(content_type__app_label=app, codename=c))
    return user


class UnauthenticatedWriteEndpointsTest(TestCase):
    """Anonymous users must be redirected to login and nothing must be written."""

    def test_anon_create_likert_scale_denied(self):
        data = {
            'likert_scale_name': 'Evil scale',
            'likertscaleresponseoption_set-TOTAL_FORMS': '0',
            'likertscaleresponseoption_set-INITIAL_FORMS': '0',
            'likertscaleresponseoption_set-MIN_NUM_FORMS': '0',
            'likertscaleresponseoption_set-MAX_NUM_FORMS': '1000',
        }
        resp = self.client.post(reverse('create_likert_scale'), data)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers['Location'].startswith(reverse('account_login')))
        self.assertEqual(LikertScale.objects.count(), 0)

    def test_anon_create_range_scale_denied(self):
        data = {'range_scale_name': 'Evil range', 'min_value': '0',
                'max_value': '10', 'increment': '2',
                'min_value_text': '0', 'max_value_text': '10'}
        resp = self.client.post(reverse('create_range_scale'), data)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers['Location'].startswith(reverse('account_login')))
        self.assertEqual(RangeScale.objects.count(), 0)

    def test_anon_create_construct_scale_denied(self):
        data = {'name': 'Evil construct', 'instrument_name': 'x', 'instrument_version': '1'}
        resp = self.client.post(reverse('create_construct_scale'), data)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers['Location'].startswith(reverse('account_login')))
        self.assertEqual(ConstructScale.objects.count(), 0)

    def test_anon_save_question_numbers_denied(self):
        q = Questionnaire.objects.create()
        resp = self.client.post(
            reverse('save_question_numbers', args=[q.id]),
            data='{}', content_type='application/json')
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers['Location'].startswith(reverse('account_login')))

    def test_logged_in_user_without_permission_gets_403(self):
        user = User.objects.create_user('noperm', 'noperm@t.test', 'Pass123!')
        self.client.force_login(user)
        for url in (reverse('create_likert_scale'),
                    reverse('create_range_scale'),
                    reverse('create_construct_scale')):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, url)


class SaveQuestionNumbersAuthorizedTest(TestCase):
    """A user with promapp.change_questionnaireitem must still be able to reorder."""

    def setUp(self):
        self.user = _user_with_perms('author', ['change_questionnaireitem'])
        self.client.force_login(self.user)
        item = Item.objects.create(response_type='Number', abbreviated_item_id='t1')
        q = Questionnaire.objects.create()
        self.qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)

    def test_authorized_user_can_renumber(self):
        data = {'question_numbers': {str(self.qi.item.id): 5}, 'removed_items': []}
        resp = self.client.post(
            reverse('save_question_numbers', args=[self.qi.questionnaire.id]),
            data=json.dumps(data), content_type='application/json')
        self.assertEqual(resp.status_code, 200, resp.content)
        self.qi.refresh_from_db()
        self.assertEqual(self.qi.question_number, 5)


class UnauthenticatedReadEndpointsTest(TestCase):
    """Anonymous users must be redirected to login on all authoring-support endpoints."""

    AUTHORING_URLS = [
        ('get_response_fields', {'response_type': 'Number'}),
        ('add_likert_option', {}),
        ('remove_likert_option', {}),
        ('search_construct_scales', {'q': 'x'}),
        ('validate_dependent_item', {'dependent_item': 'x'}),
        ('validate_rule_operator', {'operator': 'EQUALS'}),
        ('validate_comparison_value', {'comparison_value': '1', 'dependent_item': 'x'}),
        ('validate_logical_operator', {'logical_operator': 'AND'}),
        ('validate_rule_order', {'rule_order': '1'}),
        ('validate_group_order', {'group_order': '1'}),
        ('validate_rule_selection', {}),
        ('validate_equation', {'value': 'q1'}),
        ('add_to_equation', {'question': 'q1'}),
    ]

    def test_anon_get_denied(self):
        for name, params in self.AUTHORING_URLS:
            with self.subTest(name=name):
                resp = self.client.get(reverse(name), params)
                self.assertEqual(resp.status_code, 302, name)
                self.assertTrue(
                    resp.headers['Location'].startswith(reverse('account_login')), name)

    def test_anon_rule_summaries_denied(self):
        q = Questionnaire.objects.create()
        item = Item.objects.create(response_type='Number', abbreviated_item_id='t2')
        item.set_current_language('en-gb')
        item.name = 'Sum item'
        item.save()
        qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)
        for name in ('rule_summary', 'rule_group_summary'):
            with self.subTest(name=name):
                resp = self.client.get(reverse(name, args=[qi.id]))
                self.assertEqual(resp.status_code, 302, name)

    def test_anon_evaluate_rules_denied(self):
        q = Questionnaire.objects.create()
        item = Item.objects.create(response_type='Number', abbreviated_item_id='t3')
        item.set_current_language('en-gb')
        item.name = 'Eval item'
        item.save()
        qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)
        resp = self.client.post(
            reverse('evaluate_question_rules', args=[qi.id]),
            data='{}', content_type='application/json')
        self.assertEqual(resp.status_code, 302)

    def test_logged_in_patient_still_uses_evaluate_rules(self):
        """Patient flow (questionnaire_response.html) must keep working."""
        q = Questionnaire.objects.create()
        item = Item.objects.create(response_type='Number', abbreviated_item_id='t4')
        item.set_current_language('en-gb')
        item.name = 'Eval item 2'
        item.save()
        qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)
        patient_user = User.objects.create_user('eval_pat', 'eval_pat@t.test', 'Pass123!')
        self.client.force_login(patient_user)
        resp = self.client.post(
            reverse('evaluate_question_rules', args=[qi.id]),
            data='{}', content_type='application/json')
        self.assertEqual(resp.status_code, 200, resp.content)
