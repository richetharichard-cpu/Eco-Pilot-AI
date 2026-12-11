"""Resource analysis, date filtering, trends, and cross-industry comparison."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from django.utils import timezone
from ..models import (
    Alert,
    ElectricityReading,
    Industry,
    ResourceThreshold,
    WasteReading,
    WaterReading,
)
from .scoring import compute_sustainability_score


def resolve_date_range(range_key="30d", start_str=None, end_str=None, reference_date=None):
    """Resolve filter key (today, 7d, 30d, 90d, custom) into (start_date, end_date, prev_start, prev_end)."""
    today = reference_date or timezone.localdate()

    if range_key == "custom" and start_str and end_str:
        try:
            start_d = datetime.strptime(start_str, "%Y-%m-%d").date()
            end_d = datetime.strptime(end_str, "%Y-%m-%d").date()
            if start_d > end_d:
                start_d, end_d = end_d, start_d
        except ValueError:
            start_d = today - timedelta(days=29)
            end_d = today
    elif range_key == "today":
        start_d = today
        end_d = today
    elif range_key == "7d":
        start_d = today - timedelta(days=6)
        end_d = today
    elif range_key == "90d":
        start_d = today - timedelta(days=89)
        end_d = today
    else:
        range_key = "30d"
        start_d = today - timedelta(days=29)
        end_d = today

    span_days = (end_d - start_d).days + 1
    prev_end = start_d - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    return range_key, start_d, end_d, prev_start, prev_end


def _pct_change(current, previous):
    if previous is None or previous == 0:
        return None
    return round(((current - previous) / previous) * 100.0, 1)


def _status_from_deviation(deviation_pct, threshold):
    if deviation_pct >= threshold.critical_excess_pct:
        return "critical"
    if deviation_pct >= threshold.warning_excess_pct:
        return "warning"
    return "normal"


def get_dashboard_analytics(industry, range_key="30d", start_str=None, end_str=None):
    """Compute full KPIs, chart time-series, breakdowns, and industry comparisons."""
    threshold, _ = ResourceThreshold.objects.get_or_create(industry=industry)

    # Anchor "today" to latest reading date if user hasn't entered today's date yet?
    # Better: use real localdate(), and ensure demo data ends on localdate()!
    range_key, start_d, end_d, prev_start, prev_end = resolve_date_range(
        range_key, start_str, end_str
    )

    elec_qs = list(
        ElectricityReading.objects.filter(
            industry=industry, reporting_date__gte=start_d, reporting_date__lte=end_d
        ).order_by("reporting_date", "id")
    )
    water_qs = list(
        WaterReading.objects.filter(
            industry=industry, reporting_date__gte=start_d, reporting_date__lte=end_d
        ).order_by("reporting_date", "id")
    )
    waste_qs = list(
        WasteReading.objects.filter(
            industry=industry, reporting_date__gte=start_d, reporting_date__lte=end_d
        ).order_by("reporting_date", "id")
    )

    prev_elec_qs = list(
        ElectricityReading.objects.filter(
            industry=industry, reporting_date__gte=prev_start, reporting_date__lte=prev_end
        )
    )
    prev_water_qs = list(
        WaterReading.objects.filter(
            industry=industry, reporting_date__gte=prev_start, reporting_date__lte=prev_end
        )
    )
    prev_waste_qs = list(
        WasteReading.objects.filter(
            industry=industry, reporting_date__gte=prev_start, reporting_date__lte=prev_end
        )
    )

    # Historical averages across all stored readings
    all_elec = list(ElectricityReading.objects.filter(industry=industry))
    all_water = list(WaterReading.objects.filter(industry=industry))
    all_waste = list(WasteReading.objects.filter(industry=industry))

    hist_elec_avg = (
        round(sum(r.daily_equivalent_kwh for r in all_elec) / len(all_elec), 1)
        if all_elec
        else 0.0
    )
    hist_water_avg = (
        round(sum(r.daily_equivalent_litres for r in all_water) / len(all_water), 1)
        if all_water
        else 0.0
    )
    hist_waste_avg = (
        round(sum(r.daily_equivalent_kg for r in all_waste) / len(all_waste), 1)
        if all_waste
        else 0.0
    )

    # Current period totals
    total_elec_kwh = round(sum(r.consumption_kwh for r in elec_qs), 1)
    total_elec_cost = round(sum(r.bill_amount_inr for r in elec_qs), 2)
    total_elec_prod = sum(r.production_quantity for r in elec_qs)
    total_elec_hours = round(sum(r.operating_hours for r in elec_qs), 1)

    total_water_litres = round(sum(r.consumption_litres for r in water_qs), 1)
    total_water_cost = round(sum(r.bill_amount_inr for r in water_qs), 2)
    total_water_prod = sum(r.production_quantity for r in water_qs)

    total_waste_kg = round(sum(r.total_waste_kg for r in waste_qs), 1)
    total_recyclable_kg = round(sum(r.recyclable_waste_kg for r in waste_qs), 1)
    total_non_recyclable_kg = round(sum(r.non_recyclable_waste_kg for r in waste_qs), 1)
    total_organic_kg = round(sum(r.organic_waste_kg for r in waste_qs), 1)
    estimated_waste_cost = round(total_waste_kg * threshold.waste_disposal_inr_per_kg, 2)

    total_cost_inr = round(total_elec_cost + total_water_cost + estimated_waste_cost, 2)

    # Previous period totals
    prev_elec_kwh = round(sum(r.consumption_kwh for r in prev_elec_qs), 1)
    prev_water_litres = round(sum(r.consumption_litres for r in prev_water_qs), 1)
    prev_waste_kg = round(sum(r.total_waste_kg for r in prev_waste_qs), 1)

    # Daily averages in selected range
    avg_daily_elec = (
        round(sum(r.daily_equivalent_kwh for r in elec_qs) / len(elec_qs), 1)
        if elec_qs
        else 0.0
    )
    avg_daily_water = (
        round(sum(r.daily_equivalent_litres for r in water_qs) / len(water_qs), 1)
        if water_qs
        else 0.0
    )
    avg_daily_waste = (
        round(sum(r.daily_equivalent_kg for r in waste_qs) / len(waste_qs), 1)
        if waste_qs
        else 0.0
    )

    # Latest single-day readings & deviations
    latest_elec = elec_qs[-1] if elec_qs else (all_elec[0] if all_elec else None)
    latest_water = water_qs[-1] if water_qs else (all_water[0] if all_water else None)
    latest_waste = waste_qs[-1] if waste_qs else (all_waste[0] if all_waste else None)

    latest_elec_dev = (
        round(((latest_elec.daily_equivalent_kwh - threshold.electricity_daily_kwh) / threshold.electricity_daily_kwh) * 100.0, 1)
        if latest_elec and threshold.electricity_daily_kwh > 0
        else 0.0
    )
    latest_water_dev = (
        round(((latest_water.daily_equivalent_litres - threshold.water_daily_litres) / threshold.water_daily_litres) * 100.0, 1)
        if latest_water and threshold.water_daily_litres > 0
        else 0.0
    )
    latest_waste_dev = (
        round(((latest_waste.daily_equivalent_kg - threshold.waste_daily_kg) / threshold.waste_daily_kg) * 100.0, 1)
        if latest_waste and threshold.waste_daily_kg > 0
        else 0.0
    )

    # Alerts summary
    active_alerts = Alert.objects.filter(
        industry=industry, status__in=["active", "acknowledged"]
    ).order_by("-updated_at")
    all_alerts = Alert.objects.filter(industry=industry)
    severity_counts = {
        "critical": active_alerts.filter(severity="critical").count(),
        "warning": active_alerts.filter(severity="warning").count(),
        "resolved": all_alerts.filter(status="resolved").count(),
    }

    # Sustainability score
    score_data = compute_sustainability_score(industry, start_d, end_d)

    # Daily time-series maps
    elec_by_day = defaultdict(lambda: {"kwh": 0.0, "cost": 0.0, "prod": 0.0})
    for r in elec_qs:
        k = r.reporting_date.isoformat()
        elec_by_day[k]["kwh"] += r.consumption_kwh
        elec_by_day[k]["cost"] += r.bill_amount_inr
        elec_by_day[k]["prod"] += r.production_quantity

    water_by_day = defaultdict(lambda: {"litres": 0.0, "cost": 0.0})
    water_by_source = defaultdict(float)
    for r in water_qs:
        k = r.reporting_date.isoformat()
        water_by_day[k]["litres"] += r.consumption_litres
        water_by_day[k]["cost"] += r.bill_amount_inr
        water_by_source[r.water_source] += r.consumption_litres

    waste_by_day = defaultdict(lambda: {"total": 0.0, "recyclable": 0.0, "non_recyclable": 0.0, "organic": 0.0})
    for r in waste_qs:
        k = r.reporting_date.isoformat()
        waste_by_day[k]["total"] += r.total_waste_kg
        waste_by_day[k]["recyclable"] += r.recyclable_waste_kg
        waste_by_day[k]["non_recyclable"] += r.non_recyclable_waste_kg
        waste_by_day[k]["organic"] += r.organic_waste_kg

    # Unified sorted date axis
    all_dates = sorted(
        set(elec_by_day.keys()) | set(water_by_day.keys()) | set(waste_by_day.keys())
    )
    daily_series = {
        "labels": all_dates,
        "electricity_kwh": [round(elec_by_day[d]["kwh"], 1) for d in all_dates],
        "electricity_cost_inr": [round(elec_by_day[d]["cost"], 2) for d in all_dates],
        "electricity_threshold": [threshold.electricity_daily_kwh for _ in all_dates],
        "water_litres": [round(water_by_day[d]["litres"], 1) for d in all_dates],
        "water_cost_inr": [round(water_by_day[d]["cost"], 2) for d in all_dates],
        "water_threshold": [threshold.water_daily_litres for _ in all_dates],
        "waste_total_kg": [round(waste_by_day[d]["total"], 1) for d in all_dates],
        "waste_recyclable_kg": [round(waste_by_day[d]["recyclable"], 1) for d in all_dates],
        "waste_non_recyclable_kg": [round(waste_by_day[d]["non_recyclable"], 1) for d in all_dates],
        "waste_organic_kg": [round(waste_by_day[d]["organic"], 1) for d in all_dates],
        "waste_threshold": [threshold.waste_daily_kg for _ in all_dates],
    }

    # Monthly aggregation (across last 90-180 days so monthly bars are always informative)
    monthly_elec = defaultdict(lambda: {"kwh": 0.0, "cost": 0.0})
    monthly_water = defaultdict(lambda: {"litres": 0.0, "cost": 0.0})
    monthly_waste = defaultdict(lambda: {"total": 0.0, "recyclable": 0.0})

    for r in all_elec:
        mk = r.reporting_date.strftime("%Y-%m")
        monthly_elec[mk]["kwh"] += r.consumption_kwh
        monthly_elec[mk]["cost"] += r.bill_amount_inr
    for r in all_water:
        mk = r.reporting_date.strftime("%Y-%m")
        monthly_water[mk]["litres"] += r.consumption_litres
        monthly_water[mk]["cost"] += r.bill_amount_inr
    for r in all_waste:
        mk = r.reporting_date.strftime("%Y-%m")
        monthly_waste[mk]["total"] += r.total_waste_kg
        monthly_waste[mk]["recyclable"] += r.recyclable_waste_kg

    month_keys = sorted(
        set(monthly_elec.keys()) | set(monthly_water.keys()) | set(monthly_waste.keys())
    )[-6:]

    monthly_series = {
        "labels": [datetime.strptime(m, "%Y-%m").strftime("%b %Y") for m in month_keys],
        "electricity_kwh": [round(monthly_elec[m]["kwh"], 1) for m in month_keys],
        "electricity_cost_inr": [round(monthly_elec[m]["cost"], 2) for m in month_keys],
        "water_kl": [round(monthly_water[m]["litres"] / 1000.0, 2) for m in month_keys],
        "water_cost_inr": [round(monthly_water[m]["cost"], 2) for m in month_keys],
        "waste_kg": [round(monthly_waste[m]["total"], 1) for m in month_keys],
    }

    # Industry sustainability performance comparison
    industry_comparison = []
    for ind in Industry.objects.all():
        ind_score = compute_sustainability_score(ind, start_d, end_d)
        industry_comparison.append(
            {
                "id": ind.id,
                "name": ind.name,
                "category": ind.category,
                "location": ind.location,
                "is_simulated": ind.is_simulated,
                "overall_score": ind_score["overall_score"],
                "electricity_score": ind_score["electricity_score"],
                "water_score": ind_score["water_score"],
                "waste_score": ind_score["waste_score"],
            }
        )

    # Efficiency per unit of production
    elec_per_unit = round(total_elec_kwh / total_elec_prod, 3) if total_elec_prod > 0 else None
    water_per_unit = round(total_water_litres / total_water_prod, 2) if total_water_prod > 0 else None
    waste_prod_total = sum(r.production_quantity for r in waste_qs if r.production_quantity > 0)
    if waste_prod_total <= 0:
        waste_prod_total = total_elec_prod
    waste_per_unit = round(total_waste_kg / waste_prod_total, 3) if waste_prod_total > 0 else None
    recycling_rate_pct = (
        round((total_recyclable_kg / total_waste_kg) * 100.0, 1)
        if total_waste_kg > 0
        else 0.0
    )

    # Normalized comparison index (% of daily threshold)
    elec_index = round((avg_daily_elec / threshold.electricity_daily_kwh) * 100.0, 1) if threshold.electricity_daily_kwh > 0 else 0.0
    water_index = round((avg_daily_water / threshold.water_daily_litres) * 100.0, 1) if threshold.water_daily_litres > 0 else 0.0
    waste_index = round((avg_daily_waste / threshold.waste_daily_kg) * 100.0, 1) if threshold.waste_daily_kg > 0 else 0.0

    prev_avg_elec = round(sum(r.daily_equivalent_kwh for r in prev_elec_qs) / len(prev_elec_qs), 1) if prev_elec_qs else 0.0
    prev_avg_water = round(sum(r.daily_equivalent_litres for r in prev_water_qs) / len(prev_water_qs), 1) if prev_water_qs else 0.0
    prev_avg_waste = round(sum(r.daily_equivalent_kg for r in prev_waste_qs) / len(prev_waste_qs), 1) if prev_waste_qs else 0.0

    return {
        "industry": {
            "id": industry.id,
            "name": industry.name,
            "category": industry.category,
            "location": industry.location,
            "production_unit_label": industry.production_unit_label,
            "is_simulated": industry.is_simulated,
        },
        "filter": {
            "range": range_key,
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "prev_start_date": prev_start.isoformat(),
            "prev_end_date": prev_end.isoformat(),
        },
        "kpis": {
            "total_electricity_kwh": total_elec_kwh,
            "electricity_change_pct": _pct_change(total_elec_kwh, prev_elec_kwh),
            "total_water_litres": total_water_litres,
            "total_water_kl": round(total_water_litres / 1000.0, 2),
            "water_change_pct": _pct_change(total_water_litres, prev_water_litres),
            "total_waste_kg": total_waste_kg,
            "total_waste_tonnes": round(total_waste_kg / 1000.0, 3),
            "waste_change_pct": _pct_change(total_waste_kg, prev_waste_kg),
            "active_alerts_count": active_alerts.count(),
            "critical_alerts_count": severity_counts["critical"],
            "warning_alerts_count": severity_counts["warning"],
            "sustainability_score": score_data["overall_score"],
            "sustainability_rating": score_data["rating"],
            "estimated_total_cost_inr": total_cost_inr,
            "electricity_cost_inr": total_elec_cost,
            "water_cost_inr": total_water_cost,
            "waste_cost_inr": estimated_waste_cost,
        },
        "score": score_data,
        "thresholds": {
            "electricity_daily_kwh": threshold.electricity_daily_kwh,
            "water_daily_litres": threshold.water_daily_litres,
            "waste_daily_kg": threshold.waste_daily_kg,
            "warning_excess_pct": threshold.warning_excess_pct,
            "critical_excess_pct": threshold.critical_excess_pct,
            "target_recycling_pct": threshold.target_recycling_pct,
        },
        "resource_analysis": {
            "electricity": {
                "latest_daily_kwh": round(latest_elec.daily_equivalent_kwh, 1) if latest_elec else 0.0,
                "latest_date": latest_elec.reporting_date.isoformat() if latest_elec else None,
                "latest_deviation_pct": latest_elec_dev,
                "status": _status_from_deviation(latest_elec_dev, threshold) if latest_elec else "normal",
                "period_avg_daily_kwh": avg_daily_elec,
                "previous_avg_daily_kwh": prev_avg_elec,
                "historical_avg_daily_kwh": hist_elec_avg,
                "threshold_daily_kwh": threshold.electricity_daily_kwh,
                "per_unit_kwh": elec_per_unit,
                "avg_cost_per_kwh": round(total_elec_cost / total_elec_kwh, 2) if total_elec_kwh > 0 else threshold.electricity_rate_inr_per_kwh,
                "total_operating_hours": total_elec_hours,
                "readings_count": len(elec_qs),
            },
            "water": {
                "latest_daily_litres": round(latest_water.daily_equivalent_litres, 1) if latest_water else 0.0,
                "latest_date": latest_water.reporting_date.isoformat() if latest_water else None,
                "latest_deviation_pct": latest_water_dev,
                "status": _status_from_deviation(latest_water_dev, threshold) if latest_water else "normal",
                "period_avg_daily_litres": avg_daily_water,
                "previous_avg_daily_litres": prev_avg_water,
                "historical_avg_daily_litres": hist_water_avg,
                "threshold_daily_litres": threshold.water_daily_litres,
                "per_unit_litres": water_per_unit,
                "avg_cost_per_kl": round(total_water_cost / (total_water_litres / 1000.0), 2) if total_water_litres > 0 else threshold.water_rate_inr_per_kl,
                "source_distribution": {k: round(v, 1) for k, v in water_by_source.items()},
                "readings_count": len(water_qs),
            },
            "waste": {
                "latest_daily_kg": round(latest_waste.daily_equivalent_kg, 1) if latest_waste else 0.0,
                "latest_date": latest_waste.reporting_date.isoformat() if latest_waste else None,
                "latest_deviation_pct": latest_waste_dev,
                "status": _status_from_deviation(latest_waste_dev, threshold) if latest_waste else "normal",
                "period_avg_daily_kg": avg_daily_waste,
                "previous_avg_daily_kg": prev_avg_waste,
                "historical_avg_daily_kg": hist_waste_avg,
                "threshold_daily_kg": threshold.waste_daily_kg,
                "per_unit_kg": waste_per_unit,
                "recycling_rate_pct": recycling_rate_pct,
                "target_recycling_pct": threshold.target_recycling_pct,
                "recyclable_kg": total_recyclable_kg,
                "non_recyclable_kg": total_non_recyclable_kg,
                "organic_kg": total_organic_kg,
                "readings_count": len(waste_qs),
            },
        },
        "charts": {
            "daily": daily_series,
            "monthly": monthly_series,
            "water_sources": {
                "labels": list(water_by_source.keys()) or ["No Data"],
                "values": [round(v, 1) for v in water_by_source.values()] or [0],
            },
            "waste_breakdown": {
                "labels": ["Recyclable", "Non-Recyclable", "Organic"],
                "values": [total_recyclable_kg, total_non_recyclable_kg, total_organic_kg],
            },
            "resource_comparison_index": {
                "labels": ["Electricity", "Water", "Waste"],
                "current_pct_of_threshold": [elec_index, water_index, waste_index],
                "threshold_baseline": [100, 100, 100],
            },
            "historical_comparison": {
                "labels": ["Electricity (kWh/day)", "Water (kL/day)", "Waste (kg/day)"],
                "current": [avg_daily_elec, round(avg_daily_water / 1000.0, 2), avg_daily_waste],
                "previous": [prev_avg_elec, round(prev_avg_water / 1000.0, 2), prev_avg_waste],
                "threshold": [
                    threshold.electricity_daily_kwh,
                    round(threshold.water_daily_litres / 1000.0, 2),
                    threshold.waste_daily_kg,
                ],
            },
            "alert_severity_distribution": severity_counts,
            "industry_comparison": industry_comparison,
        },
        "recent_alerts": [
            {
                "id": a.id,
                "resource_type": a.resource_type,
                "severity": a.severity,
                "status": a.status,
                "actual_consumption": a.actual_consumption,
                "expected_consumption": a.expected_consumption,
                "deviation_pct": a.deviation_pct,
                "unit": a.unit,
                "title": a.title,
                "reason": a.reason,
                "recommendation": a.recommendation,
                "reading_date": a.reading_date.isoformat() if a.reading_date else None,
                "updated_at": a.updated_at.isoformat(),
                "occurrence_count": a.occurrence_count,
            }
            for a in active_alerts[:8]
        ],
    }
