import math

from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.contrib.auth.hashers import check_password

from rest_framework import status, viewsets
from rest_framework.decorators import (
    api_view,
    permission_classes,
    authentication_classes
)
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from apps.accounts.models import Customer

from .models import (
    Device,
    DeviceChannel,
    Appliance,
    SensorReading,
    ChannelLiveState,
    ApplianceThreshold,
    FaultEvent,
    Alert,
    DeviceCommand,
    DailyEnergySummary,
    MonthlyEnergySummary
)

from .serializers import (
    DeviceSerializer,
    DeviceChannelSerializer,
    ApplianceSerializer,
    SensorReadingSerializer,
    ChannelLiveStateSerializer,
    ApplianceThresholdSerializer,
    FaultEventSerializer,
    AlertSerializer,
    DeviceCommandSerializer,
    DailyEnergySummarySerializer,
    MonthlyEnergySummarySerializer
)

import math
import secrets

from django.contrib.auth.hashers import make_password, check_password

from rest_framework import serializers, status, viewsets

# --------------------------------------------------
# COMMON CONSUMER VIEWSET
# --------------------------------------------------

class ConsumerBaseViewSet(viewsets.ModelViewSet):

    permission_classes = [IsAuthenticated]

    def get_customer(self):
        return get_object_or_404(
            Customer,
            user=self.request.user
        )


# --------------------------------------------------
# DEVICE APIs
# --------------------------------------------------

class DeviceViewSet(ConsumerBaseViewSet):

    serializer_class = DeviceSerializer

    def get_queryset(self):
        return Device.objects.filter(
            customer=self.get_customer()
        )

    def create(self, request, *args, **kwargs):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        api_key = secrets.token_urlsafe(32)

        device = serializer.save(
            customer=self.get_customer(),
            api_key_hash=make_password(api_key)
        )

        data = self.get_serializer(device).data
        data["api_key"] = api_key

        return Response(
            data,
            status=status.HTTP_201_CREATED
        )


# --------------------------------------------------
# CHANNEL APIs
# --------------------------------------------------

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


# --------------------------------------------------
# APPLIANCE APIs
# --------------------------------------------------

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


# --------------------------------------------------
# SENSOR READING APIs
# --------------------------------------------------

class SensorReadingViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = SensorReadingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        return SensorReading.objects.filter(
            channel__device__customer__user=self.request.user
        ).select_related("channel")


# --------------------------------------------------
# LIVE STATE APIs
# --------------------------------------------------

class ChannelLiveStateViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = ChannelLiveStateSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        return ChannelLiveState.objects.filter(
            channel__device__customer__user=self.request.user
        )


# --------------------------------------------------
# THRESHOLD APIs
# --------------------------------------------------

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


# --------------------------------------------------
# FAULT APIs
# --------------------------------------------------

class FaultEventViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = FaultEventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        return FaultEvent.objects.filter(
            channel__device__customer__user=self.request.user
        )


# --------------------------------------------------
# ALERT APIs
# --------------------------------------------------

class AlertViewSet(ConsumerBaseViewSet):

    serializer_class = AlertSerializer

    def get_queryset(self):

        return Alert.objects.filter(
            customer=self.get_customer()
        )


# --------------------------------------------------
# COMMAND APIs
# --------------------------------------------------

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


# --------------------------------------------------
# ENERGY SUMMARY APIs
# --------------------------------------------------

class DailyEnergySummaryViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = DailyEnergySummarySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        return DailyEnergySummary.objects.filter(
            customer__user=self.request.user
        )


class MonthlyEnergySummaryViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = MonthlyEnergySummarySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        return MonthlyEnergySummary.objects.filter(
            customer__user=self.request.user
        )


# --------------------------------------------------
# ESP32 AUTHENTICATION
# --------------------------------------------------

def authenticate_device(request, device_id):

    api_key = request.headers.get("X-Device-Key")

    if not api_key:
        return None

    device = Device.objects.filter(
        device_id=device_id
    ).first()

    if not device:
        return None

    if device.status == Device.Status.REVOKED:
        return None

    if not check_password(api_key, device.api_key_hash):
        return None

    return device


# --------------------------------------------------
# ESP32: RECEIVE SENSOR DATA
# --------------------------------------------------

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def receive_sensor_data(request):

    device_id = request.data.get("device_id")
    readings = request.data.get("readings")

    if not device_id or not isinstance(readings, list) or not readings:
        return Response(
            {"error": "device_id and a non-empty readings list are required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    device = authenticate_device(request, device_id)

    if not device:
        return Response(
            {"error": "Invalid device credentials."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    allowed_fields = {
        "voltage",
        "current",
        "power",
        "energy",
        "temperature",
        "frequency",
        "power_factor"
    }

    prepared_readings = []

    # Validate the entire batch before saving anything.

    for item in readings:

        if not isinstance(item, dict):
            return Response(
                {"error": "Every reading must be an object."},
                status=status.HTTP_400_BAD_REQUEST
            )

        channel_id = item.get("channel_id")
        data = item.get("data")

        if not channel_id or not isinstance(data, dict):
            return Response(
                {"error": "Each reading needs channel_id and data."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not data:
            return Response(
                {"error": "Reading data cannot be empty."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if set(data.keys()) - allowed_fields:
            return Response(
                {"error": "Unknown sensor field provided."},
                status=status.HTTP_400_BAD_REQUEST
            )

        channel = DeviceChannel.objects.filter(
            device=device,
            channel_id=channel_id,
            is_active=True
        ).first()

        if not channel:
            return Response(
                {"error": f"Invalid or inactive channel: {channel_id}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        for field, value in data.items():

            if value is None:
                continue

            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return Response(
                    {"error": f"{field} must be numeric."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if not math.isfinite(value):
                return Response(
                    {"error": f"{field} must be a finite number."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        prepared_readings.append((channel, data))

    with transaction.atomic():

        for channel, data in prepared_readings:

            SensorReading.objects.create(
                channel=channel,
                **data
            )

            live_state, created = ChannelLiveState.objects.get_or_create(
                channel=channel
            )

            for field, value in data.items():
                setattr(live_state, field, value)

            live_state.save()

        device.status = Device.Status.ONLINE
        device.last_seen_at = timezone.now()
        device.save(update_fields=["status", "last_seen_at"])

    return Response(
        {
            "success": True,
            "message": "Sensor readings received successfully.",
            "readings_saved": len(prepared_readings)
        },
        status=status.HTTP_201_CREATED
    )


# --------------------------------------------------
# ESP32: FETCH PENDING COMMANDS
# --------------------------------------------------

@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def get_device_commands(request):

    device_id = request.query_params.get("device_id")

    if not device_id:
        return Response(
            {"error": "device_id is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    device = authenticate_device(request, device_id)

    if not device:
        return Response(
            {"error": "Invalid device credentials."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    commands = DeviceCommand.objects.filter(
        channel__device=device,
        status=DeviceCommand.Status.PENDING,
        channel__is_active=True
    ).select_related("channel")

    data = []

    for item in commands:

        data.append({
            "command_id": str(item.command_id),
            "channel_id": item.channel.channel_id,
            "command": item.command
        })

    device.status = Device.Status.ONLINE
    device.last_seen_at = timezone.now()
    device.save(update_fields=["status", "last_seen_at"])

    return Response({
        "success": True,
        "commands": data
    })


# --------------------------------------------------
# ESP32: ACKNOWLEDGE COMMAND
# --------------------------------------------------

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def acknowledge_device_command(request):

    device_id = request.data.get("device_id")
    command_id = request.data.get("command_id")
    result = request.data.get("result")
    message = request.data.get("message", "")
    power_status = request.data.get("power_status")

    if not device_id or not command_id or not result:
        return Response(
            {"error": "device_id, command_id and result are required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if result not in ["completed", "failed"]:
        return Response(
            {"error": "Invalid command result."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if power_status is not None and power_status not in ["on", "off", "unknown"]:
        return Response(
            {"error": "Invalid power_status."},
            status=status.HTTP_400_BAD_REQUEST
        )

    device = authenticate_device(request, device_id)

    if not device:
        return Response(
            {"error": "Invalid device credentials."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    with transaction.atomic():

        command = DeviceCommand.objects.select_for_update().filter(
            command_id=command_id,
            channel__device=device,
            status=DeviceCommand.Status.PENDING
        ).first()

        if not command:
            return Response(
                {"error": "Command not found or already processed."},
                status=status.HTTP_404_NOT_FOUND
            )

        command.status = result
        command.response_message = message
        command.completed_at = timezone.now()

        command.save(
            update_fields=[
                "status",
                "response_message",
                "completed_at"
            ]
        )

        if result == "completed" and power_status is not None:

            if hasattr(command.channel, "appliance"):

                appliance = command.channel.appliance
                appliance.power_status = power_status

                appliance.save(update_fields=["power_status"])

        device.status = Device.Status.ONLINE
        device.last_seen_at = timezone.now()
        device.save(update_fields=["status", "last_seen_at"])

    return Response({
        "success": True,
        "message": "Command acknowledgement received."
    })
