from rest_framework.exceptions import PermissionDenied

from ..models import Battery, BatteryReading
from ..serializers import BatteryReadingSerializer, BatterySerializer
from ..services import record_latest_battery_reading
from .base import ProducerBaseViewSet


class BatteryViewSet(ProducerBaseViewSet):
    serializer_class = BatterySerializer

    def get_queryset(self):
        return Battery.objects.filter(
            producer=self.get_producer(),
        ).prefetch_related("readings")

    def perform_create(self, serializer):
        serializer.save(producer=self.get_producer())

    def perform_update(self, serializer):
        serializer.save(producer=self.get_producer())


class BatteryReadingViewSet(ProducerBaseViewSet):
    serializer_class = BatteryReadingSerializer

    def get_queryset(self):
        return BatteryReading.objects.filter(
            battery__producer=self.get_producer(),
        ).select_related("battery")

    def _validate_battery_ownership(self, battery):
        if battery.producer != self.get_producer():
            raise PermissionDenied(
                "This battery does not belong to your producer account."
            )

    def perform_create(self, serializer):
        battery = serializer.validated_data["battery"]
        self._validate_battery_ownership(battery)
        serializer.instance = record_latest_battery_reading(
            battery,
            serializer.validated_data,
        )

    def perform_update(self, serializer):
        battery = serializer.validated_data.get(
            "battery",
            serializer.instance.battery,
        )
        self._validate_battery_ownership(battery)
        serializer.save()
