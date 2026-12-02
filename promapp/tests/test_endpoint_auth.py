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
