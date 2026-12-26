from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BatteryReadingViewSet,
    BatteryViewSet,
    IndustryConsumerDeviceViewSet,
    IndustryConsumerViewSet,
    IndustryDeviceCommandViewSet,
    ProducerViewSet,
)

router = DefaultRouter()

router.register("producers", ProducerViewSet, basename="producers")
router.register("batteries", BatteryViewSet, basename="batteries")
router.register("battery-readings", BatteryReadingViewSet, basename="battery-readings")
router.register("consumers", IndustryConsumerViewSet, basename="industry-consumers")
router.register("devices", IndustryConsumerDeviceViewSet, basename="industry-devices")
router.register("device-commands", IndustryDeviceCommandViewSet, basename="industry-device-commands")

urlpatterns = [
    path("", include(router.urls)),
]
