from rest_framework import serializers

from ..models import DeviceChannel
from ..serializers import DeviceChannelSerializer
from .base import ConsumerBaseViewSet


class DeviceChannelViewSet(ConsumerBaseViewSet):
    serializer_class = DeviceChannelSerializer

    def get_queryset(self):
        return DeviceChannel.objects.filter(
            device__customer=self.get_customer()
        ).select_related("device")

    def _validate_device_ownership(self, device):
        if device.customer != self.get_customer():
            raise serializers.ValidationError(
                "This device does not belong to you."
            )

    def perform_create(self, serializer):
        self._validate_device_ownership(serializer.validated_data["device"])
        serializer.save()

    def perform_update(self, serializer):
        device = serializer.validated_data.get("device", serializer.instance.device)
        self._validate_device_ownership(device)
        serializer.save()
