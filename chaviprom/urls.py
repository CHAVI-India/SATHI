"""
URL configuration for chaviprom project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.contrib.auth.decorators import login_required
from celery_progress.views import get_progress, get_group_progress
from django.views.generic import TemplateView
from django.conf.urls.i18n import i18n_patterns
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from chaviprom.views import IndexView, PatientLoginView, ProfileView
#from two_factor.urls import urlpatterns as tf_urls

#from chaviprom.secure_otp_views import RateLimitedLoginView, RateLimitedPasswordResetView

urlpatterns = [
    path('i18n/', include('django.conf.urls.i18n')),
    # Celery progress tracking endpoint (not i18n prefixed).
    # login_required wrapper: the celery_progress package ships no auth (F11).
    re_path(r'^celery-progress/(?P<task_id>[\w-]+)/$',
            login_required(get_progress), name='celery_task_status'),
    re_path(r'^celery-progress/g/(?P<group_id>[\w-]+)/$',
            login_required(get_group_progress), name='celery_group_status'),
]

urlpatterns += i18n_patterns(
    # path('account/login/', RateLimitedLoginView.as_view(), name='login'),
    # Custom login view: patients are redirected to My Questionnaires after login
    path('account/login/', PatientLoginView.as_view(), name='patient_login'),
    # path('',include(tf_urls)),  # Use standard two-factor auth (enhanced by middleware)
    path('account/', include('allauth.urls')),
    # Profile overview (data shown first), entry point for the account tabs
    path('account/profile/', ProfileView.as_view(), name='profile'),
    path('', IndexView.as_view(), name='index'),
    path('admin/', admin.site.urls),
    # schema_viewer is a dev-only tool; never expose the DB schema in production
    # (it has no built-in auth and dumps the full schema as JSON).
    # Re-enable behind a staff gate if needed: see security audit plan.
    # path('schema-viewer/', include('schema_viewer.urls')),
    path('docs/', include('docs.urls')),
    # App URLs
    path('promapp/', include('promapp.urls')),
    path('patientapp/', include('patientapp.urls')),
    path('', include('pwa.urls')),
    
    # Standard logout is now handled by Django Allauth
    
    # Password reset URLs with custom templates
    # path('accounts/password_reset/', 
    #      RateLimitedPasswordResetView.as_view(), 
    #      name='password_reset'),
    # path('accounts/password_reset/done/', 
    #      auth_views.PasswordResetDoneView.as_view(
    #          template_name='registration/password_reset_done.html'
    #      ), 
    #      name='password_reset_done'),
    # path('accounts/reset/<uidb64>/<token>/', 
    #      auth_views.PasswordResetConfirmView.as_view(
    #          template_name='registration/password_reset_confirm.html'
    #      ), 
    #      name='password_reset_confirm'),
    # path('accounts/reset/done/', 
    #      auth_views.PasswordResetCompleteView.as_view(
    #          template_name='registration/password_reset_complete.html'
    #      ), 
    #      name='password_reset_complete'),
    
    prefix_default_language=True,
)



# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

    if getattr(settings, 'DEBUG_TOOLBAR_ENABLED', False):
        urlpatterns += [
            path('__debug__/', include('debug_toolbar.urls')),
        ]
