"""Web page URL routes for Eco-Pilot AI."""

from django.urls import path
from . import views

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("switch-industry/<int:industry_id>/", views.switch_industry_view, name="switch_industry"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("data-entry/", views.data_entry_view, name="data_entry"),
    path("monitoring/", views.analysis_view, name="monitoring"),
    path("analysis/", views.analysis_view, name="analysis"),
    path("alerts/", views.alerts_view, name="alerts"),
    path("advisor/", views.advisor_view, name="advisor"),
    path("reports/", views.reports_view, name="reports"),
    path("settings/", views.settings_view, name="settings"),
]
