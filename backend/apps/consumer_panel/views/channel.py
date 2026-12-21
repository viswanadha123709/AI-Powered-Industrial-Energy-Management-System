from rest_framework import serializers

from ..models import DeviceChannel
from ..serializers import DeviceChannelSerializer
from .base import ConsumerBaseViewSet


class DeviceChannelViewSet(ConsumerBaseViewSet):
    serializer_class = DeviceChannelSerializer

    def get_queryset(self):
        return DeviceChannel.objects.filter(
            device__customer=self.get_customer()
        )

    def perform_create(self, serializer):
        device = serializer.validated_data["device"]

        if device.customer != self.get_customer():
            raise serializers.ValidationError(
                "This device does not belong to you."
            )

        serializer.save()
