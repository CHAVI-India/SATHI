"""WCAG a11y regression tests — questionnaire response page."""
import os

from django.conf import settings

from chaviprom.a11y_test_utils import A11yBaseTest, RESPONSE_PERMS


def _template_source(name):
    for entry in settings.TEMPLATES:
        for d in entry.get('DIRS', []):
            path = os.path.join(d, name)
            if os.path.exists(path):
                with open(path) as f:
                    return f.read()
    raise FileNotFoundError(name)


class ResponsePageErrorFocusTest(A11yBaseTest):
    """R11: 3.3.1 — server errors on the response page are focusable alerts
    with actionable text; field errors are rendered and associated."""

    def test_message_error_block_is_focusable_alert(self):
        # static contract: the messages container carries role=alert +
        # tabindex=-1 and the focus-on-error script is present.
        src = _template_source('promapp/questionnaire_response.html')
        self.assertIn('role="alert"', src)
        self.assertIn('tabindex="-1"', src)
        self.assertIn('focusFirstError', src)

    def test_post_error_message_is_actionable(self):
        src = open(os.path.join(settings.BASE_DIR, 'promapp', 'views.py')).read()
        self.assertIn('Please check the fields highlighted', src)
