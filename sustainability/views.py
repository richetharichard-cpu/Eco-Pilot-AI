"""Django template views covering all 9 Eco-Pilot AI pages."""

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import redirect, render

from .models import (
    INDUSTRY_CATEGORY_CHOICES,
    Industry,
    ResourceThreshold,
    UserProfile,
)


def landing_view(request):
    """Page 1: Public Landing Page."""
    industries = Industry.objects.filter(is_simulated=True)[:5]
    return render(
        request,
        "sustainability/landing.html",
        {"demo_industries": industries},
    )


def login_view(request):
    """Page 2a: User Login + Quick Demo Sign-in."""
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        if request.POST.get("demo_login") == "1":
            demo_user = User.objects.filter(username="demo_bengaluru").first()
            if demo_user:
                login(request, demo_user)
                messages.success(request, "Signed in to Eco-Pilot AI Demonstration Workspace.")
                return redirect("dashboard")

        email_or_username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""

        user_obj = User.objects.filter(email__iexact=email_or_username).first()
        auth_username = user_obj.username if user_obj else email_or_username
        user = authenticate(request, username=auth_username, password=password)

        if user is not None:
            login(request, user)
            return redirect(request.GET.get("next") or "dashboard")
        messages.error(request, "Invalid email/username or password. Please check your credentials.")

    return render(request, "sustainability/login.html")


def register_view(request):
    """Page 2b: Industry & User Registration."""
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        industry_name = (request.POST.get("industry_name") or "").strip()
        category = (request.POST.get("category") or "Manufacturing").strip()
        location = (request.POST.get("location") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        confirm_password = request.POST.get("confirm_password") or ""
        full_name = (request.POST.get("full_name") or "").strip()

        errors = []
        if not industry_name or not location or not email or not password:
            errors.append("All required fields must be filled.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if User.objects.filter(username=email).exists() or User.objects.filter(email=email).exists():
            errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            parts = [p.strip() for p in location.split(",")]
            city = parts[0] if parts else location
            state = parts[1] if len(parts) > 1 else ""

            user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                first_name=full_name.split(" ")[0] if full_name else industry_name.split(" ")[0],
                last_name=" ".join(full_name.split(" ")[1:]) if " " in full_name else "",
            )
            industry = Industry.objects.create(
                name=industry_name,
                category=category,
                location=location,
                city=city,
                state=state,
                is_simulated=False,
                owner=user,
            )
            ResourceThreshold.objects.create(industry=industry)
            UserProfile.objects.create(
                user=user,
                industry=industry,
                role="admin",
                designation="Industry Administrator",
            )
            login(request, user)
            request.session["selected_industry_id"] = industry.id
            messages.success(
                request,
                f"Registered {industry.name}. Configure your daily thresholds or start logging resource data.",
            )
            return redirect("dashboard")

    return render(
        request,
        "sustainability/register.html",
        {"categories": INDUSTRY_CATEGORY_CHOICES},
    )


def logout_view(request):
    logout(request)
    return redirect("landing")


@login_required
def switch_industry_view(request, industry_id):
    industry = Industry.objects.filter(id=industry_id).first()
    if industry:
        request.session["selected_industry_id"] = industry.id
    next_url = request.GET.get("next") or request.META.get("HTTP_REFERER") or "/dashboard/"
    return redirect(next_url)


@login_required
def dashboard_view(request):
    """Page 3: Main Sustainability Overview Dashboard."""
    return render(request, "sustainability/dashboard.html", {"active_nav": "overview"})


@login_required
def data_entry_view(request):
    """Page 4: Resource Data Collection (Manual Entry + Edit/Delete)."""
    return render(request, "sustainability/data_entry.html", {"active_nav": "data_entry"})


@login_required
def analysis_view(request):
    """Page 5: Resource Monitoring & Analysis."""
    return render(request, "sustainability/analysis.html", {"active_nav": "monitoring"})


@login_required
def alerts_view(request):
    """Page 6: Alert Management."""
    return render(request, "sustainability/alerts.html", {"active_nav": "alerts"})


@login_required
def advisor_view(request):
    """Page 7: AI Sustainability Advisor & Chat."""
    return render(request, "sustainability/advisor.html", {"active_nav": "advisor"})


@login_required
def reports_view(request):
    """Page 8: Reports & PDF/CSV Downloads."""
    return render(request, "sustainability/reports.html", {"active_nav": "reports"})


@login_required
def settings_view(request):
    """Page 9: Industry Info, Thresholds, User Profile & Data Management."""
    return render(
        request,
        "sustainability/settings.html",
        {"active_nav": "settings", "categories": INDUSTRY_CATEGORY_CHOICES},
    )
