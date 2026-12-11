"""REST API views implementing Stages 1-6 of Eco-Pilot AI."""

import csv
from io import StringIO
from django.core.management import call_command
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    AIChatMessage,
    Alert,
    ElectricityReading,
    Industry,
    ResourceThreshold,
    UserProfile,
    WasteReading,
    WaterReading,
)
from .serializers import (
    AIChatMessageSerializer,
    AIRecommendationSerializer,
    AlertSerializer,
    ElectricityReadingSerializer,
    IndustrySerializer,
    ResourceThresholdSerializer,
    UserProfileSerializer,
    WasteReadingSerializer,
    WaterReadingSerializer,
)
from .services.ai_advisor import (
    answer_sustainability_question,
    generate_and_store_recommendations,
    get_latest_recommendations,
)
from .services.alerts import (
    evaluate_latest_readings_for_industry,
    evaluate_reading_and_trigger_alert,
)
from .services.analyzer import get_dashboard_analytics
from .services.reports import build_report_data, generate_pdf_report


def _resolve_industry(request, industry_id=None):
    iid = (
        industry_id
        or request.GET.get("industry_id")
        or (request.data.get("industry") if hasattr(request, "data") and isinstance(request.data, dict) else None)
        or request.session.get("selected_industry_id")
    )
    if iid:
        ind = Industry.objects.filter(id=iid).first()
        if ind:
            request.session["selected_industry_id"] = ind.id
            return ind
    profile = getattr(request.user, "profile", None)
    if profile and profile.industry:
        return profile.industry
    return Industry.objects.first()


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_analytics_api(request):
    industry = _resolve_industry(request)
    if not industry:
        return Response({"detail": "No industry configured."}, status=status.HTTP_404_NOT_FOUND)
    range_key = request.GET.get("range", "30d")
    start_str = request.GET.get("start_date")
    end_str = request.GET.get("end_date")
    data = get_dashboard_analytics(industry, range_key=range_key, start_str=start_str, end_str=end_str)
    return Response(data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def electricity_list_create_api(request):
    if request.method == "GET":
        industry = _resolve_industry(request)
        qs = ElectricityReading.objects.filter(industry=industry).order_by("-reporting_date", "-id")[:100]
        return Response(ElectricityReadingSerializer(qs, many=True).data)

    data = request.data.copy()
    if not data.get("industry"):
        ind = _resolve_industry(request)
        if ind:
            data["industry"] = ind.id
    serializer = ElectricityReadingSerializer(data=data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    reading = serializer.save(created_by=request.user, is_simulated=False)
    severity, alert = evaluate_reading_and_trigger_alert("electricity", reading)
    return Response(
        {
            "reading": ElectricityReadingSerializer(reading).data,
            "alert_severity": severity,
            "alert": AlertSerializer(alert).data if alert else None,
            "message": "Electricity reading transmitted, stored, and analyzed successfully.",
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def electricity_detail_api(request, pk):
    reading = get_object_or_404(ElectricityReading, pk=pk)
    if request.method == "DELETE":
        reading.delete()
        return Response({"message": "Electricity reading deleted."})

    serializer = ElectricityReadingSerializer(reading, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    updated = serializer.save()
    severity, alert = evaluate_reading_and_trigger_alert("electricity", updated)
    return Response(
        {
            "reading": ElectricityReadingSerializer(updated).data,
            "alert_severity": severity,
            "alert": AlertSerializer(alert).data if alert else None,
            "message": "Electricity reading updated and re-evaluated.",
        }
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def water_list_create_api(request):
    if request.method == "GET":
        industry = _resolve_industry(request)
        qs = WaterReading.objects.filter(industry=industry).order_by("-reporting_date", "-id")[:100]
        return Response(WaterReadingSerializer(qs, many=True).data)

    data = request.data.copy()
    if not data.get("industry"):
        ind = _resolve_industry(request)
        if ind:
            data["industry"] = ind.id
    serializer = WaterReadingSerializer(data=data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    reading = serializer.save(created_by=request.user, is_simulated=False)
    severity, alert = evaluate_reading_and_trigger_alert("water", reading)
    return Response(
        {
            "reading": WaterReadingSerializer(reading).data,
            "alert_severity": severity,
            "alert": AlertSerializer(alert).data if alert else None,
            "message": "Water reading transmitted, stored, and analyzed successfully.",
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def water_detail_api(request, pk):
    reading = get_object_or_404(WaterReading, pk=pk)
    if request.method == "DELETE":
        reading.delete()
        return Response({"message": "Water reading deleted."})

    serializer = WaterReadingSerializer(reading, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    updated = serializer.save()
    severity, alert = evaluate_reading_and_trigger_alert("water", updated)
    return Response(
        {
            "reading": WaterReadingSerializer(updated).data,
            "alert_severity": severity,
            "alert": AlertSerializer(alert).data if alert else None,
            "message": "Water reading updated and re-evaluated.",
        }
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def waste_list_create_api(request):
    if request.method == "GET":
        industry = _resolve_industry(request)
        qs = WasteReading.objects.filter(industry=industry).order_by("-reporting_date", "-id")[:100]
        return Response(WasteReadingSerializer(qs, many=True).data)

    data = request.data.copy()
    if not data.get("industry"):
        ind = _resolve_industry(request)
        if ind:
            data["industry"] = ind.id
    serializer = WasteReadingSerializer(data=data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    reading = serializer.save(created_by=request.user, is_simulated=False)
    severity, alert = evaluate_reading_and_trigger_alert("waste", reading)
    return Response(
        {
            "reading": WasteReadingSerializer(reading).data,
            "alert_severity": severity,
            "alert": AlertSerializer(alert).data if alert else None,
            "message": "Waste reading transmitted, stored, and analyzed successfully.",
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def waste_detail_api(request, pk):
    reading = get_object_or_404(WasteReading, pk=pk)
    if request.method == "DELETE":
        reading.delete()
        return Response({"message": "Waste reading deleted."})

    serializer = WasteReadingSerializer(reading, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    updated = serializer.save()
    severity, alert = evaluate_reading_and_trigger_alert("waste", updated)
    return Response(
        {
            "reading": WasteReadingSerializer(updated).data,
            "alert_severity": severity,
            "alert": AlertSerializer(alert).data if alert else None,
            "message": "Waste reading updated and re-evaluated.",
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def alerts_list_api(request):
    industry = _resolve_industry(request)
    qs = Alert.objects.filter(industry=industry)
    status_filter = request.GET.get("status")
    severity_filter = request.GET.get("severity")
    if status_filter and status_filter != "all":
        qs = qs.filter(status=status_filter)
    if severity_filter and severity_filter != "all":
        qs = qs.filter(severity=severity_filter)
    return Response(AlertSerializer(qs.order_by("-updated_at"), many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def alert_acknowledge_api(request, pk):
    alert = get_object_or_404(Alert, pk=pk)
    if alert.status == "resolved":
        return Response({"detail": "Alert is already resolved."}, status=status.HTTP_400_BAD_REQUEST)
    alert.status = "acknowledged"
    alert.acknowledged_at = timezone.now()
    alert.acknowledged_by = request.user
    alert.save()
    return Response({"alert": AlertSerializer(alert).data, "message": "Alert acknowledged."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def alert_resolve_api(request, pk):
    alert = get_object_or_404(Alert, pk=pk)
    alert.status = "resolved"
    if not alert.acknowledged_at:
        alert.acknowledged_at = timezone.now()
        alert.acknowledged_by = request.user
    alert.resolved_at = timezone.now()
    alert.resolved_by = request.user
    alert.save()
    return Response({"alert": AlertSerializer(alert).data, "message": "Alert marked as resolved."})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def advisor_recommendations_api(request):
    industry = _resolve_industry(request)
    if request.method == "POST":
        recs = generate_and_store_recommendations(industry)
    else:
        recs = get_latest_recommendations(industry)
    return Response(AIRecommendationSerializer(recs, many=True).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def advisor_chat_api(request):
    industry = _resolve_industry(request)
    if request.method == "GET":
        msgs = AIChatMessage.objects.filter(industry=industry).order_by("created_at")[:50]
        return Response(AIChatMessageSerializer(msgs, many=True).data)

    question = (request.data.get("message") or "").strip()
    if not question:
        return Response({"detail": "Question message cannot be empty."}, status=status.HTTP_400_BAD_REQUEST)

    reply = answer_sustainability_question(industry, request.user, question)
    return Response(AIChatMessageSerializer(reply).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def reports_preview_api(request):
    industry = _resolve_industry(request)
    period = request.GET.get("period", "monthly")
    if period not in ("daily", "weekly", "monthly"):
        period = "monthly"
    return Response(build_report_data(industry, period=period))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def reports_pdf_api(request):
    industry = _resolve_industry(request)
    period = request.GET.get("period", "monthly")
    if period not in ("daily", "weekly", "monthly"):
        period = "monthly"
    pdf_bytes = generate_pdf_report(industry, period=period)
    filename = f"ecopilot_{period}_report_{industry.id}.pdf"
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def reports_csv_api(request):
    industry = _resolve_industry(request)
    period = request.GET.get("period", "monthly")
    report = build_report_data(industry, period=period)
    daily = report["analytics"]["charts"]["daily"]

    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Industry",
            "Date",
            "Electricity (kWh)",
            "Electricity Cost (INR)",
            "Water (Litres)",
            "Water Cost (INR)",
            "Total Waste (kg)",
            "Recyclable Waste (kg)",
            "Non-Recyclable Waste (kg)",
            "Organic Waste (kg)",
        ]
    )
    for idx, dt in enumerate(daily["labels"]):
        writer.writerow(
            [
                industry.name,
                dt,
                daily["electricity_kwh"][idx],
                daily["electricity_cost_inr"][idx],
                daily["water_litres"][idx],
                daily["water_cost_inr"][idx],
                daily["waste_total_kg"][idx],
                daily["waste_recyclable_kg"][idx],
                daily["waste_non_recyclable_kg"][idx],
                daily["waste_organic_kg"][idx],
            ]
        )

    response = HttpResponse(buf.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="ecopilot_{period}_data_{industry.id}.csv"'
    return response


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def settings_industry_api(request):
    industry = _resolve_industry(request)
    threshold, _ = ResourceThreshold.objects.get_or_create(industry=industry)

    if request.method == "GET":
        return Response(
            {
                "industry": IndustrySerializer(industry).data,
                "thresholds": ResourceThresholdSerializer(threshold).data,
            }
        )

    ind_data = request.data.get("industry", {})
    thresh_data = request.data.get("thresholds", {})

    if ind_data:
        ind_ser = IndustrySerializer(industry, data=ind_data, partial=True)
        if not ind_ser.is_valid():
            return Response(ind_ser.errors, status=status.HTTP_400_BAD_REQUEST)
        ind_ser.save()

    if thresh_data:
        th_ser = ResourceThresholdSerializer(threshold, data=thresh_data, partial=True)
        if not th_ser.is_valid():
            return Response(th_ser.errors, status=status.HTTP_400_BAD_REQUEST)
        th_ser.save()
        evaluate_latest_readings_for_industry(industry)

    return Response(
        {
            "industry": IndustrySerializer(industry).data,
            "thresholds": ResourceThresholdSerializer(threshold).data,
            "message": "Industry configuration & alert thresholds updated.",
        }
    )


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def settings_profile_api(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "GET":
        return Response(UserProfileSerializer(profile).data)

    ser = UserProfileSerializer(profile, data=request.data, partial=True)
    if not ser.is_valid():
        return Response(ser.errors, status=status.HTTP_400_BAD_REQUEST)

    user_data = request.data
    if "email" in user_data:
        request.user.email = user_data["email"]
    if "first_name" in user_data:
        request.user.first_name = user_data["first_name"]
    if "last_name" in user_data:
        request.user.last_name = user_data["last_name"]
    request.user.save()

    for attr in ("role", "designation", "phone", "email_alerts_enabled"):
        if attr in user_data:
            setattr(profile, attr, user_data[attr])
    profile.save()

    return Response(
        {"profile": UserProfileSerializer(profile).data, "message": "User profile saved."}
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def settings_data_management_api(request):
    action = request.data.get("action")
    industry = _resolve_industry(request)

    if action == "reload_demo":
        call_command("seed_demo_data", reset=True)
        return Response({"message": "Simulated Indian SME demonstration dataset reloaded (30+ days)."})

    if action == "clear_custom_entries":
        e_del = ElectricityReading.objects.filter(industry=industry, is_simulated=False).delete()[0]
        w_del = WaterReading.objects.filter(industry=industry, is_simulated=False).delete()[0]
        ws_del = WasteReading.objects.filter(industry=industry, is_simulated=False).delete()[0]
        return Response(
            {
                "message": f"Cleared non-simulated entries ({e_del} electricity, {w_del} water, {ws_del} waste)."
            }
        )

    return Response({"detail": "Unsupported action."}, status=status.HTTP_400_BAD_REQUEST)
