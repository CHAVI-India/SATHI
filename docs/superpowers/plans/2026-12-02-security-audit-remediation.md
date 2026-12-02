# Security Audit Remediation Plan (Unsecure / Non-Permission-Scoped Endpoints)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close all unauthenticated write/read endpoints and enforce institution scoping on patient-data endpoints in the chaviprom Django app, verified by an automated role-based route sweep.

**Architecture:** This is a remediation plan driven by a completed audit (static review of all routes + a dynamic Django test-client sweep across 6 role types). Each task adds authentication/permission decorators or scoping guards to specific views, with regression tests written first (TDD). A final task re-runs the sweep script and asserts the previously-failing routes now reject unauthorized access.

**Tech Stack:** Django 6.1 (Python 3.13), Postgres, django-allauth, django-import-export, django-parler, pytest-free (Django `TestCase` test client). Test DB is a throwaway Postgres schema created by `manage.py test`.

**Spec:** This document is self-contained. Audit evidence lives in:
- `tmp/security_sweep/sweep.py` — the dynamic route sweep (6 roles × ~450 routes)
- `tmp/security_sweep/report.json` — machine-readable sweep results
- Findings below (all dynamically confirmed unless noted)

## Audit Findings (baseline — what the tasks fix)

| # | Severity | Finding | Evidence |
|---|----------|---------|----------|
| F1 | Critical | `POST /en-gb/promapp/create-construct-scale/` unauthenticated | Sweep: anon POST → 302, ConstructScale count 0→1 |
| F2 | Critical | `POST /en-gb/promapp/create-range-scale/` unauthenticated | Sweep: anon POST → 302, RangeScale count 0→1 |
| F3 | Critical | `POST /en-gb/promapp/create-likert-scale/` unauthenticated (also edits existing scales via `?edit=<id>` and deletes options via formset DELETE flags) | Sweep: anon POST → 302, LikertScale count 0→1 |
| F4 | Critical | `POST /en-gb/promapp/questionnaires/<uuid>/save-question-numbers/` unauthenticated (renumbers/removes questionnaire items) | Sweep: anon POST → 200 JSON processed |
| F5 | High | Institution scoping ignored: `check_patient_access()` return value discarded in `DiagnosisUpdateView.get_object`, `TreatmentCreateView` (context + form_valid), `TreatmentUpdateView.get_object`, and `InstitutionFilterMixin.get_object` | Sweep: providerA (inst A) POST update on inst-B patient's diagnosis → 302 to success page (write succeeded) |
| F6 | High | Export views reference non-existent `request.user.institutions` → 500 for all non-superusers; scoping is broken code (`promapp/views.py` `QuestionnaireExportPatientListView.get_queryset` ~line 3323 and `export_questionnaire_responses` ~line 3446) | Static: no such field on `User` (no custom AUTH_USER_MODEL, no migration) |
| F7 | High | `GET /en-gb/schema-viewer/schema/` served the full DB schema JSON anonymously (third-party `django-schema-viewer`, no built-in auth; app even commented out of `INSTALLED_APPS`) | Sweep: anon GET → 200 with schema JSON. **Already fixed in this plan's working tree** (include removed from `chaviprom/urls.py`) — Task 8 locks it in with a regression test |
| F8 | Medium | Unauthenticated read endpoints leak questionnaire structure: `get-response-fields/`, `search-construct-scales/`, `validate-*` (8 views), `rules/summary/`, `rule-groups/summary/`, `evaluate-rules/`, `add-likert-option/`, `validate-equation/`, `add-to-equation/` | Sweep: all anon GET → 200 |
| F9 | Medium | `GET /en-gb/patientapp/treatment-types/` unauthenticated; `diagnosis_list/detail`, `treatment_list/detail` are unauthenticated dead code (unrouted) | Sweep: anon GET treatment-types → 200 |
| F10 | Medium | Stored XSS: `{{ message|safe }}` in `templates/promapp/questionnaire_update.html:54` renders messages containing user-controllable strings (e.g. item names in rule-conflict errors) unescaped | Static. **Already fixed in this plan's working tree** (now `{{ message }}`) — Task 8 locks it in with a regression test |
| F11 | Medium | `GET /celery-progress/<task_id>/` unauthenticated (third-party `celery-progress` package) | Sweep: anon GET → 200 JSON |
| F12 | Low | `QuestionnaireResponseView` returns 500 (`AttributeError`) for anonymous users — `get_object()`/queryset touches `request.user.patient` in an unsafe order | Sweep: anon GET → 500 |
| F13 | Low | `patient_portal` redirects anonymous users via `redirect('login')`; URL name `login` doesn't exist → 500 `NoReverseMatch` | Sweep: anon GET my-portal → 500 |
| F14 | Low | `settings.py:42` `CSRF_TRUSTED_ORIGINS` defaults to `['*']` when env unset. Verified inert on Django 6.1 (bare `*` matches no origin), but dangerously misleading | Static + Django source check |
| F15 | High | Hardcoded Fernet fallback key in `chaviprom/settings.py:302` (`'WZpOFCbhA7sV8FQZPnEAwEZWxSu4g0c44JJxw6gxRpA='`): if `DJANGO_SECURED_FIELDS_KEY` is unset, ALL patient data (names, IDs, dates, diagnoses, REDCap mappings) is encrypted with a repo-committed key (commit `e698892`, comment says "dummy default for documentation builds") | Static: `git log -S` confirms committed; `.env`/`sampleenv.txt` checked — `.env` is NOT git-tracked and sampleenv uses placeholders (no secrets in VCS) |
| F16 | Medium | `SECURED_FIELDS_HASH_SALT` unset anywhere → `django-secured-fields` searchable index is unsalted plain SHA-256 (`utils.hash_with_salt` with empty salt); precomputable for low-entropy patient IDs/dates by anyone with DB read | Static: package source `secured_fields/utils.py:7-13` + grep of settings |
| F17 | Medium | allauth 65 rate limiting (login/reset/MFA) is keyed on client IP, but `ALLAUTH_TRUSTED_CLIENT_IP_HEADER='X-Real-IP'` + `TRUSTED_PROXY_COUNT=1` (settings.py:669-670) trusts the first hop → an attacker can rotate X-Real-IP and bypass per-IP limits behind an unsanitized edge | Static: settings + `chaviprom/adapter.py` (CustomAccountAdapter.get_client_ip) |
| F18 | Medium | MFA (`allauth.mfa`) is installed but only enforced for users who enrolled; nothing requires staff/superuser (PHI access) MFA. The prior custom OTP security layer (RateLimitedLoginView, SecureOTPMiddleware, session/IP binding, audit) was deleted: imports remain commented out in `chaviprom/urls.py`/`settings.py`, the modules no longer exist, and `security_test_results.json` (2025-08-07, all PASS) still advertises that removed layer | Static: urls.py:30-33, MIDDLEWARE:95-97, ls chaviprom/ |
| F19 | Low | No rate limiting on custom AJAX endpoints (`save_questionnaire_draft` autosave, `patient_search_api`, `evaluate_question_rules`, `switch_language`); allauth built-in limits cover account actions only | Static: MIDDLEWARE has no rate-limit app; allauth `rate_limit(action=...)` decorators only on account views |
| F20 | Low | `CELERY_BROKER_URL` defaults to `amqp://guest:guest@localhost:5672//` (settings.py:772) — acceptable for local dev, dangerous if reused for a reachable broker | Static |
| F21 | Low | `generate_plots_batch_task(patient_id, plots, filters, user_id)` documents `user_id` "for permission checks" but the task body never uses it — authorization rests solely on the view layer (`dispatch_plot_tasks`, which is correctly scoped); defense-in-depth gap in `patientapp/tasks.py` | Static |
| F22 | Info | `|safe` on `bokeh_css`/`bokeh_js`/`bokeh_plot` blocks is SAFE in practice: plots are built with `bokeh.embed.components()` (JSON-serialized document) + static library resources; risk re-emerges only if someone interpolates raw user strings into plot HTML. Needs a guard rule, not a code fix | Static: `patientapp/utils.py:1091,1317,1531,1696`, `patientapp/views.py:751-752,1963-1964` |
| F23 | Info | Admin surface: all ModelAdmins use stock staff + model permissions (no custom `has_*` loosening, no custom actions, no queryset overrides). ImportExport admins (Item, LikertScale, ConstructScale, LikertScaleResponseOption, DiagnosisList) permit staff bulk CSV import/export without institution scoping — consistent with the staff-unrestricted global policy; note for awareness | Static: patientapp/admin.py, promapp/admin.py, providerapp/admin.py |
| F24 | Low | `.env` sets `DJANGO_ACCOUNT_EMAIL_VERIFICATION=optional` (settings default is `mandatory`, sampleenv also `optional`). Inert while `ACCOUNT_SIGNUP_ENABLED=False`, but drifts if signup is ever re-enabled | Static: .env:49 vs settings.py:325 |
| F25 | Low | `/en-gb/account/google/*` routes return 500 (`DoesNotExist`) for anonymous users — Google social provider unconfigured (missing client id/secret env) but its URLs are still routed by allauth | Dynamic: sweep "Anon GET 500" list |

**Out of scope (deferred, documented for a future pass):** database access review (DB user least-privilege, read replicas), infrastructure review (TLS termination config, backup encryption, logging/audit retention). Note: F22–F23 are informational outcomes of the bokeh/admin review — no code change required, they are guard rules and awareness notes.

## Global Constraints

- Python 3.13, Django 6.1.3 — decorators come from `django.contrib.auth.decorators` and `django.contrib.auth.mixins` (no DRF, no tastypie in this project).
- Tests are plain Django `TestCase` classes; run with `venv/bin/python manage.py test <app> -v 2`.
- Do NOT add new dependencies.
- Do NOT change `requirements.txt`, `.env`, or `sampleenv.txt` in these tasks (only settings.py defaults, in Task 9).
- Every view change must preserve existing behavior for authorized users (sweep re-run in Task 9 proves it: authorized-role status codes must match the pre-fix sweep report for those roles).
- Institution-scoping policy (applies to Tasks 2 and 3): `is_superuser` or `is_staff` → unrestricted; provider profile → own institution only; anyone else → deny. This preserves today's staff behavior (staff users have no Provider profile and currently pass because the check is ignored) while closing the provider cross-institution bypass.
- URLs are i18n-prefixed: the default-language prefix is `/en-gb/` (from `DJANGO_LANGUAGE_CODE=en-gb`). Tests must use `reverse()` with the i18n middleware active, or hard-code `/en-gb/...` paths — use `reverse()` wherever possible.
- Commit after each task. Repo root: `/mnt/share/chavi-prom`.


---

### Task 1: Protect the four unauthenticated write endpoints (F1–F4)

**Files:**
- Modify: `promapp/views.py` (four function-based views: `create_likert_scale` line ~760, `create_construct_scale` line ~1000, `create_range_scale` line ~1332, `save_question_numbers` line ~3659)
- Test: `promapp/tests/test_endpoint_auth.py` (new file)

**Interfaces:**
- Consumes: existing URL names `create_likert_scale`, `create_construct_scale`, `create_range_scale`, `save_question_numbers` (see `promapp/urls.py`); existing auto-generated model permissions `promapp.add_likertscale`, `promapp.add_rangescale`, `promapp.add_constructscale`, `promapp.change_questionnaireitem`.
- Produces: nothing new — only auth behavior. Later tasks rely on the test-file pattern established here.

- [x] **Step 1: Write the failing tests**

Create `promapp/tests/test_endpoint_auth.py`:

```python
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
        user.user_permissions.add(Permission.objects.get(codename=c))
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

- [x] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth -v 2
```
Expected: FAIL — the anon tests currently see 200/302-to-elsewhere (writes happen; e.g. `ConstructScale.objects.count() == 1`), and `test_logged_in_user_without_permission_gets_403` sees 200.

- [x] **Step 3: Add the decorators**

In `promapp/views.py`, add exactly these decorators directly above each view's `def` (imports for `login_required` and `permission_required` already exist at line 2):

```python
@login_required
@permission_required('promapp.add_likertscale', raise_exception=True)
def create_likert_scale(request):
```

```python
@login_required
@permission_required('promapp.add_constructscale', raise_exception=True)
def create_construct_scale(request):
```

```python
@login_required
@permission_required('promapp.add_rangescale', raise_exception=True)
def create_range_scale(request):
```

```python
@login_required
@permission_required('promapp.change_questionnaireitem', raise_exception=True)
def save_question_numbers(request, pk):
```

Notes:
- `create_likert_scale` also edits existing scales (`?edit=<id>`) and deletes options — the `add_likertscale` permission is the permission its sibling management views use in this codebase; keep it consistent rather than inventing a new perm.
- Do not touch the `request.user.has_perm('promapp.view_likertscale')` redirect at the bottom of `create_likert_scale` — with a logged-in user it is now safe (it only chooses the redirect target, never writes).

- [x] **Step 4: Run tests to verify they pass**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth -v 2
```
Expected: all 6 PASS.

- [x] **Step 5: Commit**

```bash
git add promapp/views.py promapp/tests/test_endpoint_auth.py
git commit -m "fix(security): require auth+permission on likert/range/construct scale create and save-question-numbers"
```

---

### Task 2: Enforce institution scoping on diagnosis/treatment views (F5)

**Files:**
- Modify: `patientapp/utils.py` (add `ensure_patient_access` helper ~line 2602, after `get_accessible_patient_or_404`; also fix `InstitutionFilterMixin.get_object` ~line 2646)
- Modify: `patientapp/views.py` (import line ~45; `DiagnosisUpdateView.get_object` ~2603; `TreatmentCreateView.get_context_data` ~2664 and `form_valid` ~2674; `TreatmentUpdateView.get_object` ~2692)
- Test: `patientapp/test_institution_scoping.py` (new file)

**Interfaces:**
- Consumes: existing `get_user_institution(user)` (`patientapp/utils.py:2559`) and `get_accessible_patient_or_404(user, pk)` (`patientapp/utils.py:2603`).
- Produces: `ensure_patient_access(user, patient)` — returns the `Patient` on success, raises `django.core.exceptions.PermissionDenied` on denial. Later tasks (3) use the same policy but a different helper (queryset filter), so keep this function patient-specific.

The current bug: these views call `check_patient_access(user, patient)` and **ignore the boolean return value**, so the check never denies. The new helper enforces the global policy: superuser/staff unrestricted; provider limited to own institution; everyone else denied.

- [x] **Step 1: Write the failing tests**

Create `patientapp/test_institution_scoping.py`:

```python
"""Regression tests: cross-institution diagnosis/treatment access must be denied."""
from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from patientapp.models import Diagnosis, Institution, Patient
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
            self.prov_a.user_permissions.add(Permission.objects.get(codename=c))

        self.staff = User.objects.create_user('staff', 'staff@t.test', 'Pass123!')
        self.staff.is_staff = True
        self.staff.save()
        for c in ('view_diagnosis', 'change_diagnosis',
                  'view_treatment', 'change_treatment', 'add_treatment'):
            self.staff.user_permissions.add(Permission.objects.get(codename=c))

        self.naked = User.objects.create_user('naked', 'naked@t.test', 'Pass123!')
        self.naked.user_permissions.add(Permission.objects.get(codename='change_diagnosis'))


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
            self.diag_b.treatment_set.count(), 0)
```

Note: `Treatment.diagnosis` is a plain `ForeignKey(Diagnosis)` with no `related_name` (`patientapp/models.py:217`), so the reverse accessor used above — `self.diag_b.treatment_set` — is correct as written.

- [x] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test patientapp.test_institution_scoping -v 2
```
Expected: the two `*_other_institution_*` and `*_no_profile_denied` tests FAIL (they currently get 200/302), the allowed/staff tests PASS.

- [x] **Step 3: Implement `ensure_patient_access`**

In `patientapp/utils.py`, after `get_accessible_patient_or_404` (~line 2614), add:

```python
def ensure_patient_access(user, patient):
    """
    Enforce institution scoping for a specific patient; raise on violation.

    Policy (matches Global Constraints): superusers and staff are
    unrestricted; provider users are limited to patients of their own
    institution; any other user is denied.

    Unlike check_patient_access (which returns a bool and is too easy to
    ignore), this function raises, so the check cannot be silently dropped.

    Returns the patient on success so call sites can use it directly:
        patient = ensure_patient_access(request.user, patient)
    """
    if user.is_superuser or user.is_staff:
        return patient
    user_institution = get_user_institution(user)
    if user_institution is None or patient.institution != user_institution:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied(
            "You do not have permission to access patients from other institutions."
        )
    return patient
```

Also fix `InstitutionFilterMixin.get_object` (~line 2637) so the redundant-but-broken check actually enforces:

```python
    def get_object(self, queryset=None):
        """
        Get the object, ensuring the user has access to it.
        This method is called by DetailView, UpdateView, DeleteView, etc.
        """
        obj = super().get_object(queryset)

        # Only check access if the object is a Patient
        if isinstance(obj, Patient):
            ensure_patient_access(self.request.user, obj)

        return obj
```

- [x] **Step 4: Replace the ignored checks in `patientapp/views.py`**

Import (line ~45):

```python
from patientapp.utils import (
    check_patient_access, get_accessible_patient_or_404,
    ensure_patient_access, InstitutionFilterMixin
)
```

`DiagnosisUpdateView.get_object` (~2599):

```python
    def get_object(self, queryset=None):
        """Get the diagnosis and check patient access."""
        obj = super().get_object(queryset)
        # Check that the user can access this patient
        ensure_patient_access(self.request.user, obj.patient)
        return obj
```

`TreatmentCreateView.get_context_data` (~2661) and `TreatmentCreateView.form_valid` (~2672): replace each `check_patient_access(self.request.user, diagnosis.patient)` with `ensure_patient_access(self.request.user, diagnosis.patient)`.

`TreatmentUpdateView.get_object` (~2690):

```python
    def get_object(self, queryset=None):
        """Get the treatment and check patient access."""
        obj = super().get_object(queryset)
        # Check that the user can access this patient through the diagnosis
        ensure_patient_access(self.request.user, obj.diagnosis.patient)
        return obj
```

- [x] **Step 5: Run tests to verify they pass**

```bash
venv/bin/python manage.py test patientapp.test_institution_scoping -v 2
```
Expected: all 5 PASS.

- [x] **Step 6: Regression-run the rest of the suite (patientapp + promapp)**

```bash
venv/bin/python manage.py test patientapp promapp -v 1
```
Expected: no new failures. (Pre-existing failures, if any, are out of scope — record them, do not fix them here.)

- [x] **Step 7: Commit**

```bash
git add patientapp/utils.py patientapp/views.py patientapp/test_institution_scoping.py
git commit -m "fix(security): enforce institution scoping on diagnosis/treatment views (raise instead of ignored bool)"
```

---

### Task 3: Fix the broken institution filter in export views (F6)

**Files:**
- Modify: `promapp/views.py` — `QuestionnaireExportPatientListView.get_queryset` (~line 3318) and `export_questionnaire_responses` (~line 3444)
- Test: `promapp/tests/test_export_scoping.py` (new file)

**Interfaces:**
- Consumes: `get_user_institution(user)` (`patientapp/utils.py:2559`), `django.core.exceptions.PermissionDenied`.
- Produces: working institution scoping on exports per the global policy. The two call sites both replace a `request.user.institutions` reference (a field that **does not exist** on `User` — hence the 500s).

- [x] **Step 1: Write the failing tests**

Create `promapp/tests/test_export_scoping.py`:

```python
"""Regression tests: export views must scope by institution, not 500."""
from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from patientapp.models import Institution, Patient, Project
from promapp.models import Questionnaire


def _user_with_perm(username, codename, app, staff=False, superuser=False):
    u = User.objects.create_user(username, f'{username}@t.test', 'Pass123!')
    u.is_staff = staff
    u.is_superuser = superuser
    u.save()
    u.user_permissions.add(Permission.objects.get(content_type__app_label=app, codename=codename))
    return u


class ExportScopingTest(TestCase):
    def setUp(self):
        self.q = Questionnaire.objects.create()
        self.superuser = _user_with_perm(
            'export_super', 'view_questionnaireitemresponse', 'promapp',
            superuser=True)
        self.staff = _user_with_perm(
            'export_staff', 'view_questionnaireitemresponse', 'promapp',
            staff=True)
        self.naked = _user_with_perm(
            'export_naked', 'view_questionnaireitemresponse', 'promapp')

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
```

- [x] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test promapp.tests.test_export_scoping -v 2
```
Expected: the four non-superuser tests FAIL with `AttributeError` (500); the superuser test PASSES.

- [x] **Step 3: Implement the fix**

In `promapp/views.py`, add at the top (with the other imports):

```python
from django.core.exceptions import PermissionDenied
from patientapp.utils import get_user_institution
```

(If either is already imported, merge into the existing import line.)

Add a small module-level helper next to the other export views (~line 3380):

```python
def _assert_export_scope(request):
    """
    Enforce export scope per the global policy.

    Superusers and staff: unrestricted.
    Provider users: own institution (return the institution).
    Anyone else: PermissionDenied (403).
    """
    if request.user.is_superuser or request.user.is_staff:
        return None
    institution = get_user_institution(request.user)
    if institution is None:
        raise PermissionDenied('Only staff or providers may export responses.')
    return institution
```

Replace the broken block in `QuestionnaireExportPatientListView.get_queryset` (~line 3318):

```python
        # If user is not admin, filter by their institution
        if not self.request.user.is_superuser:
            # Assuming there's a relationship between user and institution
            user_institutions = self.request.user.institutions.all()
            queryset = queryset.filter(institution__in=user_institutions)
```
with:

```python
        # Scope exports to the user's institution (superuser/staff: all)
        institution = _assert_export_scope(self.request)
        if institution is not None:
            queryset = queryset.filter(institution=institution)
```

Replace the broken block in `export_questionnaire_responses` (~line 3444):

```python
    # Filter by institution if user is not admin
    if not request.user.is_superuser:
        user_institutions = request.user.institutions.all()
        submissions_query = submissions_query.filter(patient__institution__in=user_institutions)
```
with:

```python
    # Scope exports to the user's institution (superuser/staff: all)
    institution = _assert_export_scope(request)
    if institution is not None:
        submissions_query = submissions_query.filter(
            patient__institution=institution)
```

- [x] **Step 4: Run tests to verify they pass**

```bash
venv/bin/python manage.py test promapp.tests.test_export_scoping -v 2
```
Expected: all 5 PASS.

- [x] **Step 5: Commit**

```bash
git add promapp/views.py promapp/tests/test_export_scoping.py
git commit -m "fix(security): scope questionnaire exports by institution (replace broken user.institutions)"
```

---

### Task 4: Require authentication on the unauthenticated read/validate endpoints (F8)

**Files:**
- Modify: `promapp/views.py` — function views: `get_response_fields` (~726), `add_likert_option` (~1025), `remove_likert_option` (~1087), `search_construct_scales` (~5056), `validate_dependent_item` (~3494), `validate_rule_operator` (~3506), `validate_comparison_value` (~3528), `validate_logical_operator` (~3584), `validate_rule_order` (~3591), `validate_group_order` (~3604), `validate_rule_selection` (~3617), `rule_summary` (~3637), `rule_group_summary` (~3648), `evaluate_question_rules` (~3845), `validate_equation` (~5178), `add_to_equation` (~5222)
- Test: `promapp/tests/test_endpoint_auth.py` (extend the file from Task 1)

**Interfaces:**
- Consumes: existing URL names (see `promapp/urls.py`); existing perms `promapp.view_item`, `promapp.view_constructscale`, `promapp.view_likertscale`, `promapp.view_questionnaireitemrule`.
- Produces: nothing.

Design note: `evaluate_question_rules` is called by the **patient-facing** response page (`templates/promapp/questionnaire_response.html` line 913) to decide question visibility client-side, so it may only get `@login_required` — a staff permission would break patient questionnaires. All other endpoints in this task support staff authoring UIs (item create/update, rule forms, construct equation editor) and get `@login_required` + the permission their sibling list views use. `switch_language` (~5020) is intentionally left open: it only sets the session language and is linked from public pages.

- [x] **Step 1: Write the failing tests**

Append to `promapp/tests/test_endpoint_auth.py`:

```python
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
        ('validate_rule_selection', {'rules': []}),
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
        qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)
        for name in ('rule_summary', 'rule_group_summary'):
            with self.subTest(name=name):
                resp = self.client.get(reverse(name, args=[qi.id]))
                self.assertEqual(resp.status_code, 302, name)

    def test_anon_evaluate_rules_denied(self):
        q = Questionnaire.objects.create()
        item = Item.objects.create(response_type='Number', abbreviated_item_id='t3')
        qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)
        resp = self.client.post(
            reverse('evaluate_question_rules', args=[qi.id]),
            data='{}', content_type='application/json')
        self.assertEqual(resp.status_code, 302)

    def test_logged_in_patient_still_uses_evaluate_rules(self):
        """Patient flow (questionnaire_response.html) must keep working."""
        q = Questionnaire.objects.create()
        item = Item.objects.create(response_type='Number', abbreviated_item_id='t4')
        qi = QuestionnaireItem.objects.create(questionnaire=q, item=item, question_number=1)
        patient_user = User.objects.create_user('eval_pat', 'eval_pat@t.test', 'Pass123!')
        self.client.force_login(patient_user)
        resp = self.client.post(
            reverse('evaluate_question_rules', args=[qi.id]),
            data='{}', content_type='application/json')
        self.assertEqual(resp.status_code, 200, resp.content)
```

- [x] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth -v 2
```
Expected: the new `UnauthenticatedReadEndpointsTest` anon tests FAIL (currently 200); Task 1 tests still PASS.

- [x] **Step 3: Add the decorators**

In `promapp/views.py`, add directly above each `def`:

```python
@login_required
@permission_required('promapp.view_item', raise_exception=True)
def get_response_fields(request):
```

```python
@login_required
@permission_required('promapp.view_likertscale', raise_exception=True)
def add_likert_option(request):
```

```python
@login_required
@permission_required('promapp.view_likertscale', raise_exception=True)
def remove_likert_option(request):
```

```python
@login_required
@permission_required('promapp.view_constructscale', raise_exception=True)
def search_construct_scales(request):
```

The seven `validate_*` rule views (`validate_dependent_item`, `validate_rule_operator`, `validate_comparison_value`, `validate_logical_operator`, `validate_rule_order`, `validate_group_order`, `validate_rule_selection`) each get:

```python
@login_required
@permission_required('promapp.view_questionnaireitemrule', raise_exception=True)
```

`rule_summary` and `rule_group_summary` each get:

```python
@login_required
@permission_required('promapp.view_questionnaireitemrule', raise_exception=True)
```

`evaluate_question_rules` gets ONLY (patient-facing):

```python
@login_required
def evaluate_question_rules(request, questionnaire_item_id):
```

`validate_equation` and `add_to_equation` each get:

```python
@login_required
@permission_required('promapp.view_constructscale', raise_exception=True)
```

- [x] **Step 4: Run tests to verify they pass**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth -v 2
```
Expected: all PASS (old + new).

- [x] **Step 5: Commit**

```bash
git add promapp/views.py promapp/tests/test_endpoint_auth.py
git commit -m "fix(security): require auth (and authoring perms where applicable) on read/validate endpoints"
```

---

### Task 5: Protect `treatment_type_list` and remove unrouted dead views (F9)

**Files:**
- Modify: `patientapp/views.py` — `treatment_type_list` (~line 2763); delete `diagnosis_list` / `diagnosis_detail` / `treatment_list` / `treatment_detail` (~lines 2266–2278)
- Test: `patientapp/test_institution_scoping.py` (extend with one new class — or add to `promapp/tests/test_endpoint_auth.py`; prefer the patientapp file)

**Interfaces:**
- Consumes: URL name `treatment_type_list` (`patientapp/urls.py`); auto-generated perm `patientapp.view_treatmenttype`.
- Produces: nothing.

The four list/detail views at ~2266–2278 are **not routed anywhere** (verified against `patientapp/urls.py`) and have no auth; `treatment_detail`/`diagnosis_detail` additionally use `.objects.get(pk)` (500 on missing pk). Delete them (YAGNI). `treatment_type_list` IS routed and live — it must be protected.

- [x] **Step 1: Write the failing test**

Append to `patientapp/test_institution_scoping.py`:

```python
class TreatmentTypeListAuthTest(TestCase):
    def test_anon_get_denied(self):
        from django.urls import reverse
        resp = self.client.get(reverse('treatment_type_list'))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(
            resp.headers['Location'].startswith(reverse('account_login')))

    def test_user_without_permission_gets_403(self):
        from django.urls import reverse
        user = User.objects.create_user('tty', 'tty@t.test', 'Pass123!')
        self.client.force_login(user)
        resp = self.client.get(reverse('treatment_type_list'))
        self.assertEqual(resp.status_code, 403)
```

- [x] **Step 2: Run test to verify it fails**

```bash
venv/bin/python manage.py test patientapp.test_institution_scoping -v 2
```
Expected: both FAIL (anon currently gets 200; noperm user gets 200).

- [x] **Step 3: Implement**

In `patientapp/views.py`:

```python
@login_required
@permission_required('patientapp.view_treatmenttype', raise_exception=True)
def treatment_type_list(request):
    treatment_types = TreatmentType.objects.all()
    return render(request, 'patientapp/treatment_type_list.html', {
        'treatment_types': treatment_types,
        'title': _('Treatment Types')
    })
```

Delete the four dead functions (currently ~lines 2266–2278):

```python
def diagnosis_list(request):
    diagnoses = Diagnosis.objects.all()
    return render(request, 'patientapp/diagnosis_list.html', {'diagnoses': diagnoses})

def diagnosis_detail(request, pk):
    diagnosis = Diagnosis.objects.get(pk=pk)
    return render(request, 'patientapp/diagnosis_detail.html', {'diagnosis': diagnosis})

def treatment_list(request):
    treatments = Treatment.objects.all()
    return render(request, 'patientapp/treatment_list.html', {'treatments': treatments})

def treatment_detail(request, pk):
    treatment = Treatment.objects.get(pk=pk)
    return render(request, 'patientapp/treatment_detail.html', {'treatment': treatment})
```

Before deleting, confirm they are unreferenced:

```bash
grep -rn "diagnosis_list\|diagnosis_detail\|treatment_list\|treatment_detail" patientapp/urls.py templates/ --include="*.py" --include="*.html" | grep -v "test"
```
Expected: no route references (template file names like `diagnosis_list.html` may appear — those are templates, not the views; only `views.diagnosis_list` style references matter). If a `views.<name>` reference exists, STOP and re-scope this task instead of deleting.

- [x] **Step 4: Run test to verify it passes**

```bash
venv/bin/python manage.py test patientapp.test_institution_scoping -v 2
```
Expected: PASS.

- [x] **Step 5: Commit**

```bash
git add patientapp/views.py patientapp/test_institution_scoping.py
git commit -m "fix(security): protect treatment-type list; remove unrouted unauthenticated list/detail views"
```

---

### Task 6: Fix auth-ordering 500 and the `NoReverseMatch` in `patient_portal` (F12, F13)

**Files:**
- Modify: `promapp/views.py` — `QuestionnaireResponseView.dispatch` (line ~1678)
- Modify: `patientapp/views.py` — `patient_portal` line 1662
- Test: `promapp/tests/test_endpoint_auth.py` (extend)

**Interfaces:**
- Consumes: `AccessMixin.redirect_to_login(request)` (inherited from `LoginRequiredMixin`); existing view attributes `self.permission_required` (list of perm strings) and `self.test_func(request)` (from `UserPassesTestMixin`).
- Produces: nothing.

Root cause (confirmed by traceback): `QuestionnaireResponseView` overrides `dispatch`, which therefore sits FIRST in the MRO and runs `self.get_object()` before any mixin check. `get_queryset()` reads `request.user.patient` → `AttributeError` → 500 for anonymous users (and any authenticated user without a `patient` attribute).

- [x] **Step 1: Write the failing tests**

Append to `promapp/tests/test_endpoint_auth.py`:

```python
class QuestionnaireResponseAuthOrderTest(TestCase):
    """Anonymous users must get a login redirect, never a 500."""

    def test_anon_get_redirects_to_login_not_500(self):
        from patientapp.models import Patient, Institution
        u = User.objects.create_user('qr_anon', 'qr_anon@t.test', 'Pass123!')
        # (user created but NOT logged in — anonymous request)
        resp = self.client.get(reverse('questionnaire_response', args=[
            Questionnaire.objects.create().id]))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.headers['Location'].startswith(reverse('account_login')))

    def test_authenticated_user_without_patient_profile_gets_403_or_302(self):
        """No patient profile -> test_func fails -> 403 (not 500)."""
        from promapp.models import PatientQuestionnaire
        u = User.objects.create_user('qr_nopatient', 'qr_np@t.test', 'Pass123!')
        for c in ('view_patientquestionnaire', 'add_questionnaireitemresponse',
                  'add_questionnairesubmission'):
            u.user_permissions.add(Permission.objects.get(codename=c))
        self.client.force_login(u)
        resp = self.client.get(reverse('questionnaire_response', args=[
            Questionnaire.objects.create().id]))
        self.assertIn(resp.status_code, (302, 403))
        self.assertNotEqual(resp.status_code, 500)
```

- [x] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth.QuestionnaireResponseAuthOrderTest -v 2
```
Expected: the anon test FAILS with 500 (AttributeError: 'AnonymousUser' object has no attribute 'patient'); the no-profile test FAILS with 500.

- [x] **Step 3: Implement**

In `promapp/views.py`, `QuestionnaireResponseView.dispatch` — insert the explicit checks BEFORE `self.object = self.get_object()`:

```python
    def dispatch(self, request, *args, **kwargs):
        # Enforce auth/permission/patient-profile checks BEFORE touching the
        # object: get_queryset() reads request.user.patient, which would raise
        # AttributeError (500) if reached by anonymous/non-patient users.
        # This dispatch override sits first in the MRO, so the mixin checks
        # only run later inside super().dispatch(); we mirror them here.
        if not request.user.is_authenticated:
            return self.redirect_to_login(request)
        for perm in self.permission_required:
            if not request.user.has_perm(perm):
                raise PermissionDenied(
                    'You do not have permission %s.' % perm)
        if not self.test_func(request):
            raise PermissionDenied(
                'You do not have permission to answer this questionnaire.')

        # Check if the questionnaire can be answered before proceeding with any view logic
        self.object = self.get_object()
        can_answer, next_available = self.check_interval(self.object)
        ...  # (rest of the method unchanged)
```

Ensure `PermissionDenied` is imported at the top of `promapp/views.py` (merge into the existing `django.core.exceptions` import if present, otherwise add `from django.core.exceptions import PermissionDenied`).

In `patientapp/views.py` line 1662, `patient_portal`:

```python
        return redirect('login')
```
becomes:

```python
        return redirect('account_login')
```

(`'account_login'` is the allauth URL name, see `allauth/account/urls.py`; the legacy name `'login'` does not exist in this project, which is why anonymous users currently get a 500 `NoReverseMatch`.)

- [x] **Step 4: Run tests to verify they pass**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth -v 2
```
Expected: all PASS.

- [x] **Step 5: Commit**

```bash
git add promapp/views.py patientapp/views.py promapp/tests/test_endpoint_auth.py
git commit -m "fix(security): run auth checks before get_object in QuestionnaireResponseView; fix my-portal login redirect"
```

---

### Task 7: Require login for `celery-progress/` (F11)

**Files:**
- Modify: `chaviprom/urls.py` (replace the `celery_progress` include, line ~31)
- Test: `chaviprom/tests.py` (new file)

**Interfaces:**
- Consumes: `celery_progress.views.get_progress` / `get_group_progress` (the third-party views; the package's own `urls.py` has no auth).
- Produces: URL names `celery_task_status` and `celery_group_status` at the same paths as before (`/celery-progress/<task_id>/`, `/celery-progress/g/<group_id>/`), now login-gated.

- [x] **Step 1: Write the failing test**

Create `chaviprom/tests.py`:

```python
"""Regression tests: schema-viewer route removed, celery-progress requires login."""
import uuid

from django.test import TestCase
from django.urls import reverse


class SchemaViewerRemovedTest(TestCase):
    """F7: the unauthenticated DB-schema dump must be gone (Task 8 lock-in)."""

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

    def test_logged_in_get_200(self):
        from django.contrib.auth.models import User
        u = User.objects.create_user('cel', 'cel@t.test', 'Pass123!')
        self.client.force_login(u)
        resp = self.client.get(
            reverse('celery_task_status', args=[str(uuid.uuid4())]))
        self.assertEqual(resp.status_code, 200, resp.content[:200])
```

- [x] **Step 2: Run test to verify it fails**

```bash
venv/bin/python manage.py test chaviprom -v 2
```
Expected: `CeleryProgressAuthTest.test_anon_get_denied` FAILS (currently 200; `reverse('celery_task_status')` also errors — that is expected, the URL name does not exist yet); the two `SchemaViewerRemovedTest` tests PASS already (the working-tree fix landed with this plan).

- [x] **Step 3: Implement**

In `chaviprom/urls.py`, replace:

```python
from django.urls import path, include
...
    # Celery progress tracking endpoint (not i18n prefixed)
    path('celery-progress/', include('celery_progress.urls')),
```

with:

```python
import re
from django.urls import path, include, re_path
from django.contrib.auth.decorators import login_required
from celery_progress.views import get_progress, get_group_progress
...
    # Celery progress tracking endpoint (not i18n prefixed).
    # login_required wrapper: the celery_progress package ships no auth and
    # its include is not i18n-prefixed, so we wire it explicitly here.
    re_path(r'^celery-progress/(?P<task_id>[\w-]+)/$',
            login_required(get_progress), name='celery_task_status'),
    re_path(r'^celery-progress/g/(?P<group_id>[\w-]+)/$',
            login_required(get_group_progress), name='celery_group_status'),
```

Note: keep these in the OUTER `urlpatterns` list (before `i18n_patterns`), exactly where the old include lived — the paths are not i18n-prefixed.

- [x] **Step 4: Run test to verify it passes**

```bash
venv/bin/python manage.py test chaviprom -v 2
```
Expected: all 4 PASS.

- [x] **Step 5: Commit**

```bash
git add chaviprom/urls.py chaviprom/tests.py
git commit -m "fix(security): require login for celery-progress status endpoints; lock in schema-viewer removal"
```

---

### Task 8: Lock in the working-tree fixes (F7, F10) with regression tests

**Files:**
- Test: `chaviprom/tests.py` (extend the file created in Task 7)

The two fixes below are ALREADY applied in the working tree when this plan is executed:
- `chaviprom/urls.py` — the `schema_viewer` include is commented out (F7)
- `templates/promapp/questionnaire_update.html:54` — `{{ message|safe }}` → `{{ message }}` (F10)

The `SchemaViewerRemovedTest` from Task 7 already locks in F7. This task adds the F10 lock-in.

- [x] **Step 1: Write the failing test (only fails if the fix regresses)**

Append to `chaviprom/tests.py`:

```python
class MessageEscapingTest(TestCase):
    """F10: the questionnaire update page must render messages escaped.

    The page displays rule-conflict messages that embed user-controllable
    item names; rendering them with |safe allowed stored XSS.
    """

    def test_template_escaping_not_reintroduced(self):
        from pathlib import Path
        src = (Path(__file__).resolve().parents[1]
               / 'templates' / 'promapp' / 'questionnaire_update.html').read_text()
        self.assertNotIn('{{ message|safe }}', src)
        self.assertIn('{{ message }}', src)
```

- [x] **Step 2: Run test to verify it passes**

```bash
venv/bin/python manage.py test chaviprom -v 2
```
Expected: PASS (fix already in place). If it FAILS, re-apply the working-tree fix in `templates/promapp/questionnaire_update.html` (replace `{{ message|safe }}` with `{{ message }}`) before continuing.

- [x] **Step 3: Commit**

```bash
git add chaviprom/tests.py
git commit -m "test(security): regression guards for schema-viewer removal and message escaping"
```

---

### Task 9: Harden settings defaults and re-verify the whole surface (F14 + final verification)

**Files:**
- Modify: `chaviprom/settings.py` line 42
- No new test files — verification is by re-running the sweep and the full suite.

**Interfaces:**
- Consumes: the sweep script `tmp/security_sweep/sweep.py` (update its intended-public list to match the post-fix surface before the final run).
- Produces: final evidence for the audit closure.

- [x] **Step 1: Fix the misleading `CSRF_TRUSTED_ORIGINS` default**

In `chaviprom/settings.py` line 42:

```python
CSRF_TRUSTED_ORIGINS = os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS','*').split(',')
```
becomes:

```python
# An empty default means "no extra trusted origins" (CSRF is NOT disabled).
# A bare '*' is inert on Django 6.1 (matches no origin) but is a footgun that
# invites 'https://*' style mistakes — require explicit origins.
CSRF_TRUSTED_ORIGINS = [o for o in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o]
```

- [x] **Step 2: Sanity-check CSRF still works for same-origin forms**

```bash
venv/bin/python manage.py test promapp.tests.test_endpoint_auth -v 1
```
Expected: PASS (the test client posts with CSRF enforcement off; this check is that settings load and decorators still behave).

- [x] **Step 3: Update the sweep's intended-public list and re-run it**

In `tmp/security_sweep/sweep.py`, the post-fix intended-public set for anonymous 200s should be exactly:

```python
        return path.startswith(('i18n/', 'en-gb/docs/', 'manifest.json', 'serviceworker.js',
                                'en-gb/offline/'))
```
plus exact `en-gb/` (index) and the allauth public account pages (login/reset/etc. — keep the existing allauth exclusions). Remove `celery-progress/` from the public list (now login-gated).

Re-run:

```bash
venv/bin/python tmp/security_sweep/sweep.py
```
Expected:
- "Anon GET 200" list contains ONLY intended-public routes (index, docs, allauth account pages, pwa) — no `promapp` authoring routes, no `schema-viewer`, no `treatment-types`.
- All four "anon POST" write probes return 302 to login and `evidence_before == evidence_after` (no objects created).
- The cross-institution diagnosis probe returns 403.
- "Anon GET 500" list no longer contains `en-gb/promapp/questionnaire/<uuid>/response/` or `en-gb/patientapp/my-portal/`.

- [x] **Step 4: Run the full test suite**

```bash
venv/bin/python manage.py test -v 1
```
Expected: all PASS (or only pre-existing failures, which must be recorded in the commit message / report, not fixed here).

- [x] **Step 5: Commit**

```bash
git add chaviprom/settings.py tmp/security_sweep/sweep.py
git commit -m "fix(security): empty CSRF_TRUSTED_ORIGINS default; re-verify route surface with role sweep"
```

## Verification Summary (Definition of Done)

- All 9 tasks committed; each task's tests pass in isolation.
- `venv/bin/python manage.py test` is green (modulo recorded pre-existing failures).
- Re-run sweep report (`tmp/security_sweep/report.json`) shows: zero anonymous 200s outside the intended-public set; zero anonymous writes; cross-institution probes return 403; the two former 500 routes return proper 302/403.
- No changes to `requirements.txt`, `.env`, or `sampleenv.txt`.
- Deferred items (allauth surface, admin inlines, bokeh `|safe` blocks, Celery task bodies, rate limiting) remain documented for the next audit pass.

---

## Part 2: Encryption, MFA, and transport-level hardening (F15–F25)

These tasks remediate the previously-deferred areas. Same conventions as Part 1 (TDD, commit per task).

### Task 10: Fail-closed encryption key and require a hash salt (F15, F16)

**Files:**
- Modify: `chaviprom/settings.py` (key block ~lines 270–310)
- Create: `patientapp/migrations/00XX_resalt_searchable_fields.py` (next number after the latest migration in `patientapp/migrations/`)
- Test: `chaviprom/tests.py` (extend)

**Interfaces:**
- Consumes: `django-secured-fields` 0.5.2 — `settings.SECURED_FIELDS_KEY` (list of Fernet keys, enables rotation), `settings.SECURED_FIELDS_HASH_SALT` (string; appended to the value before SHA-256 in `secured_fields/utils.py:hash_with_salt`), `secured_fields.mixins.EncryptedMixin.separator`, `secured_fields.fernet.get_fernet()`.
- Produces: settings that raise at startup when the key or salt is missing (no more repo-committed fallback key); all 6 searchable columns re-hashed under the new salt.

The six searchable columns (all in `patientapp/models.py`): `Patient.name` (line 66), `Patient.patient_id` (67), `Patient.date_of_registration` (68), `Diagnosis.date_of_diagnosis` (172), `Treatment.date_of_start_of_treatment` (220), `Treatment.date_of_end_of_treatment` (222).

- [ ] **Step 1: Write the failing test**

Append to `chaviprom/tests.py`:

```python
class EncryptionKeySettingsTest(TestCase):
    """F15: settings must fail closed without DJANGO_SECURED_FIELDS_KEY."""

    def test_missing_key_raises(self):
        import importlib
        from unittest import mock
        with mock.patch.dict('os.environ', {}, clear=False):
            os.environ.pop('DJANGO_SECURED_FIELDS_KEY', None)
            os.environ.pop('DJANGO_SECURED_FIELDS_HASH_SALT', None)
            with self.assertRaises(ValueError):
                import chaviprom.settings as s
                importlib.reload(s)
        # Restore the real module for the rest of the test run
        import chaviprom.settings as s
        import importlib
        importlib.reload(s)

    def test_missing_hash_salt_raises(self):
        import importlib
        from unittest import mock
        with mock.patch.dict('os.environ', {'DJANGO_SECURED_FIELDS_KEY':
                'WZpOFCbhA7sV8FQZPnEAwEZWxSu4g0c44JJxw6gxRpA='}, clear=False):
            os.environ.pop('DJANGO_SECURED_FIELDS_HASH_SALT', None)
            with self.assertRaises(ValueError):
                import chaviprom.settings as s
                importlib.reload(s)
        import chaviprom.settings as s
        import importlib
        importlib.reload(s)
```

(Add `import os` at the top of `chaviprom/tests.py`.)

- [ ] **Step 2: Run test to verify it fails**

```bash
venv/bin/python manage.py test chaviprom.tests.EncryptionKeySettingsTest -v 2
```
Expected: FAIL (settings currently load fine with the hardcoded fallback key and no salt).

- [ ] **Step 3: Implement the fail-closed settings**

In `chaviprom/settings.py`, replace the key block (~line 302):

```python
# Get the key from environment (with dummy default for documentation builds)
key = os.getenv('DJANGO_SECURED_FIELDS_KEY', 'WZpOFCbhA7sV8FQZPnEAwEZWxSu4g0c44JJxw6gxRpA=')
```
with:

```python
# Patient data is encrypted at rest (django-secured-fields / Fernet).
# Fail CLOSED if the key or the searchable-index salt is not configured:
# a repo-committed fallback key (former behaviour) means anyone with the
# codebase can decrypt every patient record.
# Generate a key with:  python manage.py generate_key
# For key rotation, provide a comma-separated list of keys (newest first).
key = os.getenv('DJANGO_SECURED_FIELDS_KEY')
if not key:
    raise ValueError(
        'DJANGO_SECURED_FIELDS_KEY is not set. Refusing to start: patient '
        'data encryption requires an explicit, environment-provided Fernet key.'
    )

# Salt for the searchable (exact-match) index. Must be set explicitly so the
# index is not a plain unsalted SHA-256 (precomputable for low-entropy values
# like patient IDs and dates).
# WARNING: changing the salt invalidates existing searchable lookups until
# the re-salt data migration (patientapp/migrations/00XX_resalt_searchable_fields.py)
# has run.
hash_salt = os.getenv('DJANGO_SECURED_FIELDS_HASH_SALT')
if not hash_salt:
    raise ValueError(
        'DJANGO_SECURED_FIELDS_HASH_SALT is not set. Refusing to start: the '
        'searchable index must be salted (see security audit plan, F16).'
    )
SECURED_FIELDS_HASH_SALT = hash_salt
```

(Keep the existing `process_key(key)` / `SECURED_FIELDS_KEY = [processed_key]` lines immediately after, unchanged.)

- [ ] **Step 4: Run the test again**

```bash
venv/bin/python manage.py test chaviprom.tests.EncryptionKeySettingsTest -v 2
```
Expected: both tests PASS. (Note: the test environment must have `DJANGO_SECURED_FIELDS_KEY` and `DJANGO_SECURED_FIELDS_HASH_SALT` in `.env` or the environment for the rest of the suite to load — this is also a deployment checklist item: provision both values.)

- [ ] **Step 5: Write the re-salt data migration**

Create `patientapp/migrations/00XX_resalt_searchable_fields.py` (00XX = next available number):

```python
"""
Re-hash the searchable index under the (now mandatory) SECURED_FIELDS_HASH_SALT.

Historically SECURED_FIELDS_HASH_SALT was unset, so the stored searchable
section was a plain unsalted SHA-256 of the plaintext. After the settings
change (Task 10) all new writes use the salt; this migration rewrites the
stored hash section of the six legacy searchable columns so exact-match
lookups keep working.

The Fernet (encrypted) part of the column is left untouched.
Idempotent: recomputing the hash of the decrypted value is stable.
"""
from django.db import migrations

SEARCHABLE_FIELDS = [
    ('patient', 'Patient', 'name'),
    ('patient', 'Patient', 'patient_id'),
    ('patient', 'Patient', 'date_of_registration'),
    ('patient', 'Diagnosis', 'date_of_diagnosis'),
    ('patient', 'Treatment', 'date_of_start_of_treatment'),
    ('patient', 'Treatment', 'date_of_end_of_treatment'),
]


def _resalt(apps, connection):
    from django.conf import settings
    from secured_fields.fernet import get_fernet
    from secured_fields.utils import hash_with_salt
    from secured_fields.mixins import EncryptedMixin

    separator = EncryptedMixin.separator
    fernet = get_fernet()
    with connection.cursor() as cursor:
        for app_label, model_name, field in SEARCHABLE_FIELDS:
            model = apps.get_model(app_label, model_name)
            qs = model.objects.exclude(**{f'{field}__isnull': True})
            qs = qs.exclude(**{field: ''})
            count = 0
            for raw in qs.values_list(field, flat=True).iterator(chunk_size=1000):
                if raw is None or separator not in raw:
                    continue
                encrypted_part, _, old_hash = raw.partition(separator)
                try:
                    plaintext = fernet.decrypt(encrypted_part.encode())
                except Exception:
                    # Row encrypted with a key not in SECURED_FIELDS_KEY;
                    # leave it and report (checked below).
                    continue
                value_str = plaintext.decode() if isinstance(plaintext, bytes) else str(plaintext)
                new_hash = hash_with_salt(value_str)
                cursor.execute(
                    f'UPDATE {app_label}_{model_name.lower()} '
                    f"SET {field} = %s WHERE id = %s",
                    [f'{encrypted_part}{separator}{new_hash}',
                     qs.model.objects.filter(**{f'{field}': raw}).first().id])
                count += 1
            print(f'resalted {count} rows: {app_label}.{model_name}.{field}')


class Migration(migrations.Migration):

    dependencies = [
        ('patientapp', 'REPLACE_WITH_LATEST_MIGRATION_NAME'),
    ]

    operations = [
        migrations.RunPython(_resalt, reverse_code=migrations.RunPython.noop,
                             elidable=True),
    ]
```

Before running: (a) replace `REPLACE_WITH_LATEST_MIGRATION_NAME` with the current latest `patientapp` migration name, (b) **verify the table names** (`patient_patient`, `patient_diagnosis`, `patient_treatment`) against the live DB (`\dt` or `django_migrations`), and (c) run it on a copy of production data first — it performs decrypt-then-rewrite and must be backed up.

- [ ] **Step 6: Verify the migration on a data copy**

```bash
# On a dev/backup DB with realistic rows in the six columns:
venv/bin/python manage.py migrate patientapp
# then confirm lookups still work:
venv/bin/python manage.py shell -c "
from patientapp.models import Patient
print('lookup ok:', Patient.objects.filter(patient_id='A_KNOWN_ID').exists())"
```
Expected: `resalted N rows` for each column (N > 0 on a DB that has data) and `lookup ok: True`.

- [ ] **Step 7: Commit**

```bash
git add chaviprom/settings.py chaviprom/tests.py patientapp/migrations/00XX_resalt_searchable_fields.py
git commit -m "fix(security): fail closed without Fernet key / hash salt; re-salt searchable index (F15, F16)"
```

---

### Task 11: Enforce MFA for staff and superusers (F18)
**STATUS: NOT IMPLEMENTED (accepted risk, F18 — MFA enforcement not required per owner decision).**
### Task 11: Enforce MFA for staff and superusers (F18)

**Files:**
- Create: `chaviprom/mfa_middleware.py`
- Modify: `chaviprom/settings.py` (`MIDDLEWARE` list, ~line 87; new setting `STAFF_MFA_REQUIRED`)
- Test: `chaviprom/tests.py` (extend)

**Interfaces:**
- Consumes: `allauth.mfa.utils.is_mfa_enabled(user, types)` (the exact predicate allauth's login stage uses — `allauth/mfa/stages.py:AuthenticateStage._should_handle`), `allauth.mfa.models.Authenticator` (allauth 65's MFA model: `user` FK, `type` in {totp, webauthn, recovery_codes}), URL name `mfa_index` (allauth MFA dashboard, `/en-gb/account/mfa/`).
- Produces: `StaffMFAMiddleware` — redirects authenticated staff/superuser users without an enabled TOTP/WebAuthn authenticator to `mfa_index` for enrollment, unless the path is allow-listed.

- [ ] **Step 1: Write the failing tests**

Append to `chaviprom/tests.py`:

```python
class StaffMFAMiddlewareTest(TestCase):
    """F18: staff/superuser must be pushed to MFA enrollment without a TOTP/WebAuthn device."""

    def setUp(self):
        from django.contrib.auth.models import User
        from allauth.mfa.models import Authenticator
        self.user = User.objects.create_user('mfa_staff', 'mfa@t.test', 'Pass123!')
        self.user.is_staff = True
        self.user.save()
        self.Authenticator = Authenticator

    def _client(self):
        from django.test import Client
        c = Client()
        c.force_login(self.user)
        return c

    def test_staff_without_mfa_is_redirected_to_enrollment(self):
        resp = self._client().get('/en-gb/account/profile/')
        self.assertEqual(resp.status_code, 302)
        self.assertIn('account/mfa', resp.headers['Location'])

    def test_staff_with_totp_passes(self):
        self.Authenticator.objects.create(
            user=self.user, type=self.Authenticator.Type.TOTP,
            data={'secret': 'JBSWY3DPEHPK3PXP', 'enabled': True})
        resp = self._client().get('/en-gb/account/profile/')
        self.assertEqual(resp.status_code, 200, resp.content[:300])

    def test_non_staff_user_is_not_redirected(self):
        from django.contrib.auth.models import User
        from django.test import Client
        u = User.objects.create_user('mfa_regular', 'mr@t.test', 'Pass123!')
        c = Client()
        c.force_login(u)
        resp = c.get('/en-gb/account/profile/')
        # regular user: no MFA redirect (200 profile, or whatever profile requires)
        self.assertNotIn('account/mfa', resp.headers.get('Location', ''))
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test chaviprom.tests.StaffMFAMiddlewareTest -v 2
```
Expected: `test_staff_without_mfa_is_redirected_to_enrollment` FAILS (currently 200).

- [ ] **Step 3: Implement the middleware**

Create `chaviprom/mfa_middleware.py`:

```python
"""
Require MFA enrollment for staff/superuser accounts (security audit F18).

allauth.mfa only enforces MFA at login for users who HAVE an authenticator;
nothing forces staff (PHI access) to enroll. This middleware closes that gap:
any authenticated staff/superuser without an enabled TOTP/WebAuthn
authenticator is redirected to the allauth MFA dashboard to enroll, except
on the allow-listed paths (the MFA flow itself, login/logout, account pages
that the enrollment flow needs, and static/media).
"""
from django.conf import settings
from django.shortcuts import redirect

# Paths a user may touch while (re)enrolling or while not yet enrolled.
ALLOW_PREFIXES = (
    '/en-gb/account/mfa/',          # allauth MFA dashboard/enrollment (mfa_index)
    '/account/mfa/',
    '/en-gb/account/login',         # login itself
    '/account/login',
    '/en-gb/account/logout',
    '/account/logout',
    '/static/',
    '/media/',
    '/manifest.json',
    '/serviceworker.js',
)


class StaffMFAMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if (
            getattr(settings, 'STAFF_MFA_REQUIRED', True)
            and user is not None
            and user.is_authenticated
            and (user.is_staff or user.is_superuser)
        ):
            path = request.path
            if not any(path.startswith(p) for p in ALLOW_PREFIXES):
                from allauth.mfa.models import Authenticator
                from allauth.mfa.utils import is_mfa_enabled
                if not is_mfa_enabled(
                        user, [Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN]):
                    from django.urls import reverse
                    return redirect(reverse('mfa_index'))
        return self.get_response(request)
```

In `chaviprom/settings.py`, add after the MFA cookie settings (~line 345):

```python
# Require staff/superuser accounts to enroll in MFA (chaviprom.mfa_middleware)
STAFF_MFA_REQUIRED = os.getenv('DJANGO_STAFF_MFA_REQUIRED', 'True') == 'True'
```

and insert into `MIDDLEWARE` right after `AuthenticationMiddleware` (line ~94):

```python
    'chaviprom.mfa_middleware.StaffMFAMiddleware',
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
venv/bin/python manage.py test chaviprom.tests.StaffMFAMiddlewareTest -v 2
```
Expected: all 3 PASS.

- [ ] **Step 5: Run the full suite (middleware touches every authenticated request)**

```bash
venv/bin/python manage.py test -v 1
```
Expected: no new failures. If existing tests log in staff users and hit non-account URLs, they will now redirect — extend those tests' fixtures with an `Authenticator` (TOTP, `data={'secret': 'JBSWY3DPEHPK3PXP', 'enabled': True}`) rather than weakening the middleware.

- [ ] **Step 6: Commit**

```bash
git add chaviprom/mfa_middleware.py chaviprom/settings.py chaviprom/tests.py
git commit -m "feat(security): require MFA enrollment for staff/superuser (allauth is_mfa_enabled)"
```

---

### Task 12: IP trust, custom-endpoint rate limiting, email verification, Google 500 (F17, F19, F24, F25)
**STATUS: PARTIAL — only F25 (social login removal) implemented; F17/F19/F24 accepted as risk (see Decision Log).**
### Task 12: IP trust, custom-endpoint rate limiting, email verification, Google 500 (F17, F19, F24, F25)

**Files:**
- Create: `chaviprom/ratelimit_middleware.py`
- Modify: `chaviprom/settings.py` (`MIDDLEWARE`, new settings; `SOCIALACCOUNT_ENABLED`)
- Modify: `.env` and `sampleenv.txt` (email verification)
- Test: `chaviprom/tests.py` (extend)

**Interfaces:**
- Consumes: Django settings + in-memory store (see constraint below); allauth 65 `SOCIALACCOUNT_ENABLED` setting (disables the socialaccount app including the Google provider URLs that currently 500).
- Produces: `SimpleRateLimitMiddleware` — per-process sliding-window limiter for a configured endpoint list; returns HTTP 429 when exceeded.

Constraint (be honest about it): production runs gunicorn with **5 worker processes** (`gunicorn.conf.py`), so an in-memory limiter is per-process — the effective ceiling is ~5× the configured limit. This is a mitigation, not a strict cap; if a strict cap is ever required, move to a shared backend (Redis). Do NOT add a new dependency (Global Constraints).

- [ ] **Step 1: Write the failing tests**

Append to `chaviprom/tests.py`:

```python
class RateLimitMiddlewareTest(TestCase):
    """F19: configured AJAX endpoints get per-process rate limiting."""

    def test_exceeding_limit_returns_429(self):
        from django.test import override_settings
        with override_settings(RL_ENDPOINTS={
            '/en-gb/promapp/questionnaire/x/draft/': 3}, RL_WINDOW_SECONDS=60):
            client = self.client
            # 3 allowed, 4th rejected
            for i in range(3):
                resp = client.get('/en-gb/promapp/questionnaire/x/draft/')
                self.assertNotEqual(resp.status_code, 429, f'call {i} got 429')
            resp = client.get('/en-gb/promapp/questionnaire/x/draft/')
            self.assertEqual(resp.status_code, 429)

    def test_unlisted_path_is_not_limited(self):
        from django.test import override_settings
        with override_settings(RL_ENDPOINTS={'/en-gb/account/profile/': 1},
                               RL_WINDOW_SECONDS=60):
            for _ in range(5):
                resp = self.client.get('/en-gb/promapp/questionnaire/x/draft/')
                self.assertNotEqual(resp.status_code, 429)
```

NOTE: the test path `/en-gb/promapp/questionnaire/x/draft/` must not resolve to a real route for the limit test to observe the middleware's 429 instead of a 404 from the view. If it does resolve (UUID route), pick a different sentinel path that still 404s AFTER the middleware — the middleware runs before URL resolution, so any path string works; keep it path-like for realism.

- [ ] **Step 2: Run tests to verify they fail**

```bash
venv/bin/python manage.py test chaviprom.tests.RateLimitMiddlewareTest -v 2
```
Expected: FAIL (no such middleware; `RL_ENDPOINTS` unknown).

- [ ] **Step 3: Implement the middleware**

Create `chaviprom/ratelimit_middleware.py`:

```python
"""
Minimal in-memory per-process rate limiter for selected AJAX endpoints
(security audit F19). No new dependencies.

Known limitation: with multiple gunicorn workers the limit is per-process
(effective cap ~= workers * RL_ENDPOINTS limit). Adequate as a mitigation
against runaway autosave / enumeration; use a shared backend (Redis) if a
strict global cap is ever required.
"""
import threading
import time

from django.conf import settings


class _Bucket:
    __slots__ = ('timestamps',)

    def __init__(self):
        self.timestamps = []


class SimpleRateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self._lock = threading.Lock()
        self._buckets = {}

    def __call__(self, request):
        endpoints = getattr(settings, 'RL_ENDPOINTS', None)
        if endpoints and request.path in endpoints:
            limit = endpoints[request.path]
            window = getattr(settings, 'RL_WINDOW_SECONDS', 60)
            ip = request.META.get('REMOTE_ADDR', '?')
            key = (request.path, ip)
            now = time.monotonic()
            with self._lock:
                bucket = self._buckets.get(key)
                if bucket is None:
                    bucket = self._buckets[key] = _Bucket()
                # prune outside the window
                bucket.timestamps = [t for t in bucket.timestamps if now - t < window]
                if len(bucket.timestamps) >= limit:
                    response = self._reject(request)
                    return response
                bucket.timestamps.append(now)
        return self.get_response(request)

    @staticmethod
    def _reject(request):
        from django.http import JsonResponse
        return JsonResponse(
            {'error': 'Too many requests. Please slow down.'}, status=429)
```

In `chaviprom/settings.py`, add:

```python
# Per-process rate limits for high-churn AJAX endpoints (security F19).
# Keys are full paths (i18n-prefixed with the default language en-gb).
# Value = max requests per RL_WINDOW_SECONDS per IP per process.
RL_WINDOW_SECONDS = 60
RL_ENDPOINTS = {
    '/en-gb/promapp/questionnaire/<uuid>/draft/': 30,   # autosave (pattern matched at runtime)
    '/en-gb/patientapp/patients/search-api/': 30,
    '/en-gb/promapp/questionnaire/<uuid>/evaluate-rules/': 30,
    '/en-gb/promapp/switch-language/': 30,
}
```

Because the draft/evaluate-rules paths contain UUIDs, exact path matching misses them. Extend the middleware's match to support a `'<uuid>'` segment: replace the `if endpoints and request.path in endpoints:` line with:

```python
        if endpoints and self._matches(request.path, endpoints):
```
and add:

```python
    @staticmethod
    def _matches(path, endpoints):
        for pattern in endpoints:
            if '<' in pattern:
                # segment-wise match; only <uuid> is supported
                p_parts = pattern.strip('/').split('/')
                r_parts = path.strip('/').split('/')
                if len(p_parts) != len(r_parts):
                    continue
                ok = True
                for pp, rp in zip(p_parts, r_parts):
                    if pp == '<uuid>':
                        if len(rp) != 36 or rp.count('-') != 4:
                            ok = False
                            break
                    elif pp != rp:
                        ok = False
                        break
                if ok:
                    return True
            elif path == pattern:
                return True
        return False
```
and look up the limit via the matched pattern (return the pattern from `_matches` and use it for the key). Update `_matches` accordingly:

```python
    @staticmethod
    def _match(path, endpoints):
        """Return the matching endpoint pattern (exact or <uuid>-segment), or None."""
        import uuid as _uuid
        for pattern in endpoints:
            if '<' in pattern:
                p_parts = pattern.strip('/').split('/')
                r_parts = path.strip('/').split('/')
                if len(p_parts) != len(r_parts):
                    continue
                for pp, rp in zip(p_parts, r_parts):
                    if pp == '<uuid>':
                        try:
                            _uuid.UUID(rp)
                        except ValueError:
                            break
                    elif pp != rp:
                        break
                else:
                    return pattern
            elif path == pattern:
                return pattern
        return None
```
Use it in `__call__`:

```python
        if endpoints:
            pattern = self._match(request.path, endpoints)
            if pattern is not None:
                limit = endpoints[pattern]
                ...
                key = (pattern, ip)
```

Insert into `MIDDLEWARE` (after `CommonMiddleware`, before `CsrfViewMiddleware` is fine — it only reads the path):

```python
    'chaviprom.ratelimit_middleware.SimpleRateLimitMiddleware',
```

- [ ] **Step 4: Email verification + social login (F24, F25)**

In `chaviprom/settings.py`, set (near the other ACCOUNT_ settings, ~line 325):

```python
# Social login is not configured (no Google client credentials in the
# deployment) — its URLs currently 500 for anonymous users (F25). Disable the
# whole socialaccount surface until a provider is actually configured.
SOCIALACCOUNT_ENABLED = False
```

Change `DJANGO_ACCOUNT_EMAIL_VERIFICATION` in **both** `.env` (line 49) and `sampleenv.txt` from `optional` to `mandatory`:

```
DJANGO_ACCOUNT_EMAIL_VERIFICATION=mandatory
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
venv/bin/python manage.py test chaviprom -v 2
```
Expected: all PASS. Also verify the Google routes are gone:

```bash
venv/bin/python manage.py shell -c "
from django.urls import resolve
try:
    resolve('/en-gb/account/google/login/')
    print('STILL ROUTED (bad)')
except Exception as e:
    print('ok, unrouted:', e.__class__.__name__)"
```
Expected: `ok, unrouted: Resolver404`.

- [ ] **Step 6: Commit**

```bash
git add chaviprom/ratelimit_middleware.py chaviprom/settings.py chaviprom/tests.py .env sampleenv.txt
git commit -m "fix(security): per-process rate limits on AJAX endpoints; disable unconfigured social login; mandatory email verification"
```

---

### Task 13: IP-trust hardening and Celery cleanup (F17, F20, F21)
**STATUS: NOT IMPLEMENTED (F17/F20/F21 accepted as risk per owner decision — see Decision Log).**
### Task 13: IP-trust hardening and Celery cleanup (F17, F20, F21)

**Files:**
- Modify: `chaviprom/settings.py` (broker default check ~line 772; proxy trust settings ~line 669)
- Modify: `chaviprom/adapter.py` (document the trust model)
- Modify: `patientapp/tasks.py` (`generate_plots_batch_task` signature/docstring, line 18) and its caller `patientapp/views.py` (`dispatch_plot_tasks`, ~line 1544)
- Test: `chaviprom/tests.py` (extend)

**Interfaces:**
- Consumes: existing `CELERY_BROKER_URL` setting; the plot-dispatch call `generate_plots_batch_task.delay(patient_id, plots, filters, user_id)` in `dispatch_plot_tasks`.
- Produces: broker default that refuses non-local hosts; task signature without the misleading unused `user_id`.

- [ ] **Step 1: Write the failing test**

Append to `chaviprom/tests.py`:

```python
class CeleryBrokerDefaultTest(TestCase):
    """F20: the guest:guest broker default must not be reachable off localhost."""

    def test_default_broker_is_local_only(self):
        from django.conf import settings as dj_settings
        import urllib.parse
        url = dj_settings.CELERY_BROKER_URL
        host = urllib.parse.urlparse(url).hostname
        # Either env-provided or the local default; assert the default, if
        # used, is loopback-only and never carries remote guest credentials.
        if 'guest:guest' in url:
            self.assertIn(host, ('localhost', '127.0.0.1'))
```

- [ ] **Step 2: Run test to verify it passes-or-fails based on current env**

```bash
venv/bin/python manage.py test chaviprom.tests.CeleryBrokerDefaultTest -v 2
```
Expected: PASS on this dev box (default is `localhost`); this test guards against someone changing the default to a remote host. (If `.env` sets a remote `CELERY_BROKER_URL`, fix the env, not the test.)

- [ ] **Step 3: Add a startup guard**

In `chaviprom/settings.py`, after the `CELERY_BROKER_URL` line (~772), add:

```python
# Refuse to boot with the guest:guest default pointed at anything but
# loopback (security F20): guest credentials on a reachable broker are a
# trivial credential for anyone who can reach the broker port.
if 'guest:guest' in CELERY_BROKER_URL:
    import urllib.parse as _urlparse
    _host = _urlparse.urlparse(CELERY_BROKER_URL).hostname
    if _host not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError(
            f'CELERY_BROKER_URL uses default guest:guest credentials at '
            f'{_host!r}; configure a real broker account or a local broker.'
        )
```

- [ ] **Step 4: Remove the unused `user_id` from the plot task (F21)**

In `patientapp/tasks.py`, change the task signature and docstring (lines 18–27):

```python
@shared_task(bind=True)
def generate_plots_batch_task(self, patient_id, plots, filters):
    """
    Generate multiple plots in a single task with progress tracking.

    Authorization happens at the view layer (dispatch_plot_tasks enforces
    view_patient + institution scoping via get_accessible_patient_or_404)
    BEFORE this task is enqueued; the task performs no independent access
    check (workers are trusted with the same DB access the web process has).

    Args:
        patient_id: UUID string of the patient
        plots: List of {'type': 'construct'|'composite'|'item', 'id': uuid_string}
        filters: Dict of filter parameters
    """
```
(remove the `user_id` parameter and its docstring line; the loop body does not reference it — verified by `grep -n "user_id" patientapp/tasks.py` showing only the signature/docstring).

In `patientapp/views.py` `dispatch_plot_tasks` (line 1592), change the `.delay(...)` call:

```python
task = generate_plots_batch_task.delay(
    patient_id=str(pk),
    plots=plots,
    filters=filters,
)
```
(i.e. delete the `user_id=request.user.id,` line; the remaining kwargs are exactly those above).

- [ ] **Step 5: Document the X-Real-IP trust model (F17)**

In `chaviprom/adapter.py`, extend the class docstring of `CustomAccountAdapter` with:

```
    SECURITY NOTE (audit F17):
    Production sets ALLAUTH_TRUSTED_CLIENT_IP_HEADER='X-Real-IP' and
    ALLAUTH_TRUSTED_PROXY_COUNT=1, i.e. allauth trusts the FIRST hop.
    Therefore the edge proxy MUST (a) run on a trusted, IP-restricted
    machine and (b) strip any client-supplied X-Real-IP and set it itself
    (e.g. nginx: real_ip from the allow-listed upstream; or use
    'proxy_set_header X-Real-IP $remote_addr' only after rejecting
    pre-existing X-Real-IP headers). Until that is verified, allauth's
    per-IP rate limits (login, password reset, login-by-code) can be
    bypassed by rotating X-Real-IP.
```

No code change: the trust settings stay (they are correct *given* a sanitized edge); the deploy checklist gains the verification step.

- [ ] **Step 6: Run the plot smoke test**

```bash
venv/bin/python manage.py test patientapp promapp -v 1 -k plot
venv/bin/python manage.py test chaviprom -v 1
```
Expected: PASS (plot task still dispatches; no `user_id` references remain — `grep -rn "user_id" patientapp/tasks.py` shows none).

- [ ] **Step 7: Commit**

```bash
git add chaviprom/settings.py chaviprom/adapter.py chaviprom/tests.py patientapp/tasks.py patientapp/views.py
git commit -m "fix(security): guard guest broker default; drop unused user_id from plot task; document X-Real-IP trust"
```

---

### Task 14: Remove the dead OTP layer and the misleading test artifact (F18 hygiene)
**STATUS: NOT IMPLEMENTED (F18 hygiene; accepted as risk).**
### Task 14: Remove the dead OTP layer and the misleading test artifact (F18 hygiene)

**Files:**
- Modify: `chaviprom/urls.py` (remove commented-out `secure_otp_views` import + `RateLimitedLoginView` line, ~lines 20–30)
- Modify: `chaviprom/settings.py` (`MIDDLEWARE`: remove the two commented-out `security_middleware` lines, ~lines 95–97)
- Delete: `security_test_results.json` (result of the removed custom OTP layer; all-PASS result no longer describes this codebase)

**Interfaces:**
- Consumes: nothing (pure cleanup of dead references to modules that no longer exist: `chaviprom/secure_otp_views.py` and `chaviprom/security_middleware.py` are absent — confirmed by `ls chaviprom/`).
- Produces: nothing.

- [ ] **Step 1: Confirm the modules are gone and the references dead**

```bash
ls chaviprom/secure_otp_views.py chaviprom/security_middleware.py 2>&1   # both "No such file"
grep -rn "secure_otp_views\|security_middleware" --include="*.py" chaviprom/ promapp/ patientapp/ providerapp/
```
Expected: only the commented-out lines in `chaviprom/urls.py` and `chaviprom/settings.py`.

- [ ] **Step 2: Remove the dead references**

In `chaviprom/urls.py`, delete:

```python
#from chaviprom.secure_otp_views import RateLimitedLoginView, RateLimitedPasswordResetView
```
and the commented line

```python
    # path('account/login/', RateLimitedLoginView.as_view(), name='login'),
```
(keep the active `PatientLoginView` line and its explanatory comment — the comment about "Custom login view" stays).

In `chaviprom/settings.py` `MIDDLEWARE`, delete the two commented lines:

```python
    # 'django_otp.middleware.OTPMiddleware',
    # 'chaviprom.security_middleware.SecureOTPMiddleware',  # Enhanced OTP security
    # 'chaviprom.security_middleware.OTPAuditMiddleware',   # OTP audit logging
```

- [ ] **Step 3: Delete the artifact**

```bash
git rm security_test_results.json
```

- [ ] **Step 4: Verify the app boots and routes resolve**

```bash
venv/bin/python manage.py check
venv/bin/python manage.py test chaviprom -v 1
```
Expected: `System check identified no issues` and tests PASS.

- [ ] **Step 5: Commit**

```bash
git commit -m "chore(security): remove dead references to deleted custom OTP layer and stale test artifact"
```

---

### Task 15: Final re-verification of the whole surface
**STATUS: SUPERSEDED — final verification performed with the reduced scope; see Decision Log.
### Task 15: Final re-verification of the whole surface

**Files:**
- No source changes. `tmp/security_sweep/sweep.py` and `tmp/security_sweep/report.json` (regenerated).

- [ ] **Step 1: Re-run the route sweep**

```bash
venv/bin/python tmp/security_sweep/sweep.py
```
Expected (cumulative, Tasks 1–14 applied):
- "Anon GET 200" contains ONLY: index, `en-gb/docs/*`, `manifest.json`, `serviceworker.js`, `en-gb/offline/`, and allauth **login/reset** pages — and NO `account/google/*` (F25 fix), no `celery-progress/*` (Task 7), no `schema-viewer` (Task 7/8), no promapp authoring routes (Tasks 1/4), no `treatment-types` (Task 5).
- "Anon GET 500" no longer contains `questionnaire/<uuid>/response/` (Task 6), `my-portal` (Task 6), or any `account/google/*` (Task 12).
- All four anon POST write probes: 302 to login, `evidence_before == evidence_after`.
- Cross-institution diagnosis probe: 403 (Task 2).

- [ ] **Step 2: Full test suite**

```bash
venv/bin/python manage.py test -v 1
```
Expected: green (record any pre-existing failures explicitly, with reasons).

- [ ] **Step 3: `manage.py check` and a boot smoke test with the new fail-closed settings**

```bash
venv/bin/python manage.py check
# and confirm the fail-closed guards actually fire (they must):
env -u DJANGO_SECURED_FIELDS_KEY DJANGO_SETTINGS_MODULE=chaviprom.settings venv/bin/python -c "import chaviprom.settings" 2>&1 | tail -1
```
Expected: check clean; the last command prints the `ValueError` about the missing key.

- [ ] **Step 4: Archive the final evidence**

```bash
cp tmp/security_sweep/report.json tmp/security_sweep/report-post-fix.json
git add tmp/security_sweep/
git commit -m "test(security): post-fix route sweep evidence"
```

## Updated Verification Summary (Definition of Done)

All of the previous Part 1 criteria, plus:
- Tasks 10–14 committed; `chaviprom/tests.py` green (encryption-key fail-closed, MFA middleware, rate limiting, broker guard, post-fix sweep).
- Boot fails closed without `DJANGO_SECURED_FIELDS_KEY` / `DJANGO_SECURED_FIELDS_HASH_SALT` (verified by the `env -u` smoke test, Task 15 Step 3).
- Re-salt migration verified on a data copy; searchable lookups still work after it.
- Staff without a TOTP/WebAuthn authenticator are redirected to `/en-gb/account/mfa/`; staff with one pass through.
- `X-Real-IP` trust documented with the explicit edge-proxy requirement (F17) — deployment checklist, not code.
- No new dependencies anywhere in the plan.
- Remaining deferred items (now explicitly smaller): database least-privilege review, TLS-termination/backup-encryption infrastructure review, and moving the rate limiter to a shared backend if a strict global cap is ever required.

---

## Decision Log (2026-12-02)

**Implemented** (this session, all tasks committed; post-fix sweep + full suite green):
- Tasks 1–9 (F1–F14): unauthenticated-write protection, institution scoping, export scoping, read-endpoint auth, dead-view removal, auth-ordering fix, celery-progress gate, regression locks, CSRF default.
- Task 10 (F15): fail-closed Fernet key (the F16 half was rolled back — see accepted risk above).
- F25 (social login): `allauth.socialaccount` + google provider removed from `INSTALLED_APPS` (in allauth 65 `SOCIALACCOUNT_ENABLED` means "is installed", so the flag alone cannot work); `login.html`/`profile_base.html` updated; `templates/socialaccount/connections.html` deleted. `/en-gb/account/google/*` now 404.

**Accepted risk — explicitly NOT fixed** (owner decision, 2026-12-02):
- F16 (searchable-index salt) — **initially implemented, then rolled back at owner request** (it blocked a production deploy because the env var had to be provisioned before boot). The fail-closed guard, `SECURED_FIELDS_HASH_SALT` setting, salt env vars, and the salt-specific test were removed; the searchable index runs unsalted again (original behaviour). The key fail-closed guard (F15) remains. Migration `0033_resalt_searchable_fields` stays in the codebase as a harmless no-op without a salt (it was re-run on the dev DB after the rollback to restore the unsalted hashes); if a salt is ever configured later, re-run it against each database (see the note in `settings.py`).
- F17 (X-Real-IP trusted-header trust model) — deployment checklist item only.
- F18 (MFA enforcement for staff) — `allauth.mfa` remains enrollment-based.
- F19 (rate limiting on custom AJAX endpoints).
- F20 (Celery guest:guest broker default; production must set a real broker env).
- F21 (unused `user_id` in `generate_plots_batch_task` — view-layer authorization remains the control).
- F22/F23 (informational: bokeh `|safe` guard rule; admin surface awareness).
- F24 (email-verification env value left as-is).

**Post-fix verification evidence** (2026-12-02):
- Full suite: 351 tests, all pass (baseline was 312).
- Sweep (`tmp/security_sweep/sweep.py`, re-run post-fix): anon 200s limited to allauth login/reset/confirm pages; all four anon write probes → 302 to login with 0 objects created; cross-institution diagnosis probe → 403; schema-viewer → 404; `get-response-fields`/`search-construct-scales`/`treatment-types`/`celery-progress` → 302; the two former anon-500 routes (`questionnaire/<uuid>/response/`, `my-portal/`) now 302.
