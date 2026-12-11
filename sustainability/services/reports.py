"""Daily, Weekly, Monthly reporting & PDF export using ReportLab."""

from io import BytesIO
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from ..models import Alert
from .ai_advisor import get_latest_recommendations
from .analyzer import get_dashboard_analytics

PERIOD_TO_RANGE = {
    "daily": "today",
    "weekly": "7d",
    "monthly": "30d",
}


def build_report_data(industry, period="monthly"):
    range_key = PERIOD_TO_RANGE.get(period, "30d")
    analytics = get_dashboard_analytics(industry, range_key=range_key)
    alerts = list(
        Alert.objects.filter(industry=industry).order_by("-updated_at")[:15]
    )
    recommendations = get_latest_recommendations(industry)
    return {
        "period": period,
        "generated_at": timezone.localtime().strftime("%d %b %Y, %I:%M %p IST"),
        "analytics": analytics,
        "alerts": [
            {
                "resource": a.resource_type.capitalize(),
                "severity": a.severity.upper(),
                "status": a.status.capitalize(),
                "actual": f"{a.actual_consumption:,.1f} {a.unit}",
                "expected": f"{a.expected_consumption:,.1f} {a.unit}",
                "deviation": f"{a.deviation_pct:+.1f}%",
                "date": a.reading_date.isoformat() if a.reading_date else "-",
            }
            for a in alerts
        ],
        "recommendations": [
            {
                "resource": r.resource_type.capitalize(),
                "issue": r.issue_detected,
                "impact": r.potential_impact,
                "actions": r.recommended_actions,
                "mode": r.source_mode,
            }
            for r in recommendations
        ],
    }


def generate_pdf_report(industry, period="monthly"):
    """Generate a clean enterprise PDF sustainability report and return bytes."""
    report = build_report_data(industry, period=period)
    analytics = report["analytics"]
    kpis = analytics["kpis"]
    score = analytics["score"]
    ra = analytics["resource_analysis"]

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Eco-Pilot AI {period.capitalize()} Report - {industry.name}",
    )

    styles = getSampleStyleSheet()
    forest = colors.HexColor("#14532D")
    emerald = colors.HexColor("#15803D")
    soft_green = colors.HexColor("#ECFDF5")
    border_grey = colors.HexColor("#D1D5DB")
    slate = colors.HexColor("#1F2937")

    title_style = ParagraphStyle(
        "EcoTitle",
        parent=styles["Heading1"],
        fontSize=17,
        textColor=forest,
        spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "EcoH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=forest,
        spaceBefore=10,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "EcoBody",
        parent=styles["Normal"],
        fontSize=9,
        textColor=slate,
        leading=13,
    )
    disclaimer_style = ParagraphStyle(
        "EcoDisclaimer",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#92400E"),
        backColor=colors.HexColor("#FEF3C7"),
        borderPadding=6,
    )

    elements = []
    elements.append(
        Paragraph(
            f"Eco-Pilot AI — {period.capitalize()} Sustainability Intelligence Report",
            title_style,
        )
    )
    elements.append(
        Paragraph(
            f"<b>Industry:</b> {industry.name} ({industry.category}) &nbsp;|&nbsp; "
            f"<b>Location:</b> {industry.location}<br/>"
            f"<b>Reporting Window:</b> {analytics['filter']['start_date']} to {analytics['filter']['end_date']} "
            f"&nbsp;|&nbsp; <b>Generated:</b> {report['generated_at']}",
            body_style,
        )
    )
    elements.append(Spacer(1, 6))

    if industry.is_simulated:
        elements.append(
            Paragraph(
                "<b>SIMULATED DEMONSTRATION DATA NOTICE:</b> This report is generated from simulated Indian SME demonstration records for academic and evaluation purposes, not verified real-world company data.",
                disclaimer_style,
            )
        )
        elements.append(Spacer(1, 8))

    # KPI Summary Table
    elements.append(Paragraph("1. Executive Resource & Cost Summary", h2_style))
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "Electricity Consumption",
            f"{kpis['total_electricity_kwh']:,.1f} kWh",
            "Electricity Cost",
            f"INR {kpis['electricity_cost_inr']:,.0f}",
        ],
        [
            "Water Consumption",
            f"{kpis['total_water_litres']:,.0f} L ({kpis['total_water_kl']:,.2f} kL)",
            "Water Cost",
            f"INR {kpis['water_cost_inr']:,.0f}",
        ],
        [
            "Waste Generated",
            f"{kpis['total_waste_kg']:,.1f} kg ({kpis['total_waste_tonnes']:.3f} t)",
            "Waste Disposal Est.",
            f"INR {kpis['waste_cost_inr']:,.0f}",
        ],
        [
            "Overall Sustainability Score",
            f"{score['overall_score']}/100 ({score['rating']})",
            "Total Resource Cost",
            f"INR {kpis['estimated_total_cost_inr']:,.0f}",
        ],
    ]
    kpi_table = Table(kpi_rows, colWidths=[45 * mm, 44 * mm, 45 * mm, 44 * mm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), forest),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, soft_green]),
                ("GRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(kpi_table)

    # Resource Threshold Comparison
    elements.append(Paragraph("2. Resource Efficiency & Threshold Deviations", h2_style))
    res_rows = [
        ["Resource", "Avg Daily Usage", "Configured Threshold", "Latest Deviation", "Sub-Score"],
        [
            "Electricity",
            f"{ra['electricity']['period_avg_daily_kwh']:,.1f} kWh/day",
            f"{ra['electricity']['threshold_daily_kwh']:,.1f} kWh/day",
            f"{ra['electricity']['latest_deviation_pct']:+.1f}%",
            f"{score['electricity_score']}/100",
        ],
        [
            "Water",
            f"{ra['water']['period_avg_daily_litres']:,.0f} L/day",
            f"{ra['water']['threshold_daily_litres']:,.0f} L/day",
            f"{ra['water']['latest_deviation_pct']:+.1f}%",
            f"{score['water_score']}/100",
        ],
        [
            "Waste",
            f"{ra['waste']['period_avg_daily_kg']:,.1f} kg/day",
            f"{ra['waste']['threshold_daily_kg']:,.1f} kg/day",
            f"{ra['waste']['latest_deviation_pct']:+.1f}% (Recycl: {ra['waste']['recycling_rate_pct']}%)",
            f"{score['waste_score']}/100",
        ],
    ]
    res_table = Table(res_rows, colWidths=[26 * mm, 38 * mm, 38 * mm, 48 * mm, 28 * mm])
    res_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), emerald),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(res_table)

    # Alerts
    elements.append(Paragraph("3. Recent Threshold Alerts", h2_style))
    if report["alerts"]:
        alert_rows = [["Resource", "Severity", "Status", "Actual vs Expected", "Deviation", "Date"]]
        for a in report["alerts"][:8]:
            alert_rows.append(
                [
                    a["resource"],
                    a["severity"],
                    a["status"],
                    f"{a['actual']} / {a['expected']}",
                    a["deviation"],
                    a["date"],
                ]
            )
        alert_table = Table(alert_rows, colWidths=[24 * mm, 22 * mm, 24 * mm, 58 * mm, 24 * mm, 26 * mm])
        alert_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), forest),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, border_grey),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(alert_table)
    else:
        elements.append(Paragraph("No threshold alerts recorded for this industry.", body_style))

    # AI Recommendations
    elements.append(Paragraph("4. AI Sustainability Recommendations", h2_style))
    for rec in report["recommendations"]:
        actions_html = "<br/>".join(f"&nbsp;&nbsp;• {act}" for act in rec["actions"][:3])
        elements.append(
            Paragraph(
                f"<b>{rec['resource']}:</b> {rec['issue']}<br/>"
                f"<i>Potential Impact:</i> {rec['impact']}<br/>"
                f"{actions_html}",
                body_style,
            )
        )
        elements.append(Spacer(1, 5))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
