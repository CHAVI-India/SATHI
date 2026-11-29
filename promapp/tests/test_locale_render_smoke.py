"""Regression guard: patient-facing pages must render (HTTP 200) and show
translated content in every supported patient locale (bn/dz/hi/ne).

This catches compiled-catalog breakage (for example a malformed .mo whose
Plural-Forms header makes django.utils.translation raise ValueError when a
language is activated) and missing or empty project catalogs.

NOTE: keep venv/ and docs/build/ out of makemessages/compilemessages scans
(use -i "venv/*" -i "docs/build/*"). Scanning site-packages creates empty
template .po files that, once compiled, clobber shipped .mo catalogs.
"""
from django.test import TestCase, override_settings

from promapp.models import (
    Item, PatientQuestionnaire, Questionnaire, QuestionnaireItem,
)
from promapp.tests.test_questionnaire_drafts import (
    TEST_ENCRYPTION_KEY, make_item, make_patient, make_questionnaire,
)
from patientapp.models import Institution

# (locale, string that must appear on the my-questionnaires page)
LOCALE_STRINGS = {
    'bn': 'আমার প্রশ্নাবলী',
    'dz': 'ངའི་འདྲི་ཞུ',
    'hi': 'मेरे प्रश्नावली',
    'ne': 'मेरा प्रश्नावलीहरू',
}

PAGES = [
    '/',                              # index
    '/promapp/my-questionnaires/',    # list
    '/patientapp/my-portal/',         # portal
    '/account/login/',                # login (allauth template)
]


@override_settings(
    FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY,
    LANGUAGES=[('en-gb', 'English'), ('bn', 'Bengali'), ('dz', 'Dzongkha'),
               ('hi', 'Hindi'), ('ne', 'Nepali')],
)
class LocaleRenderSmokeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.institution = Institution.objects.create(name='Inst')

    def setUp(self):
        self.patient = make_patient(self.institution, 'smoke', grant_perms=True)
        self.q = make_questionnaire('Smoke')
        make_item(self.q, 1, 'Q1')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True)

    def _client_for(self, locale):
        self.patient.preferred_language = locale
        self.patient.save()
        c = self.client
        c.login(username=self.patient.user.username, password='pw')
        self.patient.preferred_language = locale
        self.patient.save()
        c.cookies['django_language'] = locale
        return c

    def test_pages_render_in_all_locales(self):
        for locale, heading in LOCALE_STRINGS.items():
            with self.subTest(locale=locale):
                c = self._client_for(locale)
                for path in PAGES:
                    with self.subTest(path=path):
                        r = c.get(path, follow=True)
                        self.assertEqual(r.status_code, 200, path)
                r = c.get('/promapp/my-questionnaires/', follow=True)
                self.assertContains(r, heading)
                r = c.get(
                    f'/promapp/questionnaire/{self.pq.id}/response/', follow=True)
                self.assertEqual(r.status_code, 200)
