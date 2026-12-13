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
