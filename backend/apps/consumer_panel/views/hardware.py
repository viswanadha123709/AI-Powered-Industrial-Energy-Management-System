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
    DeviceLiveState,
    SensorReading,
)
from ..services import (
    sync_live_energy_state,
    trim_channel_readings,
)

ALLOWED_CHANNEL_SENSOR_FIELDS = {
    "voltage",
    "current",
    "power",
    "energy",
    "temperature",
    "frequency",
    "power_factor",
}

ALLOWED_DEVICE_ENERGY_FIELDS = {
    "voltage",
    "current",
    "power",
    "energy",
    "total_energy",
    "power_factor",
}

NON_NEGATIVE_FIELDS = {
    "voltage",
    "current",
    "power",
    "energy",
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


def parse_sequence_number(raw_value):
    """Validate optional monotonic sequence number (non-negative integer)."""
    if raw_value is None:
        return None, None
    if isinstance(raw_value, bool) or not isinstance(raw_value, int) or raw_value < 0:
        return None, "sequence_number must be a non-negative integer."
    return raw_value, None


def parse_meter_generation(raw_value):
    """Validate optional meter_generation string."""
    if raw_value is None:
        return None, None
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None, "meter_generation must be a non-empty string."
    cleaned = raw_value.strip()
    if len(cleaned) > 100:
        return None, "meter_generation must be 100 characters or fewer."
    return cleaned, None


def validate_numeric_sensor_dict(raw_dict, allowed_fields):
    """Validate finite, valid numeric values for device or channel metrics."""
    if not isinstance(raw_dict, dict) or not raw_dict:
        return None, "Sensor measurement block must be a non-empty object."

    cleaned = {}
    for field_name, value in raw_dict.items():
        if field_name not in allowed_fields:
            return None, f"Unknown sensor field provided: {field_name}."

        target_name = "energy" if field_name == "total_energy" else field_name
        if value is None:
            cleaned[target_name] = None
            continue

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, f"{field_name} must be numeric."
        if not math.isfinite(value):
            return None, f"{field_name} must be a finite number."
        if target_name in NON_NEGATIVE_FIELDS and value < 0:
            return None, f"{field_name} cannot be negative."
        if target_name == "power_factor" and value > 1.0:
            return None, "power_factor must be between 0 and 1."

        cleaned[target_name] = float(value)

    if not cleaned:
        return None, "Sensor measurement block cannot be empty."

    return cleaned, None


def validate_device_energy_payload(
    raw_device_energy,
    default_timestamp,
    default_generation,
    default_sequence,
):
    """Validate optional main home/device connection payload."""
    if raw_device_energy is None:
        return None, None

    if not isinstance(raw_device_energy, dict) or not raw_device_energy:
        return None, "device_energy must be a non-empty object."

    item_ts = default_timestamp
    if "timestamp" in raw_device_energy:
        item_ts, ts_err = parse_reading_timestamp(raw_device_energy.get("timestamp"))
        if ts_err is not None:
            return None, ts_err

    item_gen = default_generation
    if "meter_generation" in raw_device_energy:
        item_gen, gen_err = parse_meter_generation(
            raw_device_energy.get("meter_generation")
        )
        if gen_err is not None:
            return None, gen_err

    item_seq = default_sequence
    if "sequence_number" in raw_device_energy:
        item_seq, seq_err = parse_sequence_number(
            raw_device_energy.get("sequence_number")
        )
        if seq_err is not None:
            return None, seq_err

    metrics_only = {}
    meta_keys = {"timestamp", "meter_generation", "sequence_number"}
    for key, val in raw_device_energy.items():
        if key not in meta_keys:
            metrics_only[key] = val

    cleaned_metrics, err = validate_numeric_sensor_dict(
        metrics_only,
        ALLOWED_DEVICE_ENERGY_FIELDS,
    )
    if err is not None:
        return None, err

    return {
        "data": cleaned_metrics,
        "timestamp": item_ts,
        "meter_generation": item_gen,
        "sequence_number": item_seq,
    }, None


def validate_channel_readings_payload(
    device,
    raw_items,
    default_timestamp,
    default_generation,
    default_sequence,
    legacy_mode=False,
):
    """
    Validate channel telemetry items for both the new 'channels' format and
    the legacy 'readings' format before updating PostgreSQL.
    """
    if raw_items is None:
        return [], None

    if not isinstance(raw_items, list):
        return None, "channels/readings must be a list."

    prepared = []
    meta_keys = {
        "channel_id",
        "timestamp",
        "meter_generation",
        "sequence_number",
        "data",
    }

    for item in raw_items:
        if not isinstance(item, dict):
            return None, "Every channel reading must be an object."

        channel_id = item.get("channel_id")
        if not channel_id or not isinstance(channel_id, str):
            return None, "Each channel entry requires a valid channel_id."

        channel = DeviceChannel.objects.filter(
            device=device,
            channel_id=channel_id,
            is_active=True,
        ).first()
        if channel is None:
            return None, f"Invalid or inactive channel: {channel_id}"

        raw_ts = item.get("timestamp")
        if raw_ts is not None:
            parsed_ts, ts_err = parse_reading_timestamp(raw_ts)
            if ts_err is not None:
                return None, ts_err
        else:
            parsed_ts = default_timestamp

        if "meter_generation" in item:
            item_gen, gen_err = parse_meter_generation(item.get("meter_generation"))
            if gen_err is not None:
                return None, gen_err
        else:
            item_gen = default_generation

        if "sequence_number" in item:
            item_seq, seq_err = parse_sequence_number(item.get("sequence_number"))
            if seq_err is not None:
                return None, seq_err
        else:
            item_seq = default_sequence

        if legacy_mode or "data" in item:
            raw_metrics = item.get("data")
            if not isinstance(raw_metrics, dict) or not raw_metrics:
                return None, "Each reading needs a non-empty data object."
        else:
            raw_metrics = {}
            for key, val in item.items():
                if key not in meta_keys:
                    raw_metrics[key] = val

        cleaned_metrics, metric_err = validate_numeric_sensor_dict(
            raw_metrics,
            ALLOWED_CHANNEL_SENSOR_FIELDS,
        )
        if metric_err is not None:
            return None, metric_err

        prepared.append(
            {
                "channel": channel,
                "data": cleaned_metrics,
                "timestamp": parsed_ts,
                "meter_generation": item_gen,
                "sequence_number": item_seq,
            }
        )

    return prepared, None


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def receive_sensor_data(request):
    device_id = request.data.get("device_id")
    if not device_id or not isinstance(device_id, str):
        return Response(
            {"error": "device_id is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    device = authenticate_device(request, device_id)
    if device is None:
        return Response(
            {"error": "Invalid device credentials or revoked device."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    raw_device_energy = request.data.get("device_energy")
    raw_channels = request.data.get("channels")
    raw_legacy_readings = request.data.get("readings")

    if raw_device_energy is None and raw_channels is None and raw_legacy_readings is None:
        return Response(
            {
                "error": (
                    "Provide device_energy, channels, or readings in the request payload."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    top_ts, ts_err = parse_reading_timestamp(request.data.get("timestamp"))
    if ts_err is not None:
        return Response({"error": ts_err}, status=status.HTTP_400_BAD_REQUEST)

    top_gen, gen_err = parse_meter_generation(request.data.get("meter_generation"))
    if gen_err is not None:
        return Response({"error": gen_err}, status=status.HTTP_400_BAD_REQUEST)

    top_seq, seq_err = parse_sequence_number(request.data.get("sequence_number"))
    if seq_err is not None:
        return Response({"error": seq_err}, status=status.HTTP_400_BAD_REQUEST)

    prepared_device, dev_err = validate_device_energy_payload(
        raw_device_energy,
        top_ts,
        top_gen,
        top_seq,
    )
    if dev_err is not None:
        return Response({"error": dev_err}, status=status.HTTP_400_BAD_REQUEST)

    prepared_channels, ch_err = validate_channel_readings_payload(
        device,
        raw_channels,
        top_ts,
        top_gen,
        top_seq,
        legacy_mode=False,
    )
    if ch_err is not None:
        return Response({"error": ch_err}, status=status.HTTP_400_BAD_REQUEST)

    prepared_legacy, leg_err = validate_channel_readings_payload(
        device,
        raw_legacy_readings,
        top_ts,
        top_gen,
        top_seq,
        legacy_mode=True,
    )
    if leg_err is not None:
        return Response({"error": leg_err}, status=status.HTTP_400_BAD_REQUEST)

    all_channel_updates = prepared_channels + prepared_legacy
    if prepared_device is None and not all_channel_updates:
        return Response(
            {"error": "At least one device_energy or channel reading is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    device_energy_updated = False
    channels_updated = 0
    readings_saved = 0
    rejected_updates = []

    with transaction.atomic():
        locked_device = Device.objects.select_for_update().get(pk=device.pk)

        if prepared_device is not None:
            device_live_state, _ = (
                DeviceLiveState.objects.select_for_update().get_or_create(
                    device=locked_device
                )
            )
            was_updated, reason = sync_live_energy_state(
                device_live_state,
                prepared_device["data"],
                reading_timestamp=prepared_device["timestamp"],
                meter_generation=prepared_device["meter_generation"],
                sequence_number=prepared_device["sequence_number"],
            )
            if was_updated:
                device_energy_updated = True
            else:
                rejected_updates.append({"target": "device", "reason": reason})

        channel_ids = []
        for entry in all_channel_updates:
            ch_pk = entry["channel"].id
            if ch_pk not in channel_ids:
                channel_ids.append(ch_pk)

        locked_channels = {}
        if channel_ids:
            for locked in DeviceChannel.objects.select_for_update().filter(id__in=channel_ids):
                locked_channels[locked.id] = locked

        touched_channels = {}
        for entry in all_channel_updates:
            locked_channel = locked_channels[entry["channel"].id]
            touched_channels[locked_channel.id] = locked_channel

            channel_live_state, _ = (
                ChannelLiveState.objects.select_for_update().get_or_create(
                    channel=locked_channel
                )
            )
            was_updated, reason = sync_live_energy_state(
                channel_live_state,
                entry["data"],
                reading_timestamp=entry["timestamp"],
                meter_generation=entry["meter_generation"],
                sequence_number=entry["sequence_number"],
            )
            if not was_updated:
                rejected_updates.append(
                    {"target": locked_channel.channel_id, "reason": reason}
                )
                continue

            channels_updated += 1

            reading_ts = entry["timestamp"]
            if reading_ts is not None:
                dup_sensor = SensorReading.objects.filter(
                    channel=locked_channel,
                    timestamp=reading_ts,
                ).exists()
                if not dup_sensor:
                    SensorReading.objects.create(
                        channel=locked_channel,
                        timestamp=reading_ts,
                        **entry["data"],
                    )
                    readings_saved += 1
            else:
                SensorReading.objects.create(
                    channel=locked_channel,
                    **entry["data"],
                )
                readings_saved += 1

        for locked_channel in touched_channels.values():
            trim_channel_readings(locked_channel)

        locked_device.status = Device.Status.ONLINE
        locked_device.last_seen_at = timezone.now()
        locked_device.save(update_fields=["status", "last_seen_at"])

    return Response(
        {
            "success": True,
            "message": "Energy readings synchronized successfully.",
            "device_energy_updated": device_energy_updated,
            "channels_updated": channels_updated,
            "readings_saved": readings_saved,
            "rejected_updates": rejected_updates,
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
