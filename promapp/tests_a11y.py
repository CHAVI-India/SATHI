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


class QuestionnaireListTabsTest(A11yBaseTest):
    """Q1: 4.1.2 — WAI-ARIA tabs: tablist parent, labelled panels, roving tabindex."""

    def setUp(self):
        # The tab bar only renders when all_schedules_consolidated is non-empty,
        # which needs a QuestionnairePatientSchedule row.
        from promapp.models import PatientQuestionnaire, QuestionnairePatientSchedule
        from promapp.tests.test_questionnaire_drafts import make_questionnaire
        from django.utils import timezone

        self.user = self.create_patient_user()
        self.client.force_login(self.user)
        self.q = make_questionnaire('TabsA11y')
        self.pq = PatientQuestionnaire.objects.create(
            patient=self.user.patient, questionnaire=self.q,
            display_questionnaire=True)
        QuestionnairePatientSchedule.objects.create(
            patient_questionnaire=self.pq,
            date_assessment=timezone.now())

    def _list_html(self):
        return self.client.get('/en-gb/promapp/my-questionnaires/').content.decode()

    def test_tablist_semantics_present(self):
        content = self._list_html()
        self.assertIn('role="tablist"', content)
        self.assertIn('id="tab-questionnaires"', content)
        self.assertIn('id="tab-schedule"', content)
        self.assertIn('aria-labelledby="tab-questionnaires"', content)
        self.assertIn('aria-labelledby="tab-schedule"', content)
        self.assertIn('selectTab', content)  # roving-tabindex + arrow-key JS
        # 1.4.8: tabs must wrap, not overflow, at 320 px
        import re
        m = re.search(r'<div role="tablist"[^>]*>', content)
        self.assertIsNotNone(m)
        self.assertIn('flex-wrap', m.group(0))

    def test_tab_icons_are_aria_hidden(self):
        content = self._list_html()
        self.assertIn('aria-hidden="true"', content)


class QuestionnaireListContrastTest(A11yBaseTest):
    """Q2: 1.4.3 — CTA buttons must meet 4.5:1 (white on green-700/amber-700)."""

    def test_cta_uses_dark_enough_backgrounds(self):
        from promapp.models import PatientQuestionnaire
        from promapp.tests.test_questionnaire_drafts import make_questionnaire

        user = self.create_patient_user()
        self.client.force_login(user)
        q = make_questionnaire('ContrastA11y')
        PatientQuestionnaire.objects.create(
            patient=user.patient, questionnaire=q, display_questionnaire=True)
        resp = self.client.get('/en-gb/promapp/my-questionnaires/')
        content = resp.content.decode()
        self.assertNotIn('bg-green-600', content)
        self.assertNotIn('bg-amber-600', content)
        self.assertIn('bg-green-700 hover:bg-green-800', content)


class LikertFocusTest(A11yBaseTest):
    """R1/R2: 2.4.7 + 2.4.3 — visible focus on Likert cards; focus follows the
    question on every navigation (auto-advance included)."""

    @staticmethod
    def _src():
        return _template_source('promapp/questionnaire_response.html')

    def test_likert_option_cards_have_focus_ring(self):
        src = self._src()
        self.assertIn('peer-focus-visible:ring-2', src)
        self.assertIn('peer-focus-visible:ring-blue-600', src)

    def test_question_heading_is_focusable_and_focus_is_moved(self):
        src = self._src()
        self.assertIn('id="question-heading-', src)
        self.assertIn('tabindex="-1"', src)
        # showQuestion must move focus to the new question heading
        self.assertIn('if (moveFocus && questionHeading) questionHeading.focus()', src)


class ResponseSelectionAndContrastTest(A11yBaseTest):
    """R7/R8: 1.4.1 + 1.4.3 — selection state non-colour; CTAs >= 4.5:1."""

    @staticmethod
    def _src():
        return _template_source('promapp/questionnaire_response.html')

    def test_selection_has_shape_indicator(self):
        src = self._src()
        self.assertIn('.option-content.is-selected', src)      # outline rule
        self.assertIn('opt-check', src)                       # check icon
        self.assertIn('is-selected', src)                     # JS toggles it

    def test_nav_buttons_use_contrast_passing_backgrounds(self):
        src = self._src()
        self.assertNotIn('bg-green-600', src)   # Next Question / selected option
        self.assertNotIn('bg-orange-600', src)  # Skip to Submit
        self.assertIn('bg-green-700', src)
        self.assertIn('bg-orange-700', src)

    def test_selected_card_hue_reconciled_on_load(self):
        # Task 23 regression: applyLikertHues() writes inline hue backgrounds;
        # the checked-card green override must run once on load (restored
        # drafts have server-side checked radios and fire no change event),
        # else white peer-checked text sits on a light inline hue (< 1.4.3).
        src = self._src()
        self.assertIn('function refreshHueSelection()', src)
        self.assertIn("radio.addEventListener('change', refreshHueSelection)", src)
        # the on-load call sits after listener wiring, not inside a handler
        idx_fn = src.index('function refreshHueSelection()')
        idx_listen = src.index("radio.addEventListener('change', refreshHueSelection)")
        idx_call = src.index('refreshHueSelection();')
        self.assertGreater(idx_call, idx_listen)


class ResponseInputNamesTest(A11yBaseTest):
    """R3: 3.3.2/4.1.2 — every answer control has an accessible name tied to
    its question; Likert group is a named fieldset; no dead template refs."""

    @staticmethod
    def _src():
        return _template_source('promapp/questionnaire_response.html')

    def test_text_and_number_inputs_are_labelled(self):
        src = self._src()
        self.assertIn('aria-labelledby="question-heading-{{ qi.question_number }}"', src)

    def test_range_slider_is_labelled(self):
        src = self._src()
        self.assertIn('aria-labelledby="question-heading-{{ qi.question_number }}" aria-valuetext', src)

    def test_likert_options_are_in_a_named_fieldset(self):
        src = self._src()
        self.assertIn('<fieldset class="border-0 p-0 m-0">', src)
        self.assertIn('<legend class="sr-only">', src)

    def test_dead_form_reference_removed(self):
        src = self._src()
        self.assertNotIn('{{ form.response_qi.id }}', src)

    def test_media_file_input_has_name(self):
        src = _template_source('promapp/components/media_recorder.html')
        self.assertIn('media-file-input" aria-label=', src)


class MediaRecorderA11yTest(A11yBaseTest):
    """R4/R12/R13: recorder controls named; toggle state exposed; status announced."""

    @staticmethod
    def _recorder_src():
        return _template_source('promapp/components/media_recorder.html')

    def test_record_stop_pause_have_accessible_names(self):
        src = self._recorder_src()
        for needle in ('aria-label="{% translate \'Record\' %}"',
                       'aria-label="{% translate \'Stop recording\' %}"',
                       'aria-label="{% translate \'Pause recording\' %}"'):
            self.assertIn(needle, src)

    def test_audio_video_toggle_exposes_pressed_state(self):
        src = self._recorder_src()
        self.assertIn('aria-pressed="true"', src)
        self.assertIn('aria-pressed="false"', src)
        script = _template_source('promapp/components/media_recorder_script.html')
        self.assertIn('aria-pressed', script)

    def test_status_and_progress_are_announced(self):
        src = self._recorder_src()
        self.assertIn('aria-live="polite"', src)
        self.assertIn('role="status"', src)

    def test_recording_area_text_contrast(self):
        src = self._recorder_src()
        self.assertNotIn('text-gray-500', src)  # "Audio Recording Area" -> gray-600


class ResponseProgressAndHeadingsTest(A11yBaseTest):
    """R5/R6: progress bar is an exposed progressbar; headings never skip."""

    @staticmethod
    def _src():
        return _template_source('promapp/questionnaire_response.html')

    def test_progress_bar_has_progressbar_semantics(self):
        src = self._src()
        self.assertIn('role="progressbar"', src)
        self.assertIn('aria-valuemin="0"', src)
        self.assertIn('aria-valuemax="{{ items_with_translations|length }}"', src)
        self.assertIn('aria-valuenow="1"', src)
        self.assertIn('aria-label="{% translate \'Questionnaire progress\' %}"', src)
        # JS keeps aria-valuenow in sync
        self.assertIn("setAttribute('aria-valuenow'", src)

    def test_question_headings_are_h2_under_h1(self):
        src = self._src()
        self.assertNotIn('<h3 id="question-heading-{{', src)
        self.assertIn('<h2 id="question-heading-{{', src)


class ResponseLanguageFallbackTest(A11yBaseTest):
    """R10: 3.1.2 — when item text falls back to another language, the context
    records which language it is so the template can set lang="…"."""

    def test_item_lang_is_tracked_on_fallback(self):
        from django.utils import translation
        from promapp.models import PatientQuestionnaire
        from promapp.tests.test_questionnaire_drafts import make_questionnaire, make_item
        from promapp.views import QuestionnaireResponseView

        user = self.create_patient_user()
        # Item translation exists only in the test's default language (en-gb).
        questionnaire = make_questionnaire('A11yFallback')
        make_item(questionnaire, 1, 'What is your favourite colour?',
                  response_type='Text')
        pq = PatientQuestionnaire.objects.create(
            patient=user.patient, questionnaire=questionnaire)

        translation.activate('hi')
        self.addCleanup(translation.deactivate)
        view = QuestionnaireResponseView()
        view.object = pq
        _items, data = view.get_translated_items(questionnaire)
        self.assertEqual(data[0]['item_lang'], 'en-gb')
        self.assertNotEqual(data[0]['item_lang'], 'hi')


class ResponseReflowTest(A11yBaseTest):
    """R9: 1.4.10 — Likert cards must be able to shrink at 320 px."""

    @staticmethod
    def _src():
        return _template_source('promapp/questionnaire_response.html')

    def test_option_cards_allow_shrink_and_wrap(self):
        src = self._src()
        # min-w-[120px] is what forces the 348px overflow; replace with
        # min-w-0 + wrapping text on the option text span.
        self.assertNotIn('min-w-[120px]', src)
        self.assertIn('break-words', src)
