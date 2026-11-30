from allauth.account.views import LoginView as AllAuthLoginView

from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.views.generic import TemplateView
from patientapp.views import get_patient_count
from promapp.views import get_questionnaire_count, get_item_count, get_questionnaire_submission_count


class PatientLoginView(AllAuthLoginView):
    """Login view that redirects patients to their My Questionnaires page."""

    def form_valid(self, form):
        response = super().form_valid(form)
        # Only rewrite the plain post-login redirect (LOGIN_REDIRECT_URL).
        # Any explicit 'next' target or intermediate step (e.g. MFA,
        # email confirmation) is left untouched.
        if (
            isinstance(response, HttpResponseRedirect)
            and response.url == settings.LOGIN_REDIRECT_URL
            and not self.request.GET.get('next')
            and getattr(self.request.user, 'patient', None) is not None
        ):
            return HttpResponseRedirect(reverse('my_questionnaire_list'))
        return response

class IndexView(TemplateView):
    """
    Main index/home page view that displays system statistics.
    """
    template_name = 'index.html'
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # System statistics are only shown to anonymous users
        if not self.request.user.is_authenticated:
            # Get statistics from each app
            context['patient_count'] = get_patient_count()
            context['questionnaire_count'] = get_questionnaire_count()
            context['item_count'] = get_item_count()
            context['submission_count'] = get_questionnaire_submission_count()
        
        return context


class ProfileView(LoginRequiredMixin, TemplateView):
    """Profile overview page (account/profile/).

    Renders the first tab of the profile layout
    (templates/account/profile_base.html): a "Welcome, {name}" heading
    plus the user's own account data. Entry point for the account
    management tabs (e-mail, password, connections, 2FA, sessions),
    linked from the navbar's "My Profile" item. Unauthenticated users
    are redirected to the login page.
    """

    template_name = 'account/profile.html'
    login_url = 'account_login'
