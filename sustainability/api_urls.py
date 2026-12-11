"""API URL routing for Eco-Pilot AI."""

from django.urls import path
from . import api_views

urlpatterns = [
    path("dashboard/", api_views.dashboard_analytics_api, name="api_dashboard"),
    path("electricity/", api_views.electricity_list_create_api, name="api_electricity_list"),
    path("electricity/<int:pk>/", api_views.electricity_detail_api, name="api_electricity_detail"),
    path("water/", api_views.water_list_create_api, name="api_water_list"),
    path("water/<int:pk>/", api_views.water_detail_api, name="api_water_detail"),
    path("waste/", api_views.waste_list_create_api, name="api_waste_list"),
    path("waste/<int:pk>/", api_views.waste_detail_api, name="api_waste_detail"),
    path("alerts/", api_views.alerts_list_api, name="api_alerts_list"),
    path("alerts/<int:pk>/acknowledge/", api_views.alert_acknowledge_api, name="api_alert_ack"),
    path("alerts/<int:pk>/resolve/", api_views.alert_resolve_api, name="api_alert_resolve"),
    path("advisor/recommendations/", api_views.advisor_recommendations_api, name="api_advisor_recs"),
    path("advisor/chat/", api_views.advisor_chat_api, name="api_advisor_chat"),
    path("reports/", api_views.reports_preview_api, name="api_reports_preview"),
    path("reports/pdf/", api_views.reports_pdf_api, name="api_reports_pdf"),
    path("reports/csv/", api_views.reports_csv_api, name="api_reports_csv"),
    path("settings/industry/", api_views.settings_industry_api, name="api_settings_industry"),
    path("settings/profile/", api_views.settings_profile_api, name="api_settings_profile"),
    path("settings/data-management/", api_views.settings_data_management_api, name="api_settings_data"),
]
