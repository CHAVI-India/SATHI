"""
Security route sweep.

Walks every URL route in the project, issues GET requests as each of six
roles (anon, patient, provider-A, provider-B, staff, superuser), and records
status codes. Then issues targeted POST probes at the suspected
unauthenticated write endpoints and at the cross-institution update views.

Output: tmp/security_sweep/report.json plus a human-readable findings table
on stdout.

Run:  venv/bin/python tmp/security_sweep/sweep.py
Uses a throwaway test database (created/destroyed by the Django test runner).
"""
import json
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chaviprom.settings')

import django
django.setup()

from django.conf import settings
from django.test.utils import setup_test_environment, get_runner

setup_test_environment()
runner = get_runner(settings)(interactive=False, verbosity=0)
old_config = runner.setup_databases()

UUID_SAMPLE = str(uuid.uuid4())

try:
    from django.contrib.auth.models import User
    from django.test import Client
    from django.urls import get_resolver

    from patientapp.models import Institution, Patient, Diagnosis
    from providerapp.models import Provider, ProviderType
    from promapp.models import ConstructScale, RangeScale, LikertScale

    # ------------------------------------------------------------------
    # Fixtures
    # ------------------------------------------------------------------
    inst_a = Institution.objects.create(name='Sweep Inst A')
    inst_b = Institution.objects.create(name='Sweep Inst B')
    ptype = ProviderType.objects.create(name='sweep type')

    def mkuser(username):
        return User.objects.create_user(username, f'{username}@sweep.test', 'SweepPass123!')

    pat_user = mkuser('sweep_patient')
    Patient.objects.create(user=pat_user, institution=inst_a, name='Sweep Patient A', patient_id='SWP-1')

    pat_b_user = mkuser('sweep_patient_b')
    patient_b = Patient.objects.create(user=pat_b_user, institution=inst_b, name='Sweep Patient B', patient_id='SWP-2')

    prov_a_user = mkuser('sweep_prov_a')
    Provider.objects.create(user=prov_a_user, provider_type=ptype, institution=inst_a)

    prov_b_user = mkuser('sweep_prov_b')
    Provider.objects.create(user=prov_b_user, provider_type=ptype, institution=inst_b)

    staff_user = mkuser('sweep_staff')
    staff_user.is_staff = True
    staff_user.save()

    super_user = mkuser('sweep_super')
    super_user.is_staff = True
    super_user.is_superuser = True
    super_user.save()

    # Cross-institution objects for the scoping probes
    diag_b = Diagnosis.objects.create(patient=patient_b)

    # Grant the cross-institution probes their model permissions
    from django.contrib.auth.models import Permission
    for codename in ('view_diagnosis', 'change_diagnosis', 'view_treatment', 'change_treatment', 'change_patient', 'view_patient'):
        perm = Permission.objects.get(codename=codename)
        prov_a_user.user_permissions.add(perm)
        prov_b_user.user_permissions.add(perm)
        staff_user.user_permissions.add(perm)

    # ------------------------------------------------------------------
    # Route enumeration
    # ------------------------------------------------------------------
    def collect_routes():
        routes = []
        def walk(patterns, prefix=''):
            for p in patterns:
                pat = str(p.pattern)
                full = prefix + pat
                if hasattr(p, 'url_patterns'):
                    walk(p.url_patterns, full)
                else:
                    routes.append(full)
        walk(get_resolver().url_patterns)
        return routes

    def concrete(route):
        def repl(m):
            conv = m.group(1)
            if conv == 'uuid':
                return UUID_SAMPLE
            if conv == 'int':
                return '1'
            return 'x'
        out = re.sub(r'<(?:(?P<conv>[^>:]+):)?(?P<name>[^>]+)>', repl, route)
        out = re.sub(r'^\^|\$$', '', out)
        out = re.sub(r'\(\?:', '', out)
        return out

    routes = sorted({concrete(r) for r in collect_routes()})
    routes = [r for r in routes if r and not r.startswith('media/')]

    # ------------------------------------------------------------------
    # Roles
    # ------------------------------------------------------------------
    roles = {
        'anon': Client(),
        'patient': Client(),
        'providerA': Client(),
        'providerB': Client(),
        'staff': Client(),
        'superuser': Client(),
    }
    for name, u in [('patient', pat_user), ('providerA', prov_a_user),
                    ('providerB', prov_b_user), ('staff', staff_user),
                    ('superuser', super_user)]:
        roles[name].force_login(u)

    # ------------------------------------------------------------------
    # GET sweep
    # ------------------------------------------------------------------
    results = {}
    for role, client in roles.items():
        results[role] = {}
        for r in routes:
            try:
                resp = client.get('/' + r.lstrip('/'))
                results[role][r] = resp.status_code
            except Exception as e:
                results[role][r] = f'500({type(e).__name__})'

    # ------------------------------------------------------------------
    # Targeted POST probes
    # ------------------------------------------------------------------
    from promapp.models import Questionnaire, QuestionnaireItem, Item
    from patientapp.models import Treatment
    from patientapp.models import TreatmentType

    probes = []

    def probe(label, role, path, data=None, json_body=None, expect_evidence=None):
        client = roles[role]
        before = None
        after = None
        if expect_evidence == 'construct':
            before = ConstructScale.objects.count()
        elif expect_evidence == 'range':
            before = RangeScale.objects.count()
        elif expect_evidence == 'likert':
            before = LikertScale.objects.count()
        if json_body is not None:
            resp = client.post('/' + path, json=json_body)
        else:
            resp = client.post('/' + path, data=data or {})
        if expect_evidence == 'construct':
            after = ConstructScale.objects.count()
        elif expect_evidence == 'range':
            after = RangeScale.objects.count()
        elif expect_evidence == 'likert':
            after = LikertScale.objects.count()
        body = ''
        try:
            body = resp.content[:400].decode('utf-8', 'replace')
        except Exception:
            pass
        probes.append({
            'label': label, 'role': role, 'path': '/' + path,
            'status': resp.status_code,
            'redirect': resp.headers.get('Location'),
            'evidence_before': before, 'evidence_after': after,
            'body_excerpt': body,
        })
        return resp

    # --- anonymous writes -------------------------------------------------
    probe('anon POST create-construct-scale', 'anon',
          'en-gb/promapp/create-construct-scale/',
          data={'name': 'Sweep construct', 'instrument_name': 'Sweep inst',
                'instrument_version': '1'},
          expect_evidence='construct')
    probe('anon POST create-range-scale', 'anon',
          'en-gb/promapp/create-range-scale/',
          data={'range_scale_name': 'Sweep range', 'min_value': '0', 'max_value': '10',
                'increment': '2', 'min_value_text': '0', 'max_value_text': '10'},
          expect_evidence='range')
    probe('anon POST create-likert-scale', 'anon',
          'en-gb/promapp/create-likert-scale/',
          data={'likert_scale_name': 'Sweep likert',
                'likertscaleresponseoption_set-TOTAL_FORMS': '0',
                'likertscaleresponseoption_set-INITIAL_FORMS': '0',
                'likertscaleresponseoption_set-MIN_NUM_FORMS': '0',
                'likertscaleresponseoption_set-MAX_NUM_FORMS': '1000'},
          expect_evidence='likert')
    probe('anon POST save-question-numbers', 'anon',
          f'en-gb/promapp/questionnaires/{UUID_SAMPLE}/save-question-numbers/',
          json_body={'question_numbers': {}, 'removed_items': []})

    # --- cross-institution diagnosis update --------------------------------
    probe('providerA POST update diagnosis of institution-B patient', 'providerA',
          f'en-gb/patientapp/diagnoses/{diag_b.id}/update/', data={})
    resp = roles['providerA'].get(f'/en-gb/patientapp/patients/{patient_b.id}/update-basic/')
    probes.append({'label': 'providerA GET patient-restricted-update of inst-B patient',
                   'role': 'providerA', 'path': f'/en-gb/patientapp/patients/{patient_b.id}/update-basic/',
                   'status': resp.status_code, 'redirect': resp.headers.get('Location'),
                   'evidence_before': None, 'evidence_after': None,
                   'body_excerpt': resp.content[:200].decode('utf-8', 'replace')})

    # --- unauthenticated reads -------------------------------------------
    for label, path in [
        ('anon GET schema-viewer schema', 'en-gb/schema-viewer/schema/'),
        ('anon GET get-response-fields', 'en-gb/promapp/get-response-fields/?response_type=Number'),
        ('anon GET search-construct-scales', 'en-gb/promapp/search-construct-scales/?q=a'),
        ('anon GET treatment-types list', 'en-gb/patientapp/treatment-types/'),
        ('anon GET celery-progress', 'celery-progress/00000000-0000-0000-0000-000000000000/'),
    ]:
        resp = roles['anon'].get('/' + path)
        body = ''
        try:
            body = resp.content[:300].decode('utf-8', 'replace')
        except Exception:
            pass
        probes.append({'label': label, 'role': 'anon', 'path': '/' + path,
                       'status': resp.status_code, 'redirect': None,
                       'evidence_before': None, 'evidence_after': None,
                       'body_excerpt': body})

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------
    INTENDED_PUBLIC_PREFIXES = (
        'i18n/', 'en-gb/account/login', 'account/login', 'en-gb/docs/', 'docs/',
        'manifest.json', 'serviceworker.js', 'en-gb/offline/', 'offline/',
        'en-gb/',  # index
    )

    def is_intended_public(path):
        # Post-fix (F1-F16, F25 applied): only index/docs/pwa/login-account
        # pages should 200 for anonymous users. celery-progress is now
        # login-gated; schema-viewer, google social login and all promapp
        # authoring routes must not appear below.
        if path in ('en-gb/',):
            return True
        return path.startswith(('i18n/', 'en-gb/docs/', 'manifest.json', 'serviceworker.js',
                                'en-gb/offline/'))

    anon_200 = sorted(p for p, s in results['anon'].items()
                      if str(s) == '200' and not is_intended_public(p))
    anon_500 = sorted(p for p, s in results['anon'].items() if str(s).startswith('500'))

    findings = {
        'anon GET 200 (unauthenticated read, not intended-public)': anon_200,
        'anon GET 500': anon_500,
        'post_probes': probes,
    }

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'report.json')
    with open(out, 'w') as f:
        json.dump({'get_sweep': results, 'findings': findings}, f, indent=2, default=str)

    print('=' * 70)
    print(f'Total routes swept: {len(routes)}')
    print('=' * 70)
    print('\n--- Anon GET -> 200 (candidates for unauth read) ---')
    for p in anon_200:
        print(' ', p)
    print('\n--- Anon GET -> 500 ---')
    for p in anon_500:
        print(' ', p, results['anon'][p])
    print('\n--- POST probes ---')
    for pr in probes:
        ev = ''
        if pr['evidence_before'] is not None:
            ev = f" objects before={pr['evidence_before']} after={pr['evidence_after']}"
        print(f"  [{pr['role']}] {pr['label']}")
        print(f"     {pr['path']} -> {pr['status']} redirect={pr['redirect']}{ev}")
        if pr['body_excerpt']:
            print(f"     body: {pr['body_excerpt'][:200]!r}")
    print('\nReport written to', out)

finally:
    runner.teardown_databases(old_config)
