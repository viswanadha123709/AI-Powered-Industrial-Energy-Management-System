import math

from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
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
from ..services import (
    apply_consumer_energy_delta,
    compute_cumulative_energy_delta,
    get_previous_channel_energy,
    trim_channel_readings,
)

ALLOWED_SENSOR_FIELDS = {
    "voltage",
    "current",
    "power",
    "energy",
    "temperature",
    "frequency",
    "power_factor",
}


def authenticate_device(request, device_id):
    """Verify ESP32 device_id and its X-Device-Key API key header."""
    api_key = request.headers.get("X-Device-Key")
    if not api_key:
        return None

    device = Device.objects.filter(device_id=device_id).first()
    if device is None:
        return None

    if device.status == Device.Status.REVOKED:
        return None

    if not check_password(api_key, device.api_key_hash):
        return None

    return device


def parse_reading_timestamp(raw_timestamp):
    """Parse an optional ISO-8601 timestamp string into a timezone-aware datetime."""
    if raw_timestamp is None:
        return None, None

    if not isinstance(raw_timestamp, str):
        return None, "timestamp must be an ISO-8601 datetime string."

    parsed = parse_datetime(raw_timestamp)
    if parsed is None:
        return None, "Invalid timestamp format."

    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())

    return parsed, None


def validate_sensor_batch(device, readings):
    """
    Validate all readings in a request batch before saving anything to PostgreSQL.
    Returns (prepared_readings, error_message).
    """
    prepared = []

    for item in readings:
        if not isinstance(item, dict):
            return None, "Every reading must be an object."

        channel_id = item.get("channel_id")
        data = item.get("data")
        raw_timestamp = item.get("timestamp")

        if not channel_id or not isinstance(data, dict):
            return None, "Each reading needs channel_id and data."

        if not data:
            return None, "Reading data cannot be empty."

        for field_name in data:
            if field_name not in ALLOWED_SENSOR_FIELDS:
                return None, "Unknown sensor field provided."

        parsed_timestamp, ts_error = parse_reading_timestamp(raw_timestamp)
        if ts_error is not None:
            return None, ts_error

        channel = DeviceChannel.objects.filter(
            device=device,
            channel_id=channel_id,
            is_active=True,
        ).first()
        if channel is None:
            return None, f"Invalid or inactive channel: {channel_id}"

        for field, value in data.items():
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None, f"{field} must be numeric."
            if not math.isfinite(value):
                return None, f"{field} must be a finite number."

        prepared.append((channel, data, parsed_timestamp))

    return prepared, None


def save_channel_reading(locked_channel, data, parsed_timestamp, customer):
    """
    Save one validated SensorReading, update energy summaries, and update live state.
    Returns True if saved, or False if skipped as a duplicate timestamp.
    """
    if parsed_timestamp is not None:
        already_exists = SensorReading.objects.filter(
            channel=locked_channel,
            timestamp=parsed_timestamp,
        ).exists()
        if already_exists:
            return False

    live_state, _ = ChannelLiveState.objects.select_for_update().get_or_create(
        channel=locked_channel
    )
    previous_energy = get_previous_channel_energy(locked_channel, live_state)

    if parsed_timestamp is not None:
        reading = SensorReading.objects.create(
            channel=locked_channel,
            timestamp=parsed_timestamp,
            **data,
        )
    else:
        reading = SensorReading.objects.create(
            channel=locked_channel,
            **data,
        )

    new_energy = data.get("energy")
    if new_energy is not None:
        energy_delta = compute_cumulative_energy_delta(new_energy, previous_energy)
        apply_consumer_energy_delta(customer, reading.timestamp, energy_delta)

    for field, value in data.items():
        if value is not None:
            setattr(live_state, field, value)
    live_state.save()

    return True


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def receive_sensor_data(request):
    device_id = request.data.get("device_id")
    readings = request.data.get("readings")

    if not device_id or not isinstance(readings, list) or not readings:
        return Response(
            {"error": "device_id and a non-empty readings list are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    device = Device.objects.filter(device_id=device_id).first()
    if device is None:
        return Response(
            {"error": "Device not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    prepared_readings, validation_error = validate_sensor_batch(device, readings)
    if validation_error is not None:
        return Response(
            {"error": validation_error},
            status=status.HTTP_400_BAD_REQUEST,
        )

    saved_count = 0
    touched_channels = {}

    with transaction.atomic():
        # Lock touched channels so concurrent readings for the same channel run in order.
        channel_ids = []
        for channel, _, _ in prepared_readings:
            if channel.id not in channel_ids:
                channel_ids.append(channel.id)

        locked_channels = {}
        for locked in DeviceChannel.objects.select_for_update().filter(id__in=channel_ids):
            locked_channels[locked.id] = locked

        for channel, data, parsed_timestamp in prepared_readings:
            locked_channel = locked_channels[channel.id]
            touched_channels[locked_channel.id] = locked_channel

            was_saved = save_channel_reading(
                locked_channel,
                data,
                parsed_timestamp,
                device.customer,
            )
            if was_saved:
                saved_count += 1

        for locked_channel in touched_channels.values():
            trim_channel_readings(locked_channel)

        device.status = Device.Status.ONLINE
        device.last_seen_at = timezone.now()
        device.save(update_fields=["status", "last_seen_at"])

    return Response(
        {
            "success": True,
            "message": "Sensor readings received successfully.",
            "readings_saved": saved_count,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def get_device_commands(request):
    device_id = request.query_params.get("device_id")
    if not device_id:
        return Response(
            {"error": "device_id is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    device = authenticate_device(request, device_id)
    if device is None:
        return Response(
            {"error": "Invalid device credentials."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if not device.is_industry_approved:
        commands = DeviceCommand.objects.none()
    else:
        commands = DeviceCommand.objects.filter(
            Q(channel__device=device, channel__is_active=True)
            | Q(device=device, channel__isnull=True),
            status=DeviceCommand.Status.PENDING,
        ).select_related("channel")

    data = []
    for item in commands:
        if item.channel is not None:
            channel_id = item.channel.channel_id
            target = "channel"
        else:
            channel_id = None
            target = "device"

        data.append({
            "command_id": str(item.command_id),
            "channel_id": channel_id,
            "target": target,
            "command": item.command,
        })

    device.status = Device.Status.ONLINE
    device.last_seen_at = timezone.now()
    device.save(update_fields=["status", "last_seen_at"])

    return Response({
        "success": True,
        "commands": data,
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
            status=status.HTTP_400_BAD_REQUEST,
        )

    if result not in ["completed", "failed"]:
        return Response(
            {"error": "Invalid command result."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if power_status is not None and power_status not in ["on", "off", "unknown"]:
        return Response(
            {"error": "Invalid power_status."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    device = authenticate_device(request, device_id)
    if device is None:
        return Response(
            {"error": "Invalid device credentials."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    with transaction.atomic():
        # Lock only the DeviceCommand row because channel is nullable.
        command = (
            DeviceCommand.objects.select_for_update(of=("self",))
            .filter(
                Q(channel__device=device) | Q(device=device),
                command_id=command_id,
                status=DeviceCommand.Status.PENDING,
            )
            .first()
        )

        if command is None:
            return Response(
                {"error": "Command not found or already processed."},
                status=status.HTTP_404_NOT_FOUND,
            )

        command.status = result
        command.response_message = message
        command.completed_at = timezone.now()
        command.save(
            update_fields=[
                "status",
                "response_message",
                "completed_at",
            ]
        )

        if result == "completed":
            if command.channel is not None and hasattr(command.channel, "appliance"):
                if power_status is not None:
                    appliance = command.channel.appliance
                    appliance.power_status = power_status
                    appliance.save(update_fields=["power_status"])
            elif command.device is not None:
                if power_status is not None:
                    command.device.power_status = power_status
                elif command.command == DeviceCommand.Command.OFF:
                    command.device.power_status = Device.PowerStatus.OFF
                else:
                    command.device.power_status = Device.PowerStatus.ON

                if command.device.power_status == Device.PowerStatus.OFF:
                    command.device.supply_enabled = False
                elif command.device.power_status == Device.PowerStatus.ON:
                    command.device.supply_enabled = True

                command.device.save(update_fields=["power_status", "supply_enabled"])

        device.status = Device.Status.ONLINE
        device.last_seen_at = timezone.now()
        device.save(update_fields=["status", "last_seen_at"])

    return Response({
        "success": True,
        "message": "Command acknowledgement received.",
    })
