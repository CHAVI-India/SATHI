"""WCAG a11y regression tests — patient portal."""
import re

from django.utils import timezone

from chaviprom.a11y_test_utils import A11yBaseTest
from patientapp.models import Institution
from promapp.models import (
    PatientQuestionnaire,
    QuestionnaireSubmission,
    SubmissionStateChoices,
)
from promapp.tests.test_questionnaire_drafts import (
    make_item, make_questionnaire,
)


class PortalA11yBase(A11yBaseTest):
    """Patient with an assigned questionnaire (one Text item) plus one FINAL
    submission — so the portal renders available_items AND the response-
    history table/toggle. Reuses the draft-suite builders (same models, no
    encryption needed: names stay NULL)."""

    def setUp(self):
        self.patient_user = self.create_patient_user()
        self.patient = self.patient_user.patient
        self.institution = Institution.objects.create(name='Portal A11y Inst')
        self.q = make_questionnaire('PortalA11y')
        self.qi = make_item(self.q, 1, 'A11y Text Item')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.patient, questionnaire=self.q,
            display_questionnaire=True)
        self.submission = QuestionnaireSubmission.objects.create(
            patient=self.patient, patient_questionnaire=self.pq,
            submission_state=SubmissionStateChoices.FINAL,
            submission_date='2026-12-01 10:00:00')
        self.client.force_login(self.patient_user)

    def _portal_html(self):
        return self.client.get('/en-gb/patientapp/my-portal/').content.decode()


class PortalItemFilterTest(PortalA11yBase):
    """P1/P2/P3: filter options keyboard-operable, button state exposed, search labelled."""

    def test_item_options_are_real_buttons(self):
        content = self._portal_html()
        self.assertIn('<button type="button" class="item-option', content)
        self.assertIn('aria-pressed=', content)

    def test_filter_button_exposes_expanded_state_and_controls(self):
        content = self._portal_html()
        self.assertIn('id="item-filter-button"', content)
        self.assertIn('aria-expanded="false"', content)
        self.assertIn('aria-controls="item-filter-dropdown"', content)

    def test_search_input_is_labelled(self):
        content = self._portal_html()
        m = re.search(r'<input[^>]*id="item-search"[^>]*>', content)
        self.assertIsNotNone(m, 'search input not found')
        self.assertIn('aria-label=', m.group(0))


class PortalStatusAndTableTest(PortalA11yBase):
    """P4/P5/P6: HTMX updates announced; toggle state exposed; table scoped."""

    def test_plots_container_has_live_status_region(self):
        content = self._portal_html()
        self.assertIn('id="plots-status"', content)
        self.assertIn('aria-live="polite"', content)
        # the htmx update handler restores focus to the filter button
        self.assertIn('itemFilterButton.focus()', content)

    def test_history_toggle_exposes_expanded_state(self):
        content = self._portal_html()
        self.assertIn('id="toggle-response-history"', content)
        self.assertIn('aria-expanded="false"', content)

    def test_history_table_cells_are_scoped(self):
        content = self._portal_html()
        self.assertIn('scope="col"', content)
        self.assertIn('aria-hidden="true"', content)  # decorative section icons
