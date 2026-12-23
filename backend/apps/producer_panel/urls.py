from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BatteryReadingViewSet,
    BatteryViewSet,
    IndustryConsumerDeviceViewSet,
    IndustryDeviceCommandViewSet,
    ProducerViewSet,
)

router = DefaultRouter()

router.register("producers", ProducerViewSet, basename="producers")
router.register("batteries", BatteryViewSet, basename="batteries")
router.register("battery-readings", BatteryReadingViewSet, basename="battery-readings")
router.register("devices", IndustryConsumerDeviceViewSet, basename="industry-devices")
router.register("device-commands", IndustryDeviceCommandViewSet, basename="industry-device-commands")

urlpatterns = [
    path("", include(router.urls)),
]
