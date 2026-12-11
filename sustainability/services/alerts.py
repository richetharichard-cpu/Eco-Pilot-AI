"""Automatic alert generation and deduplication engine for Eco-Pilot AI."""

from django.utils import timezone
from ..models import Alert, ElectricityReading, ResourceThreshold, WasteReading, WaterReading


def _build_reason_and_recommendation(resource_type, actual, expected, deviation_pct, reading):
    if resource_type == "electricity":
        reason = (
            f"Electricity consumption of {actual:,.1f} kWh exceeded the expected baseline "
            f"of {expected:,.1f} kWh by {deviation_pct:.1f}%."
        )
        if getattr(reading, "operating_hours", 0) > 16:
            reason += f" Extended runtime ({reading.operating_hours:.1f} hrs) detected."
        rec = (
            "Conduct an energy audit on high-load motors/compressors, enforce idle shutdown schedules, "
            "and review non-production hour power draw."
        )
    elif resource_type == "water":
        source = getattr(reading, "water_source", "Supply")
        reason = (
            f"Water usage of {actual:,.1f} Litres ({source}) exceeded the configured baseline "
            f"of {expected:,.1f} Litres by {deviation_pct:.1f}%."
        )
        rec = (
            "Inspect distribution pipelines and process valves for leaks, install flow meters on "
            "high-consumption lines, and increase recycled water reuse."
        )
    else:
        recycling_pct = getattr(reading, "recycling_rate_pct", 0.0)
        reason = (
            f"Waste generation of {actual:,.1f} kg exceeded the configured baseline "
            f"of {expected:,.1f} kg by {deviation_pct:.1f}% (recycling rate: {recycling_pct:.1f}%)."
        )
        rec = (
            "Segregate scrap and packaging streams at source, calibrate material cutting/processing "
            "to reduce rejects, and route recyclables to authorized recyclers."
        )
    return reason, rec


def evaluate_reading_and_trigger_alert(resource_type, reading):
    """
    Evaluate a single ElectricityReading, WaterReading, or WasteReading against
    the industry's configurable ResourceThreshold.
    Prevents duplicate alerts for the same unresolved (active/acknowledged) issue.
    Returns (severity, alert_obj_or_None).
    """
    industry = reading.industry
    threshold, _ = ResourceThreshold.objects.get_or_create(industry=industry)
    days = reading.period_days

    if resource_type == "electricity":
        actual = reading.consumption_kwh
        expected = threshold.electricity_daily_kwh * days
        unit = "kWh"
    elif resource_type == "water":
        actual = reading.consumption_litres
        expected = threshold.water_daily_litres * days
        unit = "Litres"
    elif resource_type == "waste":
        actual = reading.total_waste_kg
        expected = threshold.waste_daily_kg * days
        unit = "kg"
    else:
        return "normal", None

    if expected <= 0:
        return "normal", None

    deviation_pct = round(((actual - expected) / expected) * 100.0, 1)

    if deviation_pct >= threshold.critical_excess_pct:
        severity = "critical"
    elif deviation_pct >= threshold.warning_excess_pct:
        severity = "warning"
    else:
        severity = "normal"

    if severity == "normal":
        return "normal", None

    reason, recommendation = _build_reason_and_recommendation(
        resource_type, actual, expected, deviation_pct, reading
    )
    title = (
        f"{resource_type.capitalize()} {severity.capitalize()} Alert: "
        f"+{deviation_pct:.1f}% above baseline"
    )

    # Duplicate prevention: reuse any unresolved alert for same industry + resource_type
    existing = Alert.objects.filter(
        industry=industry,
        resource_type=resource_type,
        status__in=["active", "acknowledged"],
    ).first()

    if existing:
        # Escalate severity if newly critical, or update latest reading details
        if severity == "critical" or existing.severity == "warning":
            existing.severity = severity
        existing.actual_consumption = round(actual, 2)
        existing.expected_consumption = round(expected, 2)
        existing.deviation_pct = deviation_pct
        existing.unit = unit
        existing.title = title
        existing.reason = reason
        existing.recommendation = recommendation
        existing.reading_date = reading.reporting_date
        existing.source_reading_id = reading.id
        existing.occurrence_count += 1
        existing.save()
        return severity, existing

    alert = Alert.objects.create(
        industry=industry,
        resource_type=resource_type,
        severity=severity,
        status="active",
        actual_consumption=round(actual, 2),
        expected_consumption=round(expected, 2),
        deviation_pct=deviation_pct,
        unit=unit,
        title=title,
        reason=reason,
        recommendation=recommendation,
        reading_date=reading.reporting_date,
        source_reading_id=reading.id,
    )
    return severity, alert


def evaluate_latest_readings_for_industry(industry):
    """Re-evaluate the latest reading of each resource after threshold changes."""
    triggered = []
    latest_elec = ElectricityReading.objects.filter(industry=industry).order_by("-reporting_date", "-id").first()
    latest_water = WaterReading.objects.filter(industry=industry).order_by("-reporting_date", "-id").first()
    latest_waste = WasteReading.objects.filter(industry=industry).order_by("-reporting_date", "-id").first()

    for rtype, rec in [
        ("electricity", latest_elec),
        ("water", latest_water),
        ("waste", latest_waste),
    ]:
        if rec:
            sev, alert = evaluate_reading_and_trigger_alert(rtype, rec)
            if alert:
                triggered.append(alert)
    return triggered
