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


class PortalPlotA11yTest(A11yBaseTest):
    """P7: 1.1.1/4.1.2 — plots named; loading state announced; data alternative.

    Note: Bokeh 3.10 has no ARIA pass-through on figures, so the figure
    attributes are future-proofing; the real alternative is the visible
    card text (item name, latest response, count) plus a per-plot caption.
    """

    def test_plot_figure_carries_aria_label(self):
        import inspect
        import patientapp.utils as u
        src = inspect.getsource(u)
        self.assertIn('.aria_label =', src)
        self.assertIn('.aria_roledescription =', src)
        self.assertGreaterEqual(src.count('.aria_label ='), 4, 'all four figure() call sites')

    def test_plot_container_marks_busy_while_loading(self):
        from promapp.tests_a11y import _template_source
        src = _template_source('patientapp/partials/patient_portal_plots.html')
        self.assertIn('aria-busy', src)
        self.assertIn('aria-live', src)
        # non-visual data alternative: the latest-value box + response count
        # already exist; assert the plot card also exposes the series name as text
        self.assertIn('plot_data.item.name', src)


def _tpl(path):
    import os
    from django.conf import settings
    for entry in settings.TEMPLATES:
        for d in entry.get('DIRS', []):
            p = os.path.join(d, path)
            if os.path.exists(p):
                with open(p) as f:
                    return f.read()
    raise FileNotFoundError(path)


class PortalMediaCardTest(A11yBaseTest):
    """P8/P9/P10: keyboard-enlarge, dialog semantics, contrast, quiet icons."""

    def setUp(self):
        self.user = self.create_patient_user()
        self.client.force_login(self.user)

    @staticmethod
    def _card_src():
        return _tpl('patientapp/partials/patient_portal_media_card.html')

    def test_enlarge_is_a_real_button(self):
        import re
        src = self._card_src()
        # image wrapped in a <button> (keyboard + SR), not onclick on <img>
        self.assertIn('<button type="button" class="media-enlarge', src)
        self.assertIsNone(re.search(r'<img[^>]*onclick=', src))

    def test_modal_is_a_dialog_with_close_and_esc(self):
        src = _tpl('patientapp/patient_portal.html')
        # the dialog is built in JS; the contract is on the setAttribute calls
        self.assertIn("setAttribute('role', 'dialog')", src)
        self.assertIn("setAttribute('aria-modal', 'true')", src)
        self.assertIn("setAttribute('aria-labelledby', 'media-modal-title')", src)
        self.assertIn('media-modal-close', src)
        self.assertIn("'Escape'", src)
        self.assertIn('prevFocus.focus()', src)

    def test_empty_state_contrast_fixed(self):
        src = self._card_src()
        self.assertNotIn('text-gray-400 italic', src)
        self.assertIn('text-gray-600 italic', src)

    def test_heading_icons_are_aria_hidden(self):
        src = self._card_src()
        self.assertTrue(src.count('aria-hidden="true"') >= 3)  # fas icons
