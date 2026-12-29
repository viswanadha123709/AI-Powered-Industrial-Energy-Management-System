
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    DeviceViewSet,
    DeviceChannelViewSet,
    ApplianceViewSet,
    SensorReadingViewSet,
    ChannelLiveStateViewSet,
    DeviceLiveStateViewSet,
    ApplianceThresholdViewSet,
    FaultEventViewSet,
    AlertViewSet,
    DeviceCommandViewSet,
    DailyEnergySummaryViewSet,
    MonthlyEnergySummaryViewSet,
    receive_sensor_data,
    get_device_commands,
    acknowledge_device_command,
)

router = DefaultRouter()

router.register("devices", DeviceViewSet, basename="devices")
router.register("channels", DeviceChannelViewSet, basename="channels")
router.register("appliances", ApplianceViewSet, basename="appliances")
router.register("readings", SensorReadingViewSet, basename="readings")
router.register("live-state", ChannelLiveStateViewSet, basename="live-state")
router.register("device-live-state", DeviceLiveStateViewSet, basename="device-live-state")
router.register("thresholds", ApplianceThresholdViewSet, basename="thresholds")
router.register("faults", FaultEventViewSet, basename="faults")
router.register("alerts", AlertViewSet, basename="alerts")
router.register("commands", DeviceCommandViewSet, basename="commands")
router.register("daily-energy", DailyEnergySummaryViewSet, basename="daily-energy")
router.register("monthly-energy", MonthlyEnergySummaryViewSet, basename="monthly-energy")

urlpatterns = [
    path("", include(router.urls)),

    path("hardware/readings/", receive_sensor_data, name="receive-sensor-data"),
    path("hardware/commands/", get_device_commands, name="get-device-commands"),
    path("hardware/acknowledge/", acknowledge_device_command, name="acknowledge-device-command"),
]
