"""Regression tests: schema-viewer route removed (F7), celery-progress requires
login (F11), message rendering stays escaped (F10)."""
import os
import uuid
from pathlib import Path

from django.conf import settings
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


class UnconfiguredSocialLoginRemovedTest(TestCase):
    """F25: /account/google/* must be unrouted (provider unconfigured)."""

    def test_google_login_not_routed(self):
        resp = self.client.get('/en-gb/account/google/login/')
        self.assertEqual(resp.status_code, 404)

    def test_account_login_still_works(self):
        resp = self.client.get('/en-gb/account/login/')
        self.assertEqual(resp.status_code, 200)


class CsrfTrustedOriginsDefaultTest(TestCase):
    """F14: the CSRF_TRUSTED_ORIGINS default must not be the bare '*' footgun."""

    def test_settings_source_has_no_bare_star_default(self):
        from django.conf import settings as dj_settings
        src = (dj_settings.BASE_DIR / 'chaviprom' / 'settings.py').read_text()
        self.assertNotIn("'DJANGO_CSRF_TRUSTED_ORIGINS','*'", src)
        self.assertNotIn("'DJANGO_CSRF_TRUSTED_ORIGINS', '*')", src)
        self.assertNotIn('*', dj_settings.CSRF_TRUSTED_ORIGINS)


class EncryptionKeyFailClosedTest(TestCase):
    """F15/F16: boot must fail closed without a Fernet key or a hash salt."""

    def _boot_subprocess(self, env_overrides):
        import os
        import subprocess
        import sys
        env = {k: v for k, v in os.environ.items()
               if k not in ('DJANGO_SECURED_FIELDS_KEY',
                            'DJANGO_SECURED_FIELDS_HASH_SALT')}
        env.update(env_overrides)
        # Empty (not absent): load_dotenv() does not override existing vars,
        # so the fail-closed guard sees exactly what we set here, even though
        # the repo's .env carries real values.
        return subprocess.run(
            [sys.executable, '-c', 'import chaviprom.settings'],
            env=env, cwd=str(settings.BASE_DIR),
            capture_output=True, text=True, timeout=180)

    def test_boot_without_key_fails(self):
        result = self._boot_subprocess(
            {'DJANGO_SECURED_FIELDS_KEY': '',
             'DJANGO_SECURED_FIELDS_HASH_SALT': 'irrelevant-salt'})
        self.assertNotEqual(result.returncode, 0, result.stderr[:400])
        self.assertIn('DJANGO_SECURED_FIELDS_KEY', result.stderr)

    def test_boot_without_hash_salt_fails(self):
        from django.conf import settings as dj_settings
        # A real key value so only the salt guard can trip.
        key_from_env = os.environ.get('DJANGO_SECURED_FIELDS_KEY') or \
            self._read_env_value('DJANGO_SECURED_FIELDS_KEY')
        self.assertTrue(key_from_env, 'test environment must provide a key')
        result = self._boot_subprocess(
            {'DJANGO_SECURED_FIELDS_KEY': key_from_env,
             'DJANGO_SECURED_FIELDS_HASH_SALT': ''})
        self.assertNotEqual(result.returncode, 0, result.stderr[:400])
        self.assertIn('DJANGO_SECURED_FIELDS_HASH_SALT', result.stderr)

    def test_no_repo_committed_fallback_key(self):
        from django.conf import settings as dj_settings
        src = (dj_settings.BASE_DIR / 'chaviprom' / 'settings.py').read_text()
        self.assertNotIn('WZpOFCbhA7sV8FQZPnEAwEZWxSu4g0c44JJxw6gxRpA=', src)

    @staticmethod
    def _read_env_value(name):
        from django.conf import settings as dj_settings
        for line in (dj_settings.BASE_DIR / '.env').read_text().splitlines():
            if line.startswith(f'{name}='):
                return line.split('=', 1)[1].strip()
        return ''
