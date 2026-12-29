from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Customer
from apps.consumer_panel.models import Device, DeviceCommand

from ..serializers import (
    DevicePowerControlSerializer,
    IndustryConsumerSerializer,
    IndustryDeviceCommandSerializer,
    IndustryDeviceDetailSerializer,
    IndustryDeviceSerializer,
)
from ..services import (
    approve_device_for_industry,
    get_industry_system_overview,
    issue_device_supply_command,
    reject_device_for_industry,
)
from .base import ProducerReadOnlyBaseViewSet


class IndustryConsumerViewSet(ProducerReadOnlyBaseViewSet):
    """Read-only endpoint exposing all registered consumers to the central Industry."""

    serializer_class = IndustryConsumerSerializer

    def get_queryset(self):
        return (
            Customer.objects.select_related("user")
            .prefetch_related("devices__live_state")
            .order_by("id")
        )


class IndustryConsumerDeviceViewSet(ProducerReadOnlyBaseViewSet):
    """Central Industry viewset for monitoring, approving, and controlling all ESP32 devices."""

    def get_queryset(self):
        return (
            Device.objects.select_related("customer__user", "approved_by", "live_state")
            .prefetch_related("channels__live_state", "channels__appliance")
            .order_by("id")
        )

    def get_serializer_class(self):
        if self.action == "retrieve":
            return IndustryDeviceDetailSerializer
        return IndustryDeviceSerializer

    @action(detail=False, methods=["get"], url_path="overview")
    def overview(self, request):
        return Response(get_industry_system_overview(), status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        device = self.get_object()
        approve_device_for_industry(device, self.get_industry())
        return Response(
            IndustryDeviceDetailSerializer(device).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        device = self.get_object()
        reject_device_for_industry(device, self.get_industry())
        return Response(
            IndustryDeviceDetailSerializer(device).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="stop")
    def stop(self, request, pk=None):
        device = self.get_object()
        command_obj, error = issue_device_supply_command(
            device,
            DeviceCommand.Command.OFF,
        )
        if error is not None:
            raise serializers.ValidationError(error)
        return Response(
            IndustryDeviceCommandSerializer(command_obj).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        device = self.get_object()
        command_obj, error = issue_device_supply_command(
            device,
            DeviceCommand.Command.ON,
        )
        if error is not None:
            raise serializers.ValidationError(error)
        return Response(
            IndustryDeviceCommandSerializer(command_obj).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="power")
    def control_power(self, request, pk=None):
        device = self.get_object()
        serializer = DevicePowerControlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        command_obj, error = issue_device_supply_command(
            device,
            serializer.validated_data["command"],
        )
        if error is not None:
            raise serializers.ValidationError(error)

        return Response(
            IndustryDeviceCommandSerializer(command_obj).data,
            status=status.HTTP_201_CREATED,
        )


class IndustryDeviceCommandViewSet(ProducerReadOnlyBaseViewSet):
    serializer_class = IndustryDeviceCommandSerializer

    def get_queryset(self):
        return (
            DeviceCommand.objects.filter(
                device__isnull=False,
                channel__isnull=True,
            )
            .select_related("device")
            .order_by("-created_at", "-id")
        )
