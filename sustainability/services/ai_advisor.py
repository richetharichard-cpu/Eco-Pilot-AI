"""AI Sustainability Advisor & Rule-Based Fallback Engine grounded in actual DB data."""

import json
import logging
import requests
from django.conf import settings
from ..models import AIChatMessage, AIRecommendation, Alert
from .analyzer import get_dashboard_analytics

logger = logging.getLogger(__name__)


def _call_llm_api(system_prompt, user_prompt, expect_json=False):
    """Server-side LLM API call. Returns (text_or_dict, mode) or (None, 'rule_based')."""
    api_key = getattr(settings, "LLM_API_KEY", "")
    if not api_key:
        return None, "rule_based"

    url = getattr(settings, "LLM_API_URL", "https://api.openai.com/v1/chat/completions")
    model = getattr(settings, "LLM_MODEL", "gpt-4o-mini")
    timeout = getattr(settings, "LLM_TIMEOUT_SECONDS", 15)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if expect_json:
        payload["response_format"] = {"type": "json_object"}

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        if expect_json:
            return json.loads(content), "llm"
        return content, "llm"
    except Exception as exc:
        logger.warning("LLM API unavailable, falling back to rule-based engine: %s", exc)
        return None, "rule_based"


def _rule_based_resource_recommendation(industry, resource_type, analytics):
    """Deterministic, data-grounded recommendation generator for Electricity, Water, or Waste."""
    ra = analytics["resource_analysis"][resource_type]
    kpis = analytics["kpis"]
    readings_count = ra["readings_count"]

    if readings_count == 0:
        return {
            "resource_type": resource_type,
            "issue_detected": f"Insufficient {resource_type} data recorded in the selected window.",
            "ai_analysis": (
                f"No {resource_type} consumption entries were found for {industry.name} in the last 30 days. "
                "Log at least 3 daily readings to enable baseline deviation and savings estimation."
            ),
            "possible_reasons": ["Manual resource readings have not been submitted yet."],
            "recommended_actions": [
                f"Enter daily {resource_type} readings under Data Collection.",
                "Verify unit thresholds in Settings.",
            ],
            "potential_impact": "Insufficient data to estimate financial or resource savings.",
            "estimated_savings_inr": None,
            "estimated_resource_savings": "",
            "deviation_pct": 0.0,
            "source_mode": "rule_based",
        }

    if resource_type == "electricity":
        latest_val = ra["latest_daily_kwh"]
        threshold_val = ra["threshold_daily_kwh"]
        period_avg = ra["period_avg_daily_kwh"]
        hist_avg = ra["historical_avg_daily_kwh"]
        dev = ra["latest_deviation_pct"]
        rate = ra["avg_cost_per_kwh"]
        per_unit = ra["per_unit_kwh"]

        if dev >= analytics["thresholds"]["critical_excess_pct"]:
            issue = f"Electricity consumption is {dev:.1f}% above the expected baseline ({latest_val:,.0f} vs {threshold_val:,.0f} kWh/day)."
        elif dev >= analytics["thresholds"]["warning_excess_pct"]:
            issue = f"Electricity consumption is elevated at +{dev:.1f}% above baseline ({latest_val:,.0f} vs {threshold_val:,.0f} kWh/day)."
        elif dev > 0:
            issue = f"Electricity usage is slightly above target (+{dev:.1f}%), averaging {period_avg:,.1f} kWh/day."
        else:
            issue = f"Electricity consumption is within configured threshold ({latest_val:,.0f} vs {threshold_val:,.0f} kWh/day, {dev:+.1f}%)."

        analysis = (
            f"{industry.name} recorded {latest_val:,.1f} kWh/day on {ra['latest_date']}, compared to its "
            f"configured baseline of {threshold_val:,.1f} kWh/day and 30-day average of {period_avg:,.1f} kWh/day "
            f"(historical average: {hist_avg:,.1f} kWh/day)."
        )
        if per_unit is not None:
            analysis += f" Energy intensity is currently {per_unit:.3f} kWh per {industry.production_unit_label}."

        reasons = []
        if dev > 0:
            reasons.append("High base-load draw from inefficient or aging motors, HVAC, or compressors.")
            reasons.append("Equipment operating during idle shifts or non-production hours.")
            reasons.append("Deferred preventive maintenance increasing friction and power factor losses.")
            if ra["total_operating_hours"] > readings_count * 14:
                reasons.append(
                    f"Extended average shift hours ({ra['total_operating_hours'] / max(readings_count, 1):.1f} hrs/day) driving peak tariff load."
                )
        else:
            reasons.append("Current shift scheduling and equipment loads are aligned with baseline targets.")

        actions = (
            [
                "Conduct a targeted energy audit on top-consuming machinery and compressed air lines.",
                "Inspect motors, belts, and capacitor banks to restore power factor above 0.95.",
                "Introduce automated idle shutdown schedules between shifts and lunch breaks.",
                "Track sub-meter electricity draw during non-production hours to eliminate phantom load.",
            ]
            if dev > 0
            else [
                "Maintain preventive maintenance cadence and power factor monitoring.",
                "Benchmark per-unit energy intensity weekly to lock in current efficiency.",
            ]
        )

        excess_daily = max(0.0, period_avg - threshold_val)
        if readings_count >= 3 and excess_daily > 0 and rate > 0:
            # Conservative 70% recoverable share of excess over 30 days
            recoverable_kwh = round(excess_daily * 30 * 0.70, 0)
            savings_inr = round(recoverable_kwh * rate, 0)
            impact = (
                f"Returning usage toward the {threshold_val:,.0f} kWh/day baseline can save approximately "
                f"{recoverable_kwh:,.0f} kWh/month (~₹{savings_inr:,.0f}/month at ₹{rate:.2f}/kWh)."
            )
            res_str = f"{recoverable_kwh:,.0f} kWh/month"
        elif readings_count < 3:
            savings_inr = None
            res_str = ""
            impact = "Insufficient historical readings (need at least 3 days) to project reliable monthly savings."
        else:
            savings_inr = 0.0
            res_str = "On target"
            impact = "Consumption is within baseline; continue monitoring peak-hour kVA demand charges."

        return {
            "resource_type": "electricity",
            "issue_detected": issue,
            "ai_analysis": analysis,
            "possible_reasons": reasons,
            "recommended_actions": actions,
            "potential_impact": impact,
            "estimated_savings_inr": savings_inr,
            "estimated_resource_savings": res_str,
            "deviation_pct": dev,
            "source_mode": "rule_based",
        }

    if resource_type == "water":
        latest_val = ra["latest_daily_litres"]
        threshold_val = ra["threshold_daily_litres"]
        period_avg = ra["period_avg_daily_litres"]
        dev = ra["latest_deviation_pct"]
        rate_kl = ra["avg_cost_per_kl"]
        sources = ra["source_distribution"]
        recycled_litres = sources.get("Recycled", 0.0)
        total_water = sum(sources.values())
        recycled_share = round((recycled_litres / total_water) * 100.0, 1) if total_water > 0 else 0.0
        tanker_litres = sources.get("Tanker", 0.0)

        if dev >= analytics["thresholds"]["critical_excess_pct"]:
            issue = f"Water consumption is {dev:.1f}% above the expected baseline ({latest_val:,.0f} vs {threshold_val:,.0f} L/day)."
        elif dev >= analytics["thresholds"]["warning_excess_pct"]:
            issue = f"Water usage exceeds configured threshold by {dev:.1f}% ({latest_val:,.0f} vs {threshold_val:,.0f} L/day)."
        else:
            issue = f"Water usage is within threshold ({latest_val:,.0f} vs {threshold_val:,.0f} L/day, {dev:+.1f}%)."

        analysis = (
            f"{industry.name} consumed {latest_val:,.0f} L/day on {ra['latest_date']} against a baseline of "
            f"{threshold_val:,.0f} L/day (30-day average: {period_avg:,.0f} L/day). "
            f"Recycled water accounts for {recycled_share:.1f}% of total intake."
        )
        if ra["per_unit_litres"] is not None:
            analysis += f" Water intensity stands at {ra['per_unit_litres']:.2f} Litres per {industry.production_unit_label}."

        reasons = []
        if dev > 0:
            reasons.append("Unchecked pipeline leaks, overflowing storage tanks, or faulty float valves.")
            reasons.append("High single-pass cooling or washing water without closed-loop recirculation.")
            if tanker_litres > 0:
                reasons.append(f"Reliance on high-cost tanker supply ({tanker_litres:,.0f} L in period) increasing ₹/kL cost.")
            if recycled_share < 20.0:
                reasons.append(f"Low water recycling share ({recycled_share:.1f}%) increasing freshwater withdrawal.")
        else:
            reasons.append("Freshwater intake is controlled; focus on expanding ETP/STP water reuse.")

        actions = [
            "Perform pressure-drop leak detection across borewell, municipal, and process distribution headers.",
            "Install digital sub-meters and auto-shutoff nozzles on washing and cooling lines.",
            "Route treated greywater/ETP effluent to cooling towers, floor washing, and landscaping.",
            "Schedule daily water balance reconciliation to catch night-time leakage.",
        ]

        excess_daily_l = max(0.0, period_avg - threshold_val)
        if readings_count >= 3 and excess_daily_l > 0 and rate_kl > 0:
            recoverable_kl = round((excess_daily_l * 30 * 0.65) / 1000.0, 1)
            savings_inr = round(recoverable_kl * rate_kl, 0)
            impact = (
                f"Closing leaks and expanding reuse can save ~{recoverable_kl:,.1f} kL/month "
                f"(~₹{savings_inr:,.0f}/month at ₹{rate_kl:.1f}/kL)."
            )
            res_str = f"{recoverable_kl:,.1f} kL/month ({recoverable_kl * 1000:,.0f} L)"
        elif readings_count < 3:
            savings_inr = None
            res_str = ""
            impact = "Insufficient historical data (need >= 3 readings) to estimate monthly water savings."
        else:
            savings_inr = 0.0
            res_str = "On target"
            impact = "Water intake is within baseline; increasing recycled share further reduces borewell/tanker dependency."

        return {
            "resource_type": "water",
            "issue_detected": issue,
            "ai_analysis": analysis,
            "possible_reasons": reasons,
            "recommended_actions": actions,
            "potential_impact": impact,
            "estimated_savings_inr": savings_inr,
            "estimated_resource_savings": res_str,
            "deviation_pct": dev,
            "source_mode": "rule_based",
        }

    # Waste
    latest_val = ra["latest_daily_kg"]
    threshold_val = ra["threshold_daily_kg"]
    period_avg = ra["period_avg_daily_kg"]
    dev = ra["latest_deviation_pct"]
    rec_rate = ra["recycling_rate_pct"]
    target_rec = ra["target_recycling_pct"]

    if dev >= analytics["thresholds"]["critical_excess_pct"]:
        issue = f"Waste generation is {dev:.1f}% above the expected baseline ({latest_val:,.0f} vs {threshold_val:,.0f} kg/day)."
    elif dev >= analytics["thresholds"]["warning_excess_pct"]:
        issue = f"Waste generation exceeds threshold by {dev:.1f}% ({latest_val:,.0f} vs {threshold_val:,.0f} kg/day)."
    elif rec_rate < target_rec:
        issue = f"Waste recycling rate ({rec_rate:.1f}%) is below the {target_rec:.0f}% target."
    else:
        issue = f"Waste generation ({latest_val:,.0f} vs {threshold_val:,.0f} kg/day) and recycling ({rec_rate:.1f}%) are on target."

    analysis = (
        f"{industry.name} generated {latest_val:,.1f} kg/day on {ra['latest_date']} vs baseline {threshold_val:,.1f} kg/day "
        f"(30-day average: {period_avg:,.1f} kg/day). Current recycling recovery is {rec_rate:.1f}% "
        f"(target: {target_rec:.0f}%), with {ra['non_recyclable_kg']:,.1f} kg non-recyclable waste in the period."
    )

    reasons = []
    if dev > 0:
        reasons.append("Process scrap, trimmings, or rework defects exceeding standard yield tolerances.")
        reasons.append("Single-use inbound packaging not returned or reused with suppliers.")
    if rec_rate < target_rec:
        reasons.append(
            f"Mixed shop-floor bins contaminating recyclables, keeping recovery at {rec_rate:.1f}% vs {target_rec:.0f}% target."
        )
    if not reasons:
        reasons.append("Waste segregation and yield control are operating within target bounds.")

    actions = [
        "Enforce colour-coded 3-bin source segregation (Recyclable, Organic, Non-Recyclable) at every work cell.",
        "Audit top defect/scrap batches to reduce raw material trim loss and rework.",
        "Partner with CPCB/SPCB-authorized recyclers for scrap metal, cardboard, and polymer recovery.",
        "Compost or divert organic waste ({:,.0f} kg/period) to biogas or vermicomposting.".format(ra["organic_kg"]),
    ]

    excess_daily_kg = max(0.0, period_avg - threshold_val)
    disposal_rate = kpis["waste_cost_inr"] / max(kpis["total_waste_kg"], 1.0)
    if readings_count >= 3 and excess_daily_kg > 0:
        recoverable_kg = round(excess_daily_kg * 30 * 0.60, 0)
        savings_inr = round(recoverable_kg * max(disposal_rate, 4.0), 0)
        impact = (
            f"Reducing scrap and improving sorting can cut ~{recoverable_kg:,.0f} kg/month of waste "
            f"(~₹{savings_inr:,.0f}/month in avoided disposal & material loss)."
        )
        res_str = f"{recoverable_kg:,.0f} kg/month"
    elif readings_count < 3:
        savings_inr = None
        res_str = ""
        impact = "Insufficient historical data (need >= 3 readings) to project waste savings."
    else:
        savings_inr = 0.0
        res_str = "On target"
        impact = "Waste generation is within threshold; increasing recyclable share can generate scrap recovery revenue."

    return {
        "resource_type": "waste",
        "issue_detected": issue,
        "ai_analysis": analysis,
        "possible_reasons": reasons,
        "recommended_actions": actions,
        "potential_impact": impact,
        "estimated_savings_inr": savings_inr,
        "estimated_resource_savings": res_str,
        "deviation_pct": dev,
        "source_mode": "rule_based",
    }


def generate_and_store_recommendations(industry):
    """Generate fresh recommendations for electricity, water, and waste, using LLM if configured else rule-based."""
    analytics = get_dashboard_analytics(industry, range_key="30d")
    results = []

    for rtype in ("electricity", "water", "waste"):
        ra = analytics["resource_analysis"][rtype]
        fallback = _rule_based_resource_recommendation(industry, rtype, analytics)

        if getattr(settings, "LLM_API_KEY", ""):
            system_prompt = (
                "You are Eco-Pilot AI, an industrial sustainability engineer for Indian SMEs. "
                "Analyze ONLY the verified metrics provided. Never invent numbers. "
                "Return valid JSON with keys: issue_detected (str), ai_analysis (str), "
                "possible_reasons (list of 3-4 str), recommended_actions (list of 3-4 str), "
                "potential_impact (str)."
            )
            user_prompt = (
                f"Industry: {industry.name} ({industry.category}, {industry.location})\n"
                f"Resource: {rtype}\n"
                f"Metrics JSON: {json.dumps(ra, default=str)}\n"
                f"Thresholds JSON: {json.dumps(analytics['thresholds'], default=str)}\n"
                f"Rule-based baseline savings estimate: {fallback['potential_impact']}"
            )
            llm_data, mode = _call_llm_api(system_prompt, user_prompt, expect_json=True)
            if llm_data and isinstance(llm_data, dict):
                fallback["issue_detected"] = llm_data.get("issue_detected", fallback["issue_detected"])[:250]
                fallback["ai_analysis"] = llm_data.get("ai_analysis", fallback["ai_analysis"])
                if isinstance(llm_data.get("possible_reasons"), list):
                    fallback["possible_reasons"] = llm_data["possible_reasons"][:5]
                if isinstance(llm_data.get("recommended_actions"), list):
                    fallback["recommended_actions"] = llm_data["recommended_actions"][:5]
                fallback["potential_impact"] = llm_data.get("potential_impact", fallback["potential_impact"])
                fallback["source_mode"] = mode

        rec_obj = AIRecommendation.objects.create(
            industry=industry,
            resource_type=rtype,
            issue_detected=fallback["issue_detected"],
            ai_analysis=fallback["ai_analysis"],
            possible_reasons=fallback["possible_reasons"],
            recommended_actions=fallback["recommended_actions"],
            potential_impact=fallback["potential_impact"],
            estimated_savings_inr=fallback["estimated_savings_inr"],
            estimated_resource_savings=fallback["estimated_resource_savings"],
            deviation_pct=fallback["deviation_pct"],
            source_mode=fallback["source_mode"],
        )
        results.append(rec_obj)

    return results


def get_latest_recommendations(industry):
    """Return latest stored recommendation per resource, generating them if absent."""
    recs = {}
    for rtype in ("electricity", "water", "waste"):
        rec = AIRecommendation.objects.filter(industry=industry, resource_type=rtype).first()
        if rec:
            recs[rtype] = rec

    if len(recs) < 3:
        generated = generate_and_store_recommendations(industry)
        for rec in generated:
            recs[rec.resource_type] = rec

    return [recs["electricity"], recs["water"], recs["waste"]]


def answer_sustainability_question(industry, user, question_text):
    """Answer user chat query grounded in the industry's actual stored DB metrics."""
    analytics = get_dashboard_analytics(industry, range_key="30d")
    kpis = analytics["kpis"]
    ra = analytics["resource_analysis"]
    score = analytics["score"]
    alerts = analytics["recent_alerts"]

    # Try LLM first if configured
    if getattr(settings, "LLM_API_KEY", ""):
        context_summary = {
            "industry": analytics["industry"],
            "kpis_30d": kpis,
            "score": {
                "overall": score["overall_score"],
                "electricity": score["electricity_score"],
                "water": score["water_score"],
                "waste": score["waste_score"],
            },
            "electricity_analysis": ra["electricity"],
            "water_analysis": ra["water"],
            "waste_analysis": ra["waste"],
            "active_alerts": alerts[:5],
        }
        system_prompt = (
            "You are Eco-Pilot AI Sustainability Advisor for Indian SMEs. "
            "Answer concisely and practically using ONLY the industry's actual stored metrics below. "
            "Use Indian units (kWh, Litres, kL, kg) and Indian Rupees (₹). "
            "If data is insufficient, say so clearly."
        )
        user_prompt = f"Stored Industry Context:\n{json.dumps(context_summary, default=str)}\n\nUser Question: {question_text}"
        llm_reply, mode = _call_llm_api(system_prompt, user_prompt, expect_json=False)
        if llm_reply:
            AIChatMessage.objects.create(
                industry=industry, user=user, role="user", message=question_text, source_mode=mode
            )
            assistant_msg = AIChatMessage.objects.create(
                industry=industry, user=user, role="assistant", message=llm_reply, source_mode=mode
            )
            return assistant_msg

    # Rule-based data-grounded Q&A fallback
    q = question_text.lower()
    elec = ra["electricity"]
    water = ra["water"]
    waste = ra["waste"]

    costs = {
        "Electricity": kpis["electricity_cost_inr"],
        "Water": kpis["water_cost_inr"],
        "Waste Disposal": kpis["waste_cost_inr"],
    }
    top_cost_name = max(costs, key=costs.get)
    top_cost_val = costs[top_cost_name]
    total_cost = max(kpis["estimated_total_cost_inr"], 1.0)

    if any(w in q for w in ["electric", "power", "kwh", "energy", "bill"]):
        answer = (
            f"Electricity Analysis for {industry.name} (Last 30 Days):\n"
            f"• Latest reading ({elec['latest_date']}): {elec['latest_daily_kwh']:,.1f} kWh/day vs expected baseline of "
            f"{elec['threshold_daily_kwh']:,.1f} kWh/day ({elec['latest_deviation_pct']:+.1f}%).\n"
            f"• 30-day total: {kpis['total_electricity_kwh']:,.1f} kWh costing ₹{kpis['electricity_cost_inr']:,.0f} "
            f"(avg ₹{elec['avg_cost_per_kwh']:.2f}/kWh).\n"
            f"• Previous vs current daily average: {elec['previous_avg_daily_kwh']:,.1f} → {elec['period_avg_daily_kwh']:,.1f} kWh/day.\n"
            f"• Primary drivers: Continuous motor/compressor base-load, idle machine runtime across {elec['total_operating_hours']:,.0f} logged operating hours, and deferred maintenance.\n"
            f"• Priority actions: Run an energy audit, schedule automated idle shutdowns, and inspect power factor & HVAC/compressor leaks."
        )
    elif any(w in q for w in ["water", "litre", "kl", "borewell", "tanker"]):
        sources_str = ", ".join(f"{k}: {v:,.0f} L" for k, v in water["source_distribution"].items()) or "No source breakdown"
        answer = (
            f"Water Analysis for {industry.name} (Last 30 Days):\n"
            f"• Latest reading ({water['latest_date']}): {water['latest_daily_litres']:,.0f} L/day vs baseline of "
            f"{water['threshold_daily_litres']:,.0f} L/day ({water['latest_deviation_pct']:+.1f}%).\n"
            f"• 30-day total: {kpis['total_water_litres']:,.0f} L ({kpis['total_water_kl']:,.1f} kL) costing ₹{kpis['water_cost_inr']:,.0f}.\n"
            f"• Source mix: {sources_str}.\n"
            f"• Reduction steps: Fix pipe/valve leaks, install sub-meters on washing/cooling zones, and expand treated ETP/greywater recirculation to replace tanker/borewell intake."
        )
    elif any(w in q for w in ["waste", "recycl", "scrap", "organic", "garbage"]):
        answer = (
            f"Waste & Recycling Analysis for {industry.name} (Last 30 Days):\n"
            f"• Latest reading ({waste['latest_date']}): {waste['latest_daily_kg']:,.1f} kg/day vs baseline of "
            f"{waste['threshold_daily_kg']:,.1f} kg/day ({waste['latest_deviation_pct']:+.1f}%).\n"
            f"• 30-day total: {kpis['total_waste_kg']:,.1f} kg ({kpis['total_waste_tonnes']:.2f} tonnes) — "
            f"Recyclable: {waste['recyclable_kg']:,.1f} kg, Non-recyclable: {waste['non_recyclable_kg']:,.1f} kg, Organic: {waste['organic_kg']:,.1f} kg.\n"
            f"• Current recycling rate: {waste['recycling_rate_pct']:.1f}% against a {waste['target_recycling_pct']:.0f}% target.\n"
            f"• Actions: Implement strict 3-stream segregation at production cells, return supplier packaging, and route organic waste to composting/biogas."
        )
    elif any(w in q for w in ["cost", "expensive", "money", "rupee", "₹", "spend", "saving"]):
        answer = (
            f"Operational Resource Cost Breakdown for {industry.name} (Last 30 Days):\n"
            f"• Total Estimated Resource Cost: ₹{kpis['estimated_total_cost_inr']:,.0f}.\n"
            f"• Highest cost driver: {top_cost_name} at ₹{top_cost_val:,.0f} ({(top_cost_val / total_cost) * 100:.1f}% of total resource spend).\n"
            f"• Breakdown: Electricity ₹{kpis['electricity_cost_inr']:,.0f} | Water ₹{kpis['water_cost_inr']:,.0f} | Waste Disposal ₹{kpis['waste_cost_inr']:,.0f}.\n"
            f"• Focusing first on {top_cost_name.lower()} deviations yields the fastest monthly ₹ cost reduction."
        )
    else:
        # Comprehensive overview / major problems / priority actions
        deviations = [
            ("Electricity", elec["latest_deviation_pct"], f"{elec['latest_daily_kwh']:,.0f} vs {elec['threshold_daily_kwh']:,.0f} kWh/day"),
            ("Water", water["latest_deviation_pct"], f"{water['latest_daily_litres']:,.0f} vs {water['threshold_daily_litres']:,.0f} L/day"),
            ("Waste", waste["latest_deviation_pct"], f"{waste['latest_daily_kg']:,.0f} vs {waste['threshold_daily_kg']:,.0f} kg/day"),
        ]
        deviations.sort(key=lambda x: x[1], reverse=True)
        top_issue = deviations[0]
        answer = (
            f"Sustainability Executive Summary for {industry.name}:\n"
            f"• Overall Sustainability Score: {score['overall_score']}/100 ({score['rating']}) — "
            f"Electricity {score['electricity_score']}/100, Water {score['water_score']}/100, Waste {score['waste_score']}/100.\n"
            f"• Highest deviation: {top_issue[0]} ({top_issue[1]:+.1f}% vs baseline: {top_issue[2]}).\n"
            f"• Active alerts: {kpis['active_alerts_count']} ({kpis['critical_alerts_count']} critical, {kpis['warning_alerts_count']} warning).\n"
            f"• Highest operational cost: {top_cost_name} (₹{top_cost_val:,.0f} over 30 days).\n"
            f"• Priority Plan: (1) Address {top_issue[0].lower()} excess immediately via equipment/leak audit, "
            f"(2) Target {top_cost_name.lower()} efficiency for maximum ₹ savings, and (3) Lift waste recycling from {waste['recycling_rate_pct']:.1f}% to {waste['target_recycling_pct']:.0f}%."
        )

    AIChatMessage.objects.create(
        industry=industry, user=user, role="user", message=question_text, source_mode="rule_based"
    )
    assistant_msg = AIChatMessage.objects.create(
        industry=industry, user=user, role="assistant", message=answer, source_mode="rule_based"
    )
    return assistant_msg
