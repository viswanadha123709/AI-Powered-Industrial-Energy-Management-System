from django.utils import timezone

from .models import (
    Device,
    DeviceCommand,
    SensorReading,
)

# Keep only the latest 60 raw readings per channel for recent telemetry inspection.
CONSUMER_READING_WINDOW_SIZE = 60
DEFAULT_METER_GENERATION = "generation_1"


def sync_live_energy_state(
    live_state,
    sensor_data,
    reading_timestamp=None,
    meter_generation=None,
    sequence_number=None,
):
    """
    Synchronize cumulative energy and electrical parameters onto a DeviceLiveState
    or ChannelLiveState row (must be called inside transaction.atomic() with select_for_update()).

    Returns (was_updated: bool, reason: str).
    """
    incoming_generation = (meter_generation or "").strip() or (
        live_state.meter_generation or DEFAULT_METER_GENERATION
    )
    stored_generation = live_state.meter_generation or DEFAULT_METER_GENERATION
    new_energy = sensor_data.get("energy")

    # Reject negative energy defensively even if caller skipped upstream validation.
    if new_energy is not None and new_energy < 0:
        return False, "invalid_negative_energy"

    is_meter_reset = incoming_generation != stored_generation

    if is_meter_reset:
        # An older timestamp from before the last accepted reading cannot trigger a reset.
        if (
            reading_timestamp is not None
            and live_state.last_reading_at is not None
            and reading_timestamp < live_state.last_reading_at
        ):
            return False, "out_of_order_pre_reset"

        live_state.meter_generation = incoming_generation
        # Sequence numbers may legitimately restart at 0 or 1 when meter generation resets.
        live_state.last_sequence_number = sequence_number
        live_state.last_reading_at = reading_timestamp or timezone.now()
        reason = "meter_reset_accepted"
    else:
        # Same meter generation: enforce sequence order, timestamp order, and monotonic energy.
        if (
            sequence_number is not None
            and live_state.last_sequence_number is not None
        ):
            if sequence_number == live_state.last_sequence_number:
                return False, "duplicate_sequence"
            if sequence_number < live_state.last_sequence_number:
                return False, "out_of_order_sequence"

        if (
            reading_timestamp is not None
            and live_state.last_reading_at is not None
        ):
            if reading_timestamp < live_state.last_reading_at:
                return False, "out_of_order_timestamp"
            if reading_timestamp == live_state.last_reading_at and (
                new_energy is None or new_energy == live_state.energy
            ):
                return False, "duplicate_timestamp"

        # Never silently decrease cumulative energy within the same meter generation.
        if (
            new_energy is not None
            and live_state.energy is not None
            and new_energy < live_state.energy
        ):
            return False, "stale_lower_energy"

        if sequence_number is not None:
            live_state.last_sequence_number = sequence_number
        live_state.last_reading_at = reading_timestamp or timezone.now()
        reason = "updated"

    for field_name, value in sensor_data.items():
        if value is not None:
            setattr(live_state, field_name, value)

    live_state.save()
    return True, reason


def trim_channel_readings(channel, keep_limit=CONSUMER_READING_WINDOW_SIZE):
    """Delete older SensorReading rows so only the latest keep_limit remain."""
    recent_readings = (
        SensorReading.objects.filter(channel=channel)
        .order_by("-timestamp", "-id")[:keep_limit]
    )
    keep_ids = []
    for item in recent_readings:
        keep_ids.append(item.id)

    if len(keep_ids) < keep_limit:
        return 0

    deleted_count, _ = (
        SensorReading.objects.filter(channel=channel)
        .exclude(id__in=keep_ids)
        .delete()
    )
    return deleted_count


def validate_channel_for_appliance_command(channel, customer):
    """
    Validate whether a customer can issue an appliance ON/OFF command on a channel.
    Returns (is_valid, error_message).
    """
    if channel is None:
        return False, "Channel is required for appliance commands."

    device = channel.device
    if device.customer != customer:
        return False, "This channel does not belong to you."

    if not device.is_industry_approved:
        if device.approval_status == Device.ApprovalStatus.REJECTED:
            return (
                False,
                f"Device '{device.device_id}' was rejected by the Industry and cannot operate.",
            )
        return (
            False,
            f"Device '{device.device_id}' is pending Industry approval and cannot operate yet.",
        )

    if not device.supply_enabled:
        return (
            False,
            f"Power supply to device '{device.device_id}' is currently disabled by the Industry.",
        )

    pending_stop = DeviceCommand.objects.filter(
        device=device,
        channel__isnull=True,
        command=DeviceCommand.Command.OFF,
        status=DeviceCommand.Status.PENDING,
    ).exists()
    if pending_stop:
        return (
            False,
            f"A device-level STOP command is pending for '{device.device_id}'.",
        )

    if device.status == Device.Status.REVOKED:
        return False, f"Device '{device.device_id}' is revoked and cannot receive commands."

    if not channel.is_active:
        return False, "This channel is inactive."

    if not hasattr(channel, "appliance"):
        return False, "No appliance is assigned to this channel."

    if not channel.appliance.is_controllable:
        return False, "This appliance cannot be controlled."

    return True, None
