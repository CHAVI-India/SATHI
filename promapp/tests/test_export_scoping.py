"""Regression tests: export views must scope by institution, not 500 (F6).

The old code referenced request.user.institutions — a field that does not
exist on User — so every non-superuser export 500'd.
"""
from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from promapp.models import Questionnaire


def _user_with_perm(username, codenames, app, staff=False, superuser=False):
    u = User.objects.create_user(username, f'{username}@t.test', 'Pass123!')
    u.is_staff = staff
    u.is_superuser = superuser
    u.save()
    for c in codenames:
        u.user_permissions.add(
            Permission.objects.get(content_type__app_label=app, codename=c))
    return u


EXPORT_PERMS = ['view_questionnaire', 'view_questionnaireitemresponse']


class ExportScopingTest(TestCase):
    def setUp(self):
        self.q = Questionnaire.objects.create()
        # parler: the export templates render the questionnaire name
        self.q.set_current_language('en-gb')
        self.q.name = 'Export Test Questionnaire'
        self.q.save()
        self.superuser = _user_with_perm(
            'export_super', EXPORT_PERMS, 'promapp', superuser=True)
        self.staff = _user_with_perm(
            'export_staff', EXPORT_PERMS, 'promapp', staff=True)
        self.naked = _user_with_perm(
            'export_naked', EXPORT_PERMS, 'promapp')

    def test_export_patient_list_superuser_200(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(reverse('questionnaire_export_patients', args=[self.q.id]))
        self.assertEqual(resp.status_code, 200, resp.content[:500])

    def test_export_patient_list_staff_200(self):
        # Global policy: staff unrestricted (previously 500 AttributeError)
        self.client.force_login(self.staff)
        resp = self.client.get(reverse('questionnaire_export_patients', args=[self.q.id]))
        self.assertEqual(resp.status_code, 200, resp.content[:500])

    def test_export_patient_list_non_provider_non_staff_403(self):
        # Previously: 500 AttributeError ('User' has no 'institutions')
        self.client.force_login(self.naked)
        resp = self.client.get(reverse('questionnaire_export_patients', args=[self.q.id]))
        self.assertEqual(resp.status_code, 403)

    def test_export_responses_superuser_200(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(
            reverse('export_questionnaire_responses', args=[self.q.id]))
        self.assertEqual(resp.status_code, 200, resp.content[:500])

    def test_export_responses_non_provider_non_staff_403(self):
        # Previously: 500 AttributeError
        self.client.force_login(self.naked)
        resp = self.client.get(
            reverse('export_questionnaire_responses', args=[self.q.id]))
        self.assertEqual(resp.status_code, 403)
