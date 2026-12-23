from rest_framework import serializers

from ..models import Appliance
from ..serializers import ApplianceSerializer
from .base import ConsumerBaseViewSet


class ApplianceViewSet(ConsumerBaseViewSet):
    serializer_class = ApplianceSerializer

    def get_queryset(self):
        return Appliance.objects.filter(
            customer=self.get_customer()
        ).select_related("channel", "channel__device")

    def _validate_channel(self, channel, current_appliance=None):
        if channel.device.customer != self.get_customer():
            raise serializers.ValidationError(
                "This channel does not belong to you."
            )

        if not channel.is_active:
            raise serializers.ValidationError(
                "This channel is inactive."
            )

        existing = Appliance.objects.filter(channel=channel)
        if current_appliance is not None:
            existing = existing.exclude(id=current_appliance.id)

        if existing.exists():
            raise serializers.ValidationError(
                "An appliance is already assigned to this channel."
            )

    def perform_create(self, serializer):
        channel = serializer.validated_data["channel"]
        self._validate_channel(channel)
        serializer.save(customer=self.get_customer())

    def perform_update(self, serializer):
        channel = serializer.validated_data.get("channel", serializer.instance.channel)
        self._validate_channel(channel, current_appliance=serializer.instance)
        serializer.save()
