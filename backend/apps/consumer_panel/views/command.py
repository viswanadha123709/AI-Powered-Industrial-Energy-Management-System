from rest_framework import serializers

from ..models import DeviceCommand
from ..serializers import DeviceCommandSerializer
from ..services import validate_channel_for_appliance_command
from .base import ConsumerBaseViewSet


class DeviceCommandViewSet(ConsumerBaseViewSet):
    serializer_class = DeviceCommandSerializer

    def get_queryset(self):
        return DeviceCommand.objects.filter(
            channel__device__customer=self.get_customer()
        ).select_related("channel", "channel__device")

    def _validate_channel(self, channel):
        is_valid, error_message = validate_channel_for_appliance_command(
            channel,
            self.get_customer(),
        )
        if not is_valid:
            if channel is None:
                raise serializers.ValidationError({"channel": error_message})
            raise serializers.ValidationError(error_message)

    def perform_create(self, serializer):
        self._validate_channel(serializer.validated_data.get("channel"))
        serializer.save()

    def perform_update(self, serializer):
        channel = serializer.validated_data.get("channel", serializer.instance.channel)
        self._validate_channel(channel)
        serializer.save()
