"""Transparent Sustainability Score calculation engine for Eco-Pilot AI."""

from datetime import timedelta
from django.utils import timezone
from ..models import ElectricityReading, ResourceThreshold, WasteReading, WaterReading


def _efficiency_score_from_ratio(ratio):
    """
    Transparent piecewise linear efficiency score (0-100) based on actual/threshold ratio.
    - ratio <= 0.90: 100 (10%+ below threshold)
    - 0.90 < ratio <= 1.00: 100 -> 90
    - ratio > 1.00: max(0, 90 - (ratio - 1.00) * 120)
      Example: +10% excess (1.10) => 78.0
               +25% excess (1.25) => 60.0
               +45% excess (1.45) => 36.0
    """
    if ratio is None:
        return None
    if ratio <= 0.90:
        return 100.0
    if ratio <= 1.00:
        return round(100.0 - (ratio - 0.90) * 100.0, 1)
    return round(max(0.0, 90.0 - (ratio - 1.00) * 120.0), 1)


def compute_sustainability_score(industry, start_date=None, end_date=None):
    """
    Calculate transparent sustainability score out of 100 for an industry over a date range.
    Weights:
      - Electricity Efficiency: 35%
      - Water Efficiency: 35%
      - Waste Management & Recycling: 30% (60% generation control + 40% recycling rate)
    """
    threshold, _ = ResourceThreshold.objects.get_or_create(industry=industry)

    if end_date is None:
        end_date = timezone.localdate()
    if start_date is None:
        start_date = end_date - timedelta(days=29)

    elec_qs = ElectricityReading.objects.filter(
        industry=industry, reporting_date__gte=start_date, reporting_date__lte=end_date
    )
    water_qs = WaterReading.objects.filter(
        industry=industry, reporting_date__gte=start_date, reporting_date__lte=end_date
    )
    waste_qs = WasteReading.objects.filter(
        industry=industry, reporting_date__gte=start_date, reporting_date__lte=end_date
    )

    elec_daily_vals = [r.daily_equivalent_kwh for r in elec_qs]
    water_daily_vals = [r.daily_equivalent_litres for r in water_qs]
    waste_daily_vals = [r.daily_equivalent_kg for r in waste_qs]

    elec_avg = sum(elec_daily_vals) / len(elec_daily_vals) if elec_daily_vals else None
    water_avg = sum(water_daily_vals) / len(water_daily_vals) if water_daily_vals else None
    waste_avg = sum(waste_daily_vals) / len(waste_daily_vals) if waste_daily_vals else None

    elec_ratio = (
        elec_avg / threshold.electricity_daily_kwh
        if (elec_avg is not None and threshold.electricity_daily_kwh > 0)
        else None
    )
    water_ratio = (
        water_avg / threshold.water_daily_litres
        if (water_avg is not None and threshold.water_daily_litres > 0)
        else None
    )
    waste_ratio = (
        waste_avg / threshold.waste_daily_kg
        if (waste_avg is not None and threshold.waste_daily_kg > 0)
        else None
    )

    elec_score = _efficiency_score_from_ratio(elec_ratio)
    water_score = _efficiency_score_from_ratio(water_ratio)

    waste_gen_score = _efficiency_score_from_ratio(waste_ratio)
    total_waste_sum = sum(r.total_waste_kg for r in waste_qs)
    recyclable_sum = sum(r.recyclable_waste_kg for r in waste_qs)
    recycling_rate_pct = (
        round((recyclable_sum / total_waste_sum) * 100.0, 1)
        if total_waste_sum > 0
        else None
    )

    if waste_gen_score is not None and recycling_rate_pct is not None:
        target_rec = max(threshold.target_recycling_pct, 1.0)
        recycling_subscore = min(100.0, (recycling_rate_pct / target_rec) * 100.0)
        waste_score = round(0.60 * waste_gen_score + 0.40 * recycling_subscore, 1)
    else:
        recycling_subscore = None
        waste_score = waste_gen_score

    weighted_parts = []
    if elec_score is not None:
        weighted_parts.append((elec_score, 0.35))
    if water_score is not None:
        weighted_parts.append((water_score, 0.35))
    if waste_score is not None:
        weighted_parts.append((waste_score, 0.30))

    if weighted_parts:
        total_weight = sum(w for _, w in weighted_parts)
        overall_score = round(
            sum(score * weight for score, weight in weighted_parts) / total_weight, 1
        )
    else:
        overall_score = 0.0

    if overall_score >= 85:
        rating = "Excellent"
        rating_color = "success"
    elif overall_score >= 70:
        rating = "Good"
        rating_color = "success"
    elif overall_score >= 50:
        rating = "Moderate — Action Needed"
        rating_color = "warning"
    else:
        rating = "Critical — High Inefficiency"
        rating_color = "danger"

    return {
        "overall_score": overall_score,
        "rating": rating,
        "rating_color": rating_color,
        "electricity_score": elec_score if elec_score is not None else 0.0,
        "water_score": water_score if water_score is not None else 0.0,
        "waste_score": waste_score if waste_score is not None else 0.0,
        "has_electricity_data": elec_score is not None,
        "has_water_data": water_score is not None,
        "has_waste_data": waste_score is not None,
        "details": {
            "weights": {"electricity": 35, "water": 35, "waste": 30},
            "electricity_avg_daily_kwh": round(elec_avg, 1) if elec_avg is not None else 0.0,
            "electricity_threshold_kwh": threshold.electricity_daily_kwh,
            "water_avg_daily_litres": round(water_avg, 1) if water_avg is not None else 0.0,
            "water_threshold_litres": threshold.water_daily_litres,
            "waste_avg_daily_kg": round(waste_avg, 1) if waste_avg is not None else 0.0,
            "waste_threshold_kg": threshold.waste_daily_kg,
            "waste_gen_subscore": waste_gen_score if waste_gen_score is not None else 0.0,
            "recycling_rate_pct": recycling_rate_pct if recycling_rate_pct is not None else 0.0,
            "target_recycling_pct": threshold.target_recycling_pct,
            "recycling_subscore": round(recycling_subscore, 1)
            if recycling_subscore is not None
            else 0.0,
            "formula_summary": (
                "Overall = 0.35 * Electricity Score + 0.35 * Water Score + 0.30 * Waste Score. "
                "Efficiency sub-scores award 90-100 pts when average daily usage is within threshold, "
                "and deduct 1.2 pts per 1% excess above threshold. Waste Score combines 60% generation control "
                "and 40% recycling rate vs configured target."
            ),
        },
    }
