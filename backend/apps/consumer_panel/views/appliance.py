from rest_framework import serializers

from ..models import Appliance
from ..serializers import ApplianceSerializer
from .base import ConsumerBaseViewSet


class ApplianceViewSet(ConsumerBaseViewSet):
    serializer_class = ApplianceSerializer

    def get_queryset(self):
        return Appliance.objects.filter(
            customer=self.get_customer()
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

        if Appliance.objects.filter(channel=channel).exists():
            raise serializers.ValidationError(
                "An appliance is already assigned to this channel."
            )

        serializer.save(customer=self.get_customer())
