from rest_framework import serializers

from ..models import ApplianceThreshold
from ..serializers import ApplianceThresholdSerializer
from .base import ConsumerBaseViewSet


class ApplianceThresholdViewSet(ConsumerBaseViewSet):
    serializer_class = ApplianceThresholdSerializer

    def get_queryset(self):
        return ApplianceThreshold.objects.filter(
            appliance__customer=self.get_customer()
        )

    def perform_create(self, serializer):
        appliance = serializer.validated_data["appliance"]

        if appliance.customer != self.get_customer():
            raise serializers.ValidationError(
                "This appliance does not belong to you."
            )

        serializer.save()
