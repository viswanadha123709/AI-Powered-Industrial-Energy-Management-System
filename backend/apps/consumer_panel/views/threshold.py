from rest_framework import serializers

from ..models import ApplianceThreshold
from ..serializers import ApplianceThresholdSerializer
from .base import ConsumerBaseViewSet


class ApplianceThresholdViewSet(ConsumerBaseViewSet):
    serializer_class = ApplianceThresholdSerializer

    def get_queryset(self):
        return ApplianceThreshold.objects.filter(
            appliance__customer=self.get_customer()
        ).select_related("appliance")

    def _validate_appliance_ownership(self, appliance):
        if appliance.customer != self.get_customer():
            raise serializers.ValidationError(
                "This appliance does not belong to you."
            )

    def perform_create(self, serializer):
        self._validate_appliance_ownership(serializer.validated_data["appliance"])
        serializer.save()

    def perform_update(self, serializer):
        appliance = serializer.validated_data.get(
            "appliance",
            serializer.instance.appliance,
        )
        self._validate_appliance_ownership(appliance)
        serializer.save()
