"""Database models for Eco-Pilot AI sustainability monitoring."""

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models


GRANULARITY_CHOICES = [
    ("daily", "Daily"),
    ("weekly", "Weekly"),
    ("monthly", "Monthly"),
]

GRANULARITY_DAYS = {
    "daily": 1,
    "weekly": 7,
    "monthly": 30,
}

INDUSTRY_CATEGORY_CHOICES = [
    ("Manufacturing", "Manufacturing Industry"),
    ("Textile", "Textile Industry"),
    ("Food Processing", "Food Processing Industry"),
    ("Automobile Components", "Automobile Components Industry"),
    ("Packaging", "Packaging Industry"),
    ("Chemicals & Pharma", "Chemicals & Pharmaceuticals"),
    ("Engineering", "Engineering & Fabrication"),
    ("Other", "Other SME Sector"),
]

WATER_SOURCE_CHOICES = [
    ("Borewell", "Borewell"),
    ("Municipal", "Municipal"),
    ("Tanker", "Tanker"),
    ("Recycled", "Recycled"),
]

RESOURCE_TYPE_CHOICES = [
    ("electricity", "Electricity"),
    ("water", "Water"),
    ("waste", "Waste"),
]

SEVERITY_CHOICES = [
    ("normal", "Normal"),
    ("warning", "Warning"),
    ("critical", "Critical"),
]

ALERT_STATUS_CHOICES = [
    ("active", "Active"),
    ("acknowledged", "Acknowledged"),
    ("resolved", "Resolved"),
]


class Industry(models.Model):
    """Represents an Indian SME industrial unit."""

    name = models.CharField(max_length=180)
    category = models.CharField(
        max_length=80, choices=INDUSTRY_CATEGORY_CHOICES, default="Manufacturing"
    )
    location = models.CharField(max_length=180)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    production_unit_label = models.CharField(max_length=40, default="units")
    is_simulated = models.BooleanField(
        default=False,
        help_text="Indicates whether this record belongs to the simulated Indian SME demonstration dataset.",
    )
    owner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_industries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Industries"
        ordering = ["-is_simulated", "name"]

    def __str__(self):
        tag = " [Simulated Demo]" if self.is_simulated else ""
        return f"{self.name} ({self.location}){tag}"


class UserProfile(models.Model):
    """Links an authenticated user to their primary industry and preferences."""

    ROLE_CHOICES = [
        ("admin", "Administrator"),
        ("manager", "Plant Manager"),
        ("operator", "Data Operator"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    industry = models.ForeignKey(
        Industry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
    )
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default="admin")
    designation = models.CharField(max_length=100, default="Sustainability Manager")
    phone = models.CharField(max_length=25, blank=True)
    email_alerts_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class ResourceThreshold(models.Model):
    """Configurable per-industry baseline thresholds and alert tolerances."""

    industry = models.OneToOneField(
        Industry, on_delete=models.CASCADE, related_name="threshold"
    )
    electricity_daily_kwh = models.FloatField(default=1000.0)
    water_daily_litres = models.FloatField(default=8000.0)
    waste_daily_kg = models.FloatField(default=150.0)
    warning_excess_pct = models.FloatField(default=10.0)
    critical_excess_pct = models.FloatField(default=25.0)
    target_recycling_pct = models.FloatField(default=55.0)
    electricity_rate_inr_per_kwh = models.FloatField(default=8.5)
    water_rate_inr_per_kl = models.FloatField(default=45.0)
    waste_disposal_inr_per_kg = models.FloatField(default=4.0)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.warning_excess_pct <= 0 or self.critical_excess_pct <= self.warning_excess_pct:
            raise ValidationError(
                "Critical excess % must be greater than Warning excess %, and both must be positive."
            )

    def __str__(self):
        return f"Thresholds for {self.industry.name}"


class ElectricityReading(models.Model):
    """Electricity consumption reading for an industry."""

    industry = models.ForeignKey(
        Industry, on_delete=models.CASCADE, related_name="electricity_readings"
    )
    reporting_date = models.DateField(db_index=True)
    granularity = models.CharField(
        max_length=16, choices=GRANULARITY_CHOICES, default="daily"
    )
    consumption_kwh = models.FloatField()
    bill_amount_inr = models.FloatField()
    operating_hours = models.FloatField()
    production_quantity = models.FloatField()
    notes = models.CharField(max_length=255, blank=True)
    is_simulated = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reporting_date", "-id"]
        indexes = [
            models.Index(fields=["industry", "reporting_date"]),
        ]

    @property
    def period_days(self):
        return GRANULARITY_DAYS.get(self.granularity, 1)

    @property
    def daily_equivalent_kwh(self):
        return self.consumption_kwh / self.period_days

    @property
    def cost_per_kwh(self):
        return (
            round(self.bill_amount_inr / self.consumption_kwh, 2)
            if self.consumption_kwh > 0
            else 0.0
        )

    def __str__(self):
        return f"{self.industry.name} | {self.reporting_date} | {self.consumption_kwh} kWh"


class WaterReading(models.Model):
    """Water consumption reading for an industry."""

    industry = models.ForeignKey(
        Industry, on_delete=models.CASCADE, related_name="water_readings"
    )
    reporting_date = models.DateField(db_index=True)
    granularity = models.CharField(
        max_length=16, choices=GRANULARITY_CHOICES, default="daily"
    )
    consumption_litres = models.FloatField()
    bill_amount_inr = models.FloatField()
    water_source = models.CharField(
        max_length=32, choices=WATER_SOURCE_CHOICES, default="Municipal"
    )
    production_quantity = models.FloatField()
    notes = models.CharField(max_length=255, blank=True)
    is_simulated = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reporting_date", "-id"]
        indexes = [
            models.Index(fields=["industry", "reporting_date"]),
        ]

    @property
    def period_days(self):
        return GRANULARITY_DAYS.get(self.granularity, 1)

    @property
    def daily_equivalent_litres(self):
        return self.consumption_litres / self.period_days

    @property
    def consumption_kl(self):
        return self.consumption_litres / 1000.0

    @property
    def cost_per_kl(self):
        kl = self.consumption_kl
        return round(self.bill_amount_inr / kl, 2) if kl > 0 else 0.0

    def __str__(self):
        return f"{self.industry.name} | {self.reporting_date} | {self.consumption_litres} L"


class WasteReading(models.Model):
    """Waste generation reading for an industry."""

    industry = models.ForeignKey(
        Industry, on_delete=models.CASCADE, related_name="waste_readings"
    )
    reporting_date = models.DateField(db_index=True)
    granularity = models.CharField(
        max_length=16, choices=GRANULARITY_CHOICES, default="daily"
    )
    total_waste_kg = models.FloatField()
    recyclable_waste_kg = models.FloatField()
    non_recyclable_waste_kg = models.FloatField()
    organic_waste_kg = models.FloatField()
    production_quantity = models.FloatField(default=0.0)
    notes = models.CharField(max_length=255, blank=True)
    is_simulated = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reporting_date", "-id"]
        indexes = [
            models.Index(fields=["industry", "reporting_date"]),
        ]

    @property
    def period_days(self):
        return GRANULARITY_DAYS.get(self.granularity, 1)

    @property
    def daily_equivalent_kg(self):
        return self.total_waste_kg / self.period_days

    @property
    def total_tonnes(self):
        return self.total_waste_kg / 1000.0

    @property
    def recycling_rate_pct(self):
        if self.total_waste_kg <= 0:
            return 0.0
        return round((self.recyclable_waste_kg / self.total_waste_kg) * 100.0, 1)

    def __str__(self):
        return f"{self.industry.name} | {self.reporting_date} | {self.total_waste_kg} kg"


class Alert(models.Model):
    """Automatic threshold alert with lifecycle and duplicate-prevention metadata."""

    industry = models.ForeignKey(
        Industry, on_delete=models.CASCADE, related_name="alerts"
    )
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    status = models.CharField(
        max_length=20, choices=ALERT_STATUS_CHOICES, default="active"
    )
    actual_consumption = models.FloatField()
    expected_consumption = models.FloatField()
    deviation_pct = models.FloatField()
    unit = models.CharField(max_length=24)
    title = models.CharField(max_length=200)
    reason = models.TextField()
    recommendation = models.TextField()
    reading_date = models.DateField(null=True, blank=True)
    source_reading_id = models.IntegerField(null=True, blank=True)
    occurrence_count = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    acknowledged_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acknowledged_alerts",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_alerts",
    )

    class Meta:
        ordering = ["-updated_at", "-created_at"]
        indexes = [
            models.Index(fields=["industry", "resource_type", "status"]),
        ]

    def __str__(self):
        return f"[{self.severity.upper()}] {self.industry.name} - {self.resource_type} ({self.deviation_pct:+.1f}%)"


class AIRecommendation(models.Model):
    """Stored AI-generated or rule-based sustainability recommendations grounded in DB readings."""

    SOURCE_MODE_CHOICES = [
        ("llm", "LLM API"),
        ("rule_based", "Rule-Based Sustainability Engine"),
    ]

    industry = models.ForeignKey(
        Industry, on_delete=models.CASCADE, related_name="ai_recommendations"
    )
    resource_type = models.CharField(
        max_length=20,
        choices=RESOURCE_TYPE_CHOICES + [("overall", "Overall")],
    )
    issue_detected = models.CharField(max_length=255)
    ai_analysis = models.TextField()
    possible_reasons = models.JSONField(default=list)
    recommended_actions = models.JSONField(default=list)
    potential_impact = models.TextField()
    estimated_savings_inr = models.FloatField(null=True, blank=True)
    estimated_resource_savings = models.CharField(max_length=120, blank=True)
    deviation_pct = models.FloatField(default=0.0)
    source_mode = models.CharField(
        max_length=20, choices=SOURCE_MODE_CHOICES, default="rule_based"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.industry.name} | {self.resource_type} | {self.issue_detected[:50]}"


class AIChatMessage(models.Model):
    """Persisted AI Advisor conversation messages per industry and user."""

    ROLE_CHOICES = [
        ("user", "User"),
        ("assistant", "Assistant"),
    ]

    industry = models.ForeignKey(
        Industry, on_delete=models.CASCADE, related_name="chat_messages"
    )
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    message = models.TextField()
    source_mode = models.CharField(max_length=20, default="rule_based")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.industry.name} | {self.role}: {self.message[:40]}"
