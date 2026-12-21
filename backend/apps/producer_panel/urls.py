from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BatteryReadingViewSet,
    BatteryViewSet,
    ConsumerDemandViewSet,
    PowerDistributionViewSet,
    ProducerAlertViewSet,
    ProducerViewSet,
    SolarPanelViewSet,
    SolarReadingViewSet,
)

router = DefaultRouter()

router.register("producers", ProducerViewSet, basename="producers")
router.register("solar-panels", SolarPanelViewSet, basename="solar-panels")
router.register("solar-readings", SolarReadingViewSet, basename="solar-readings")
router.register("batteries", BatteryViewSet, basename="batteries")
router.register("battery-readings", BatteryReadingViewSet, basename="battery-readings")
router.register("consumer-demand", ConsumerDemandViewSet, basename="consumer-demand")
router.register("power-distribution", PowerDistributionViewSet, basename="power-distribution")
router.register("alerts", ProducerAlertViewSet, basename="producer-alerts")

urlpatterns = [
    path("", include(router.urls)),
]
