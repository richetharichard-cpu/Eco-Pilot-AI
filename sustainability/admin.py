from django.contrib import admin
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

admin.site.register(Industry)
admin.site.register(UserProfile)
admin.site.register(ResourceThreshold)
admin.site.register(ElectricityReading)
admin.site.register(WaterReading)
admin.site.register(WasteReading)
admin.site.register(Alert)
admin.site.register(AIRecommendation)
admin.site.register(AIChatMessage)
