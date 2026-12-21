import math

from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ..models import (
    ChannelLiveState,
    Device,
    DeviceChannel,
    DeviceCommand,
    SensorReading,
)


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

    device = Device.objects.filter(
        device_id=device_id
    ).first()

    if not device:
        return Response(
            {"error": "Device not found."},
            status=status.HTTP_404_NOT_FOUND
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
