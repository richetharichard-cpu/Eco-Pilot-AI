"""Template context processor for sidebar state, industries list, and active alerts badge."""

from .models import Alert, Industry


def global_sidebar_context(request):
    if not request.user.is_authenticated:
        return {}

    industries = list(Industry.objects.all())
    profile = getattr(request.user, "profile", None)
    default_industry = profile.industry if (profile and profile.industry) else (industries[0] if industries else None)

    selected_id = request.GET.get("industry") or request.session.get("selected_industry_id")
    selected_industry = default_industry
    if selected_id:
        match = next((ind for ind in industries if str(ind.id) == str(selected_id)), None)
        if match:
            selected_industry = match
            request.session["selected_industry_id"] = match.id

    active_alerts_count = 0
    if selected_industry:
        active_alerts_count = Alert.objects.filter(
            industry=selected_industry, status__in=["active", "acknowledged"]
        ).count()

    return {
        "all_industries": industries,
        "selected_industry": selected_industry,
        "active_alerts_count": active_alerts_count,
    }
