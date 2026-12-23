from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.consumer_panel.models import Device, DeviceCommand

from ..serializers import (
    DevicePowerControlSerializer,
    IndustryDeviceCommandSerializer,
    IndustryDeviceSerializer,
)
from .base import ProducerReadOnlyBaseViewSet


class IndustryConsumerDeviceViewSet(ProducerReadOnlyBaseViewSet):
    serializer_class = IndustryDeviceSerializer

    def get_queryset(self):
        return Device.objects.filter(
            industry=self.get_industry(),
        ).select_related("customer__user")

    @action(detail=True, methods=["post"], url_path="power")
    def control_power(self, request, pk=None):
        # get_object() uses get_queryset(), which already filters by this industry.
        device = self.get_object()

        if device.industry != self.get_industry():
            raise PermissionDenied(
                "This device does not belong to your industry account."
            )

        if device.status == Device.Status.REVOKED:
            raise serializers.ValidationError(
                "Cannot send commands to a revoked device."
            )

        serializer = DevicePowerControlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Create a pending command; power_status only changes after ESP32 ack.
        command_obj = DeviceCommand.objects.create(
            device=device,
            channel=None,
            command=serializer.validated_data["command"],
            status=DeviceCommand.Status.PENDING,
        )

        return Response(
            IndustryDeviceCommandSerializer(command_obj).data,
            status=status.HTTP_201_CREATED,
        )


class IndustryDeviceCommandViewSet(ProducerReadOnlyBaseViewSet):
    serializer_class = IndustryDeviceCommandSerializer

    def get_queryset(self):
        return DeviceCommand.objects.filter(
            device__industry=self.get_industry(),
            channel__isnull=True,
        ).select_related("device").order_by("-created_at", "-id")
