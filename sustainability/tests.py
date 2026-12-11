"""Automated tests for Eco-Pilot AI six-stage sustainability workflow."""

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Alert, ElectricityReading, Industry, ResourceThreshold, UserProfile


class EcoPilotWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="tester@sme.in", email="tester@sme.in", password="TestPassword123"
        )
        self.industry = Industry.objects.create(
            name="Test Bengaluru Unit",
            category="Manufacturing",
            location="Bengaluru, Karnataka",
            city="Bengaluru",
            state="Karnataka",
            is_simulated=False,
            owner=self.user,
        )
        ResourceThreshold.objects.create(
            industry=self.industry,
            electricity_daily_kwh=1000.0,
            water_daily_litres=8000.0,
            waste_daily_kg=150.0,
            warning_excess_pct=10.0,
            critical_excess_pct=25.0,
            target_recycling_pct=55.0,
        )
        UserProfile.objects.create(user=self.user, industry=self.industry)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_electricity_submission_triggers_critical_alert_and_deduplicates(self):
        today = timezone.localdate().isoformat()
        # +45% above 1000 kWh -> Critical
        resp = self.client.post(
            "/api/electricity/",
            {
                "industry": self.industry.id,
                "reporting_date": today,
                "granularity": "daily",
                "consumption_kwh": 1450,
                "bill_amount_inr": 12470,
                "operating_hours": 18,
                "production_quantity": 500,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["alert_severity"], "critical")
        self.assertEqual(Alert.objects.filter(industry=self.industry, resource_type="electricity").count(), 1)

        # Second excessive submission must consolidate instead of duplicating
        resp2 = self.client.post(
            "/api/electricity/",
            {
                "industry": self.industry.id,
                "reporting_date": today,
                "granularity": "daily",
                "consumption_kwh": 1500,
                "bill_amount_inr": 12900,
                "operating_hours": 19,
                "production_quantity": 510,
            },
            format="json",
        )
        self.assertEqual(resp2.status_code, 201)
        alerts = Alert.objects.filter(industry=self.industry, resource_type="electricity", status="active")
        self.assertEqual(alerts.count(), 1)
        self.assertEqual(alerts.first().occurrence_count, 2)

    def test_waste_validation_rejects_component_overflow(self):
        resp = self.client.post(
            "/api/waste/",
            {
                "industry": self.industry.id,
                "reporting_date": timezone.localdate().isoformat(),
                "granularity": "daily",
                "total_waste_kg": 100,
                "recyclable_waste_kg": 60,
                "non_recyclable_waste_kg": 50,
                "organic_waste_kg": 10,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_dashboard_analytics_and_advisor_and_pdf_report(self):
        today = timezone.localdate().isoformat()
        self.client.post(
            "/api/electricity/",
            {
                "industry": self.industry.id,
                "reporting_date": today,
                "granularity": "daily",
                "consumption_kwh": 1450,
                "bill_amount_inr": 12470,
                "operating_hours": 18,
                "production_quantity": 500,
            },
            format="json",
        )
        self.client.post(
            "/api/water/",
            {
                "industry": self.industry.id,
                "reporting_date": today,
                "granularity": "daily",
                "consumption_litres": 12000,
                "bill_amount_inr": 650,
                "water_source": "Tanker",
                "production_quantity": 500,
            },
            format="json",
        )
        self.client.post(
            "/api/waste/",
            {
                "industry": self.industry.id,
                "reporting_date": today,
                "granularity": "daily",
                "total_waste_kg": 230,
                "recyclable_waste_kg": 80,
                "non_recyclable_waste_kg": 100,
                "organic_waste_kg": 50,
            },
            format="json",
        )

        dash = self.client.get(f"/api/dashboard/?industry_id={self.industry.id}&range=30d")
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.data["kpis"]["total_electricity_kwh"], 1450.0)
        self.assertEqual(dash.data["kpis"]["total_water_litres"], 12000.0)
        self.assertEqual(dash.data["kpis"]["total_waste_kg"], 230.0)
        self.assertEqual(dash.data["kpis"]["active_alerts_count"], 3)

        chat = self.client.post(
            f"/api/advisor/chat/?industry_id={self.industry.id}",
            {"message": "Why has my electricity consumption increased?"},
            format="json",
        )
        self.assertEqual(chat.status_code, 201)
        self.assertIn("1,450", chat.data["message"])

        pdf = self.client.get(f"/api/reports/pdf/?industry_id={self.industry.id}&period=monthly")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_seed_demo_data_and_all_pages_render(self):
        call_command("seed_demo_data", reset=True)
        self.assertEqual(Industry.objects.filter(is_simulated=True).count(), 5)
        bengaluru = Industry.objects.get(name="Bengaluru Precision Manufacturing Unit")
        latest_elec = ElectricityReading.objects.filter(industry=bengaluru).order_by("-reporting_date").first()
        self.assertEqual(latest_elec.consumption_kwh, 1450.0)

        # Verify all 9 template pages return 200
        self.client.force_login(self.user)
        for url_name in [
            "dashboard",
            "data_entry",
            "monitoring",
            "alerts",
            "advisor",
            "reports",
            "settings",
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"Failed page {url_name}")
