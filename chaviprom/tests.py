"""Regression tests: schema-viewer route removed (F7), celery-progress requires
login (F11), message rendering stays escaped (F10)."""
import uuid
from pathlib import Path

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class SchemaViewerRemovedTest(TestCase):
    """F7: the unauthenticated DB-schema dump must be gone."""

    def test_schema_view_not_served(self):
        # i18n prefix for the default language is en-gb (DJANGO_LANGUAGE_CODE)
        resp = self.client.get('/en-gb/schema-viewer/schema/')
        self.assertEqual(resp.status_code, 404)

    def test_schema_index_not_served(self):
        resp = self.client.get('/en-gb/schema-viewer/')
        self.assertEqual(resp.status_code, 404)


class CeleryProgressAuthTest(TestCase):
    def test_anon_get_denied(self):
        resp = self.client.get(
            reverse('celery_task_status', args=[str(uuid.uuid4())]))
        self.assertEqual(resp.status_code, 302)

    def test_anon_group_get_denied(self):
        resp = self.client.get(
            reverse('celery_group_status', args=[str(uuid.uuid4())]))
        self.assertEqual(resp.status_code, 302)

    def test_logged_in_get_200(self):
        u = User.objects.create_user('cel', 'cel@t.test', 'Pass123!')
        self.client.force_login(u)
        resp = self.client.get(
            reverse('celery_task_status', args=[str(uuid.uuid4())]))
        self.assertEqual(resp.status_code, 200, resp.content[:200])


class MessageEscapingTest(TestCase):
    """F10: the questionnaire update page must render messages escaped.

    The page displays rule-conflict messages that embed user-controllable
    item names; rendering them with |safe allowed stored XSS.
    """

    def test_template_escaping_not_reintroduced(self):
        src = (Path(__file__).resolve().parents[1]
               / 'templates' / 'promapp' / 'questionnaire_update.html').read_text()
        self.assertNotIn('{{ message|safe }}', src)
        self.assertIn('{{ message }}', src)
