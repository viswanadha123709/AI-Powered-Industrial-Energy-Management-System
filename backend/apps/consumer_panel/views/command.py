from rest_framework import serializers

from ..models import DeviceCommand
from ..serializers import DeviceCommandSerializer
from .base import ConsumerBaseViewSet


class DeviceCommandViewSet(ConsumerBaseViewSet):
    serializer_class = DeviceCommandSerializer

    def get_queryset(self):
        return DeviceCommand.objects.filter(
            channel__device__customer=self.get_customer()
        )

    def perform_create(self, serializer):
        channel = serializer.validated_data["channel"]

        if channel.device.customer != self.get_customer():
            raise serializers.ValidationError(
                "This channel does not belong to you."
            )

        if not channel.is_active:
            raise serializers.ValidationError(
                "This channel is inactive."
            )

        if not hasattr(channel, "appliance"):
            raise serializers.ValidationError(
                "No appliance is assigned to this channel."
            )

        if not channel.appliance.is_controllable:
            raise serializers.ValidationError(
                "This appliance cannot be controlled."
            )

        serializer.save()
