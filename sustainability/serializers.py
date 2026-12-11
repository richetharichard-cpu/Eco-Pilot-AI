"""DRF serializers with strict domain validation for Stage 2 Data Transmission."""

from rest_framework import serializers
from .models import (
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


class IndustrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Industry
        fields = [
            "id",
            "name",
            "category",
            "location",
            "city",
            "state",
            "production_unit_label",
            "is_simulated",
        ]


class ResourceThresholdSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourceThreshold
        fields = [
            "electricity_daily_kwh",
            "water_daily_litres",
            "waste_daily_kg",
            "warning_excess_pct",
            "critical_excess_pct",
            "target_recycling_pct",
            "electricity_rate_inr_per_kwh",
            "water_rate_inr_per_kl",
            "waste_disposal_inr_per_kg",
            "updated_at",
        ]

    def validate(self, attrs):
        warn = attrs.get(
            "warning_excess_pct",
            getattr(self.instance, "warning_excess_pct", 10.0),
        )
        crit = attrs.get(
            "critical_excess_pct",
            getattr(self.instance, "critical_excess_pct", 25.0),
        )
        if warn <= 0 or crit <= warn:
            raise serializers.ValidationError(
                "Critical excess % must be greater than Warning excess %, and both must be > 0."
            )
        for field in (
            "electricity_daily_kwh",
            "water_daily_litres",
            "waste_daily_kg",
            "electricity_rate_inr_per_kwh",
            "water_rate_inr_per_kl",
            "waste_disposal_inr_per_kg",
        ):
            val = attrs.get(field)
            if val is not None and val <= 0:
                raise serializers.ValidationError({field: "Value must be greater than zero."})
        target_rec = attrs.get("target_recycling_pct")
        if target_rec is not None and not (0 <= target_rec <= 100):
            raise serializers.ValidationError(
                {"target_recycling_pct": "Must be between 0% and 100%."}
            )
        return attrs


class ElectricityReadingSerializer(serializers.ModelSerializer):
    daily_equivalent_kwh = serializers.FloatField(read_only=True)
    cost_per_kwh = serializers.FloatField(read_only=True)
    industry_name = serializers.CharField(source="industry.name", read_only=True)

    class Meta:
        model = ElectricityReading
        fields = [
            "id",
            "industry",
            "industry_name",
            "reporting_date",
            "granularity",
            "consumption_kwh",
            "bill_amount_inr",
            "operating_hours",
            "production_quantity",
            "notes",
            "is_simulated",
            "daily_equivalent_kwh",
            "cost_per_kwh",
            "created_at",
        ]
        read_only_fields = ["is_simulated", "created_at"]

    def validate(self, attrs):
        for field in ("consumption_kwh", "bill_amount_inr", "operating_hours", "production_quantity"):
            val = attrs.get(field)
            if val is not None and val < 0:
                raise serializers.ValidationError({field: "Value cannot be negative."})
        if attrs.get("consumption_kwh", 1) <= 0:
            raise serializers.ValidationError({"consumption_kwh": "Must be greater than 0 kWh."})
        gran = attrs.get("granularity", getattr(self.instance, "granularity", "daily"))
        hours = attrs.get("operating_hours", getattr(self.instance, "operating_hours", 0))
        max_hours = {"daily": 24, "weekly": 168, "monthly": 744}.get(gran, 744)
        if hours > max_hours:
            raise serializers.ValidationError(
                {"operating_hours": f"Operating hours cannot exceed {max_hours} hrs for {gran} reporting."}
            )
        return attrs


class WaterReadingSerializer(serializers.ModelSerializer):
    daily_equivalent_litres = serializers.FloatField(read_only=True)
    consumption_kl = serializers.FloatField(read_only=True)
    cost_per_kl = serializers.FloatField(read_only=True)
    industry_name = serializers.CharField(source="industry.name", read_only=True)

    class Meta:
        model = WaterReading
        fields = [
            "id",
            "industry",
            "industry_name",
            "reporting_date",
            "granularity",
            "consumption_litres",
            "bill_amount_inr",
            "water_source",
            "production_quantity",
            "notes",
            "is_simulated",
            "daily_equivalent_litres",
            "consumption_kl",
            "cost_per_kl",
            "created_at",
        ]
        read_only_fields = ["is_simulated", "created_at"]

    def validate(self, attrs):
        for field in ("consumption_litres", "bill_amount_inr", "production_quantity"):
            val = attrs.get(field)
            if val is not None and val < 0:
                raise serializers.ValidationError({field: "Value cannot be negative."})
        if attrs.get("consumption_litres", 1) <= 0:
            raise serializers.ValidationError({"consumption_litres": "Must be greater than 0 Litres."})
        return attrs


class WasteReadingSerializer(serializers.ModelSerializer):
    daily_equivalent_kg = serializers.FloatField(read_only=True)
    recycling_rate_pct = serializers.FloatField(read_only=True)
    industry_name = serializers.CharField(source="industry.name", read_only=True)

    class Meta:
        model = WasteReading
        fields = [
            "id",
            "industry",
            "industry_name",
            "reporting_date",
            "granularity",
            "total_waste_kg",
            "recyclable_waste_kg",
            "non_recyclable_waste_kg",
            "organic_waste_kg",
            "production_quantity",
            "notes",
            "is_simulated",
            "daily_equivalent_kg",
            "recycling_rate_pct",
            "created_at",
        ]
        read_only_fields = ["is_simulated", "created_at"]

    def validate(self, attrs):
        total = attrs.get("total_waste_kg", getattr(self.instance, "total_waste_kg", 0))
        rec = attrs.get("recyclable_waste_kg", getattr(self.instance, "recyclable_waste_kg", 0))
        non_rec = attrs.get(
            "non_recyclable_waste_kg", getattr(self.instance, "non_recyclable_waste_kg", 0)
        )
        org = attrs.get("organic_waste_kg", getattr(self.instance, "organic_waste_kg", 0))

        for name, val in [
            ("total_waste_kg", total),
            ("recyclable_waste_kg", rec),
            ("non_recyclable_waste_kg", non_rec),
            ("organic_waste_kg", org),
        ]:
            if val < 0:
                raise serializers.ValidationError({name: "Waste weight cannot be negative."})
        if total <= 0:
            raise serializers.ValidationError({"total_waste_kg": "Total waste must be greater than 0 kg."})
        if round(rec + non_rec + org, 2) > round(total + 0.05, 2):
            raise serializers.ValidationError(
                "Sum of recyclable, non-recyclable, and organic waste cannot exceed total waste generated."
            )
        return attrs


class AlertSerializer(serializers.ModelSerializer):
    industry_name = serializers.CharField(source="industry.name", read_only=True)

    class Meta:
        model = Alert
        fields = [
            "id",
            "industry",
            "industry_name",
            "resource_type",
            "severity",
            "status",
            "actual_consumption",
            "expected_consumption",
            "deviation_pct",
            "unit",
            "title",
            "reason",
            "recommendation",
            "reading_date",
            "occurrence_count",
            "created_at",
            "updated_at",
            "acknowledged_at",
            "resolved_at",
        ]


class AIRecommendationSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIRecommendation
        fields = [
            "id",
            "resource_type",
            "issue_detected",
            "ai_analysis",
            "possible_reasons",
            "recommended_actions",
            "potential_impact",
            "estimated_savings_inr",
            "estimated_resource_savings",
            "deviation_pct",
            "source_mode",
            "created_at",
        ]


class AIChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIChatMessage
        fields = ["id", "role", "message", "source_mode", "created_at"]


class UserProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", required=False)
    first_name = serializers.CharField(source="user.first_name", required=False, allow_blank=True)
    last_name = serializers.CharField(source="user.last_name", required=False, allow_blank=True)

    class Meta:
        model = UserProfile
        fields = ["email", "first_name", "last_name", "role", "designation", "phone", "email_alerts_enabled"]
