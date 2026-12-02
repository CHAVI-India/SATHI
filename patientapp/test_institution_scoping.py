"""Regression tests: cross-institution diagnosis/treatment access must be denied.

Implements the global scoping policy from the security audit plan:
superuser/staff unrestricted; provider limited to own institution;
anyone else denied.
"""
from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from patientapp.models import Diagnosis, Institution, Patient, Treatment
from providerapp.models import Provider, ProviderType


class ScopingFixtures:
    def setUp(self):
        self.inst_a = Institution.objects.create(name='Inst A')
        self.inst_b = Institution.objects.create(name='Inst B')
        self.ptype = ProviderType.objects.create(name='doctor')

        pat_a = User.objects.create_user('pat_a', 'pat_a@t.test', 'Pass123!')
        self.patient_a = Patient.objects.create(
            user=pat_a, institution=self.inst_a, name='P A', patient_id='PA')
        pat_b = User.objects.create_user('pat_b', 'pat_b@t.test', 'Pass123!')
        self.patient_b = Patient.objects.create(
            user=pat_b, institution=self.inst_b, name='P B', patient_id='PB')
        self.diag_a = Diagnosis.objects.create(patient=self.patient_a)
        self.diag_b = Diagnosis.objects.create(patient=self.patient_b)

        self.prov_a = User.objects.create_user('prov_a', 'prov_a@t.test', 'Pass123!')
        Provider.objects.create(user=self.prov_a, provider_type=self.ptype,
                                institution=self.inst_a)
        for c in ('view_diagnosis', 'change_diagnosis',
                  'view_treatment', 'change_treatment', 'add_treatment'):
            self.prov_a.user_permissions.add(
                Permission.objects.get(content_type__app_label='patientapp', codename=c))

        self.staff = User.objects.create_user('staff', 'staff@t.test', 'Pass123!')
        self.staff.is_staff = True
        self.staff.save()
        for c in ('view_diagnosis', 'change_diagnosis',
                  'view_treatment', 'change_treatment', 'add_treatment'):
            self.staff.user_permissions.add(
                Permission.objects.get(content_type__app_label='patientapp', codename=c))

        self.naked = User.objects.create_user('naked', 'naked@t.test', 'Pass123!')
        self.naked.user_permissions.add(
            Permission.objects.get(content_type__app_label='patientapp',
                                   codename='change_diagnosis'))


class DiagnosisUpdateScopingTest(ScopingFixtures, TestCase):
    def test_provider_other_institution_gets_403(self):
        self.client.force_login(self.prov_a)
        resp = self.client.post(
            reverse('diagnosis_update', args=[self.diag_b.id]), data={})
        self.assertEqual(resp.status_code, 403)

    def test_provider_own_institution_allowed(self):
        self.client.force_login(self.prov_a)
        resp = self.client.post(
            reverse('diagnosis_update', args=[self.diag_a.id]), data={})
        self.assertIn(resp.status_code, (200, 302))

    def test_staff_unrestricted(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('diagnosis_update', args=[self.diag_b.id]), data={})
        self.assertIn(resp.status_code, (200, 302))

    def test_user_with_perm_but_no_profile_denied(self):
        self.client.force_login(self.naked)
        resp = self.client.post(
            reverse('diagnosis_update', args=[self.diag_a.id]), data={})
        self.assertEqual(resp.status_code, 403)


class TreatmentCreateScopingTest(ScopingFixtures, TestCase):
    def test_provider_other_institution_cannot_add_treatment(self):
        self.client.force_login(self.prov_a)
        resp = self.client.post(
            reverse('treatment_create', args=[self.diag_b.id]), data={})
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(
            Treatment.objects.filter(diagnosis=self.diag_b).count(), 0)

    def test_provider_own_institution_can_add_treatment(self):
        self.client.force_login(self.prov_a)
        resp = self.client.post(
            reverse('treatment_create', args=[self.diag_a.id]), data={})
        # An empty POST is a valid treatment form (all fields optional);
        # the key assertion is that it is NOT a 403 cross-institution denial.
        self.assertIn(resp.status_code, (200, 302))


class TreatmentTypeListAuthTest(TestCase):
    def test_anon_get_denied(self):
        resp = self.client.get(reverse('treatment_type_list'))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(
            resp.headers['Location'].startswith(reverse('account_login')))

    def test_user_without_permission_gets_403(self):
        user = User.objects.create_user('tty', 'tty@t.test', 'Pass123!')
        self.client.force_login(user)
        resp = self.client.get(reverse('treatment_type_list'))
        self.assertEqual(resp.status_code, 403)


class TreatmentUpdateScopingTest(ScopingFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.treat_b = Treatment.objects.create(diagnosis=self.diag_b)

    def test_provider_other_institution_gets_403(self):
        self.client.force_login(self.prov_a)
        resp = self.client.post(
            reverse('treatment_update', args=[self.treat_b.id]), data={})
        self.assertEqual(resp.status_code, 403)

    def test_staff_unrestricted(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse('treatment_update', args=[self.treat_b.id]), data={})
        self.assertIn(resp.status_code, (200, 302))
