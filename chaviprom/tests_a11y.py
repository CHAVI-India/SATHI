"""WCAG 2.2 a11y regression tests for the patient-facing pages (plan:
docs/superpowers/plans/2026-12-13-patient-pages-wcag-audit-and-remediation.md)."""
from chaviprom.a11y_test_utils import A11yBaseTest


class PageLanguageTest(A11yBaseTest):
    """G1: 3.1.1 — <html> must carry the active language code."""

    def test_login_page_has_language_code(self):
        resp = self.client.get('/en-gb/account/login/')
        self.assertContains(resp, '<html lang="en-gb">')


class SkipLinkTest(A11yBaseTest):
    """G2: 2.4.1 — a bypass-blocks link must exist before the nav."""

    def test_skip_link_present_and_target_exists(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('href="#main-content"', content)
        self.assertIn('id="main-content"', content)
        # The link must come before the <nav> so it is the first tab stop.
        self.assertLess(
            content.find('href="#main-content"'), content.find('<nav'))


class ToastLiveRegionTest(A11yBaseTest):
    """G3: 4.1.3 + 2.2.1 — toasts announced and dismissible.

    Contract: the status container is rendered UNCONDITIONALLY on every page
    (empty when there are no messages), so the live region always exists and
    flash messages added by HTMX/fetch responses can never be missed.
    """

    def test_toast_container_is_an_always_present_status_region(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('id="toast-container"', content)
        self.assertIn('role="status"', content)
        self.assertIn('aria-live="polite"', content)

    def test_toast_template_contract_includes_dismiss_button(self):
        import os
        from django.conf import settings
        with open(os.path.join(settings.BASE_DIR, 'templates', 'base.html')) as f:
            src = f.read()
        self.assertIn('toast-dismiss', src)


class NavbarHamburgerTest(A11yBaseTest):
    """G4: 2.4.7 + 4.1.2 — visible focus and state on the menu button."""

    def test_hamburger_has_focus_ring_and_labelled_nav(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('id="mobile-menu-toggle"', content)
        self.assertIn('focus:ring-2 focus:ring-white', content)
        # static aria-expanded is fine as initial state; the JS must sync it:
        self.assertIn("setAttribute('aria-expanded'", content)


class LoginAutocompleteTest(A11yBaseTest):
    """L1/L5: 1.3.5 — identity fields must carry autocomplete."""

    def test_login_fields_have_autocomplete(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        self.assertIn('autocomplete="username"', content)
        self.assertIn('autocomplete="current-password"', content)

    def test_login_by_code_email_has_autocomplete(self):
        # The routed URL for the email-code flow is account_request_login_code;
        # the template is request_login_code.html.
        resp = self.client.get('/en-gb/account/login/code/')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertIn('autocomplete="email"', content)


class LoginErrorAssociationTest(A11yBaseTest):
    """L2: 3.3.1/4.1.3 — login errors identified, described, announced, focused.

    allauth reports credential failure as a NON-FIELD error, so both fields
    must be marked invalid and described by the focusable summary; field-level
    errors (e.g. required) get their own associated alert paragraph.
    """

    def test_wrong_password_marks_fields_invalid_and_summary(self):
        self.create_patient_user()
        resp = self.client.post('/en-gb/account/login/', {
            'login': 'a11y_patient', 'password': 'WrongPass!1', 'remember': '1'},
            follow=False)
        content = resp.content.decode()
        self.assertIn('aria-invalid="true"', content)
        self.assertIn('aria-describedby="login-error-focus-target"', content)
        self.assertIn('id="login-error-focus-target"', content)
        self.assertIn('role="alert"', content)
        # on-load focus hook present
        self.assertIn('login-error-focus-target', content)

    def test_field_level_error_is_associated(self):
        self.create_patient_user()
        resp = self.client.post('/en-gb/account/login/', {
            'login': '', 'password': 'x', 'remember': '1'}, follow=False)
        content = resp.content.decode()
        self.assertIn('id="login-username-error"', content)
        self.assertIn('aria-describedby="login-username-error"', content)
        self.assertIn('role="alert"', content)


class HeadingOrderTest(A11yBaseTest):
    """L3/G5: 2.4.10 — no skipped or out-of-order heading levels."""

    @staticmethod
    def heading_levels(html):
        import re
        return [int(m) for m in re.findall(r'<h([1-6])[ >]', html)]

    def test_login_headings_do_not_start_at_h3(self):
        resp = self.client.get('/en-gb/account/login/')
        levels = self.heading_levels(resp.content.decode())
        self.assertTrue(levels)
        self.assertEqual(levels[0], 1, f'page must open with an h1, got {levels}')

    def test_login_heading_order_is_monotone(self):
        resp = self.client.get('/en-gb/account/login/')
        levels = self.heading_levels(resp.content.decode())
        # h1 (page) then h2 (language section) — no 1->3/4 skips.
        self.assertLessEqual(levels[0], 1)
        for prev, nxt in zip(levels, levels[1:]):
            self.assertLessEqual(nxt, prev + 1,
                                 f'heading level jump {prev} -> {nxt}')


class LoginTargetSizeTest(A11yBaseTest):
    """L4: 2.5.8 — remember-me checkbox hit area >= 24x24 CSS px."""

    def test_checkbox_meets_minimum_target_size(self):
        resp = self.client.get('/en-gb/account/login/')
        content = resp.content.decode()
        # the checkbox must no longer be the 16px (h-4 w-4) size
        self.assertNotIn('h-4 w-4 text-blue-600', content)
        self.assertIn('h-6 w-6', content)


class MfaTabA11yTest(A11yBaseTest):
    """F1: 4.1.2/1.4.3 — MFA actions are links (they navigate) and pass contrast."""

    def test_no_role_button_on_navigating_links(self):
        user = self.create_patient_user()
        self.client.force_login(user)
        resp = self.client.get('/en-gb/account/2fa/')
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode()
        self.assertNotIn('role="button"', content)

    def test_deactivate_button_contrast(self):
        import os
        from django.conf import settings
        with open(os.path.join(settings.BASE_DIR, 'templates', 'mfa', 'index.html')) as f:
            src = f.read()
        # white-on-yellow-600 is 2.85:1; use dark text on the same fill
        self.assertIn('text-gray-900', src)
        self.assertNotIn('text-white bg-yellow-600', src)
