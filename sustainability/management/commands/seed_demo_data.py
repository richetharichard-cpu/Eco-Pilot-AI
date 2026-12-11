"""Management command to populate realistic Indian SME simulated demonstration data."""

import random
from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from sustainability.models import (
    AIChatMessage,
    AIRecommendation,
    Alert,
    ElectricityReading,
    Industry,
    ResourceThreshold,
    UserProfile,
    WasteReading,
    WaterReading,
)
from sustainability.services.ai_advisor import generate_and_store_recommendations
from sustainability.services.alerts import evaluate_reading_and_trigger_alert


DEMO_INDUSTRIES = [
    {
        "name": "Bengaluru Precision Manufacturing Unit",
        "category": "Manufacturing",
        "location": "Bengaluru, Karnataka",
        "city": "Bengaluru",
        "state": "Karnataka",
        "unit_label": "machined parts",
        "elec_base": 1000.0,
        "water_base": 8000.0,
        "waste_base": 150.0,
        "elec_rate": 8.6,
        "water_rate_kl": 52.0,
        "target_rec": 55.0,
        "prod_base": 500,
        "profile_pattern": "critical_spike",
    },
    {
        "name": "Tiruppur EcoTextiles & Dyeing",
        "category": "Textile",
        "location": "Tiruppur, Tamil Nadu",
        "city": "Tiruppur",
        "state": "Tamil Nadu",
        "unit_label": "kg fabric",
        "elec_base": 1800.0,
        "water_base": 24000.0,
        "waste_base": 220.0,
        "elec_rate": 8.2,
        "water_rate_kl": 68.0,
        "target_rec": 50.0,
        "prod_base": 1200,
        "profile_pattern": "water_warning",
    },
    {
        "name": "Mysuru Heritage Foods Pvt. Ltd.",
        "category": "Food Processing",
        "location": "Mysuru, Karnataka",
        "city": "Mysuru",
        "state": "Karnataka",
        "unit_label": "kg food",
        "elec_base": 850.0,
        "water_base": 11000.0,
        "waste_base": 280.0,
        "elec_rate": 8.0,
        "water_rate_kl": 42.0,
        "target_rec": 65.0,
        "prod_base": 2400,
        "profile_pattern": "healthy_normal",
    },
    {
        "name": "Pune AutoComp Precision Works",
        "category": "Automobile Components",
        "location": "Pune, Maharashtra",
        "city": "Pune",
        "state": "Maharashtra",
        "unit_label": "assemblies",
        "elec_base": 1600.0,
        "water_base": 9500.0,
        "waste_base": 190.0,
        "elec_rate": 9.4,
        "water_rate_kl": 48.0,
        "target_rec": 60.0,
        "prod_base": 820,
        "profile_pattern": "elec_warning",
    },
    {
        "name": "Ahmedabad PackWell Industries",
        "category": "Packaging",
        "location": "Ahmedabad, Gujarat",
        "city": "Ahmedabad",
        "state": "Gujarat",
        "unit_label": "carton batches",
        "elec_base": 720.0,
        "water_base": 4500.0,
        "waste_base": 160.0,
        "elec_rate": 7.8,
        "water_rate_kl": 38.0,
        "target_rec": 70.0,
        "prod_base": 1500,
        "profile_pattern": "waste_warning",
    },
]


class Command(BaseCommand):
    help = "Seeds simulated Indian SME demonstration data (45 days across 5 industries)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing simulated industries & data before seeding.",
        )

    def handle(self, *args, **options):
        rng = random.Random(2026)

        if options.get("reset"):
            Industry.objects.filter(is_simulated=True).delete()

        demo_user, created = User.objects.get_or_create(
            username="demo_bengaluru",
            defaults={
                "email": "demo@ecopilot.in",
                "first_name": "Arjun",
                "last_name": "Rao",
            },
        )
        if created or not demo_user.has_usable_password():
            demo_user.set_password("EcoPilot@2026")
            demo_user.save()

        today = timezone.localdate()
        total_days = 45

        created_industries = []
        for idx, spec in enumerate(DEMO_INDUSTRIES):
            existing = Industry.objects.filter(name=spec["name"], is_simulated=True).first()
            if existing and not options.get("reset"):
                created_industries.append(existing)
                continue

            industry = Industry.objects.create(
                name=spec["name"],
                category=spec["category"],
                location=spec["location"],
                city=spec["city"],
                state=spec["state"],
                production_unit_label=spec["unit_label"],
                is_simulated=True,
                owner=demo_user if idx == 0 else None,
            )
            created_industries.append(industry)

            ResourceThreshold.objects.create(
                industry=industry,
                electricity_daily_kwh=spec["elec_base"],
                water_daily_litres=spec["water_base"],
                waste_daily_kg=spec["waste_base"],
                warning_excess_pct=10.0,
                critical_excess_pct=25.0,
                target_recycling_pct=spec["target_rec"],
                electricity_rate_inr_per_kwh=spec["elec_rate"],
                water_rate_inr_per_kl=spec["water_rate_kl"],
                waste_disposal_inr_per_kg=4.2,
            )

            water_sources = ["Borewell", "Municipal", "Tanker", "Recycled"]
            water_weights = (
                [0.42, 0.25, 0.23, 0.10]
                if spec["profile_pattern"] in ("critical_spike", "water_warning")
                else [0.25, 0.35, 0.08, 0.32]
            )

            last_elec = last_water = last_waste = None

            for day_offset in range(total_days - 1, -1, -1):
                rep_date = today - timedelta(days=day_offset)
                is_latest = day_offset == 0

                # Realistic daily variation + occasional spikes
                if spec["profile_pattern"] == "critical_spike" and is_latest:
                    # Exact demonstration scenario for Bengaluru Manufacturing Unit
                    elec_kwh = 1450.0
                    water_l = 12000.0
                    waste_kg = 230.0
                    op_hours = 19.5
                    prod_qty = round(spec["prod_base"] * 1.02, 0)
                    w_source = "Tanker"
                elif spec["profile_pattern"] == "critical_spike" and day_offset in (1, 2, 7, 14):
                    elec_kwh = round(spec["elec_base"] * rng.uniform(1.26, 1.38), 1)
                    water_l = round(spec["water_base"] * rng.uniform(1.22, 1.40), 1)
                    waste_kg = round(spec["waste_base"] * rng.uniform(1.25, 1.42), 1)
                    op_hours = round(rng.uniform(16.0, 18.5), 1)
                    prod_qty = round(spec["prod_base"] * rng.uniform(0.95, 1.08), 0)
                    w_source = rng.choices(water_sources, weights=water_weights, k=1)[0]
                elif spec["profile_pattern"] == "water_warning" and day_offset <= 3:
                    elec_kwh = round(spec["elec_base"] * rng.uniform(0.94, 1.06), 1)
                    water_l = round(spec["water_base"] * rng.uniform(1.14, 1.22), 1)
                    waste_kg = round(spec["waste_base"] * rng.uniform(0.95, 1.08), 1)
                    op_hours = round(rng.uniform(13.0, 15.5), 1)
                    prod_qty = round(spec["prod_base"] * rng.uniform(0.95, 1.05), 0)
                    w_source = "Tanker" if is_latest else rng.choices(water_sources, weights=water_weights, k=1)[0]
                elif spec["profile_pattern"] == "elec_warning" and day_offset <= 2:
                    elec_kwh = round(spec["elec_base"] * rng.uniform(1.13, 1.21), 1)
                    water_l = round(spec["water_base"] * rng.uniform(0.92, 1.03), 1)
                    waste_kg = round(spec["waste_base"] * rng.uniform(0.90, 1.04), 1)
                    op_hours = round(rng.uniform(15.5, 17.5), 1)
                    prod_qty = round(spec["prod_base"] * rng.uniform(0.96, 1.06), 0)
                    w_source = rng.choices(water_sources, weights=water_weights, k=1)[0]
                elif spec["profile_pattern"] == "waste_warning" and day_offset <= 2:
                    elec_kwh = round(spec["elec_base"] * rng.uniform(0.90, 1.02), 1)
                    water_l = round(spec["water_base"] * rng.uniform(0.88, 1.01), 1)
                    waste_kg = round(spec["waste_base"] * rng.uniform(1.15, 1.23), 1)
                    op_hours = round(rng.uniform(11.5, 13.5), 1)
                    prod_qty = round(spec["prod_base"] * rng.uniform(0.95, 1.06), 0)
                    w_source = rng.choices(water_sources, weights=water_weights, k=1)[0]
                elif spec["profile_pattern"] == "healthy_normal":
                    elec_kwh = round(spec["elec_base"] * rng.uniform(0.84, 0.99), 1)
                    water_l = round(spec["water_base"] * rng.uniform(0.85, 0.98), 1)
                    waste_kg = round(spec["waste_base"] * rng.uniform(0.82, 0.97), 1)
                    op_hours = round(rng.uniform(10.0, 12.5), 1)
                    prod_qty = round(spec["prod_base"] * rng.uniform(0.95, 1.12), 0)
                    w_source = rng.choices(water_sources, weights=water_weights, k=1)[0]
                else:
                    # Mix of normal, slightly increased, and occasional mild spikes
                    roll = rng.random()
                    mult = rng.uniform(0.88, 1.03) if roll < 0.72 else rng.uniform(1.04, 1.16)
                    elec_kwh = round(spec["elec_base"] * mult, 1)
                    water_l = round(spec["water_base"] * (mult + rng.uniform(-0.04, 0.05)), 1)
                    waste_kg = round(spec["waste_base"] * (mult + rng.uniform(-0.05, 0.06)), 1)
                    op_hours = round(rng.uniform(11.5, 15.0), 1)
                    prod_qty = round(spec["prod_base"] * rng.uniform(0.90, 1.10), 0)
                    w_source = rng.choices(water_sources, weights=water_weights, k=1)[0]

                elec_bill = round(elec_kwh * spec["elec_rate"], 2)
                source_rate_mult = {"Recycled": 0.45, "Borewell": 0.65, "Municipal": 1.0, "Tanker": 1.85}[w_source]
                water_bill = round((water_l / 1000.0) * spec["water_rate_kl"] * source_rate_mult, 2)

                # Waste split
                if spec["profile_pattern"] == "critical_spike" and day_offset <= 3:
                    rec_share = rng.uniform(0.32, 0.38)
                    org_share = rng.uniform(0.16, 0.22)
                elif spec["category"] == "Food Processing":
                    rec_share = rng.uniform(0.35, 0.42)
                    org_share = rng.uniform(0.40, 0.48)
                else:
                    rec_share = rng.uniform(0.50, 0.64)
                    org_share = rng.uniform(0.14, 0.22)

                rec_kg = round(waste_kg * rec_share, 1)
                org_kg = round(waste_kg * org_share, 1)
                non_rec_kg = round(max(0.0, waste_kg - rec_kg - org_kg), 1)

                last_elec = ElectricityReading.objects.create(
                    industry=industry,
                    reporting_date=rep_date,
                    granularity="daily",
                    consumption_kwh=elec_kwh,
                    bill_amount_inr=elec_bill,
                    operating_hours=op_hours,
                    production_quantity=prod_qty,
                    notes="Simulated daily meter log",
                    is_simulated=True,
                )
                last_water = WaterReading.objects.create(
                    industry=industry,
                    reporting_date=rep_date,
                    granularity="daily",
                    consumption_litres=water_l,
                    bill_amount_inr=water_bill,
                    water_source=w_source,
                    production_quantity=prod_qty,
                    notes=f"Simulated intake ({w_source})",
                    is_simulated=True,
                )
                last_waste = WasteReading.objects.create(
                    industry=industry,
                    reporting_date=rep_date,
                    granularity="daily",
                    total_waste_kg=waste_kg,
                    recyclable_waste_kg=rec_kg,
                    non_recyclable_waste_kg=non_rec_kg,
                    organic_waste_kg=org_kg,
                    production_quantity=prod_qty,
                    notes="Simulated shop-floor waste log",
                    is_simulated=True,
                )

            # Create one historical resolved alert for demonstration alert history
            Alert.objects.create(
                industry=industry,
                resource_type="electricity",
                severity="warning",
                status="resolved",
                actual_consumption=round(spec["elec_base"] * 1.14, 1),
                expected_consumption=spec["elec_base"],
                deviation_pct=14.0,
                unit="kWh",
                title="Electricity Warning Alert: +14.0% above baseline (Resolved)",
                reason="Earlier compressor pressure leak increased continuous power draw by 14%.",
                recommendation="Repaired air line couplings and recalibrated VFD setpoints.",
                reading_date=today - timedelta(days=18),
                acknowledged_at=timezone.now() - timedelta(days=17),
                resolved_at=timezone.now() - timedelta(days=16),
                acknowledged_by=demo_user,
                resolved_by=demo_user,
            )

            # Evaluate latest readings to automatically create active alerts
            for rtype, rec in [("electricity", last_elec), ("water", last_water), ("waste", last_waste)]:
                if rec:
                    evaluate_reading_and_trigger_alert(rtype, rec)

            generate_and_store_recommendations(industry)

        # Link demo user profile to Bengaluru Manufacturing Unit
        if created_industries:
            UserProfile.objects.update_or_create(
                user=demo_user,
                defaults={
                    "industry": created_industries[0],
                    "role": "admin",
                    "designation": "Plant Sustainability Lead",
                    "phone": "+91-98450-12345",
                    "email_alerts_enabled": True,
                },
            )
            if not AIChatMessage.objects.filter(industry=created_industries[0]).exists():
                AIChatMessage.objects.create(
                    industry=created_industries[0],
                    user=demo_user,
                    role="assistant",
                    message=(
                        "Welcome to Eco-Pilot AI Advisor. I have analyzed the latest simulated readings for "
                        "Bengaluru Precision Manufacturing Unit: Electricity is +45.0% above baseline (1,450 vs 1,000 kWh/day), "
                        "Water is +50.0% above baseline (12,000 vs 8,000 L/day), and Waste is +53.3% above baseline (230 vs 150 kg/day). "
                        "Ask me any question below to inspect root causes, cost impact, or prioritized actions."
                    ),
                    source_mode="rule_based",
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(created_industries)} simulated Indian SME industries with {total_days} days of readings each."
            )
        )
