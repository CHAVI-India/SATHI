"""Shared fixtures for WCAG a11y tests across apps."""
from django.contrib.auth.models import Permission, User
from django.test import TestCase

from patientapp.models import Institution, Patient

# Permissions a patient needs to open a questionnaire response page.
RESPONSE_PERMS = (
    'view_patientquestionnaire',
    'add_questionnaireitemresponse',
    'add_questionnairesubmission',
)


class A11yBaseTest(TestCase):
    """Base class: builds a real patient user (User + Patient + Institution).

    Patient's encrypted (name/patient_id/date_of_registration) fields are left
    NULL on purpose: they are nullable and NULLs sidestep FIELD_ENCRYPTION_KEY
    (see the `@override_settings(FIELD_ENCRYPTION_KEY=…)` pattern in
    `promapp/tests/test_questionnaire_drafts.py` if a test ever needs a name).
    """

    def create_patient_user(self, username='a11y_patient',
                            password='A11yPatient!2026', perms=()):
        user = User.objects.create_user(username=username, password=password)
        for codename in perms:
            user.user_permissions.add(
                Permission.objects.get(app_label='promapp', codename=codename))
        institution = Institution.objects.create(name=f'{username} institution')
        Patient.objects.create(user=user, institution=institution)
        return user
