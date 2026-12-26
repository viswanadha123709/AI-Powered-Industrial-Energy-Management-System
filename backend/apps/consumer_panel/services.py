from django.utils import timezone

from .models import (
    ChannelLiveState,
    DailyEnergySummary,
    Device,
    DeviceCommand,
    MonthlyEnergySummary,
    SensorReading,
)

# Keep only the latest 60 raw readings per channel to avoid unbounded table growth.
CONSUMER_READING_WINDOW_SIZE = 60


def compute_cumulative_energy_delta(new_energy, previous_energy):
    """
    Calculate newly consumed energy (kWh) from a cumulative meter reading.

    - If this is the first reading (previous_energy is None), return new_energy.
    - If new_energy >= previous_energy, return the difference (0 if duplicate).
    - If new_energy < previous_energy, the device counter reset after a reboot,
      so treat new_energy as the energy consumed since the reset.
    """
    if new_energy is None or new_energy < 0:
        return 0.0

    if previous_energy is None:
        return float(new_energy)

    if new_energy >= previous_energy:
        return float(new_energy - previous_energy)

    return float(new_energy)


def get_previous_channel_energy(channel, live_state):
    """Return the most recent cumulative energy stored for a channel."""
    if live_state is not None and live_state.energy is not None:
        return live_state.energy

    latest_reading = (
        SensorReading.objects.filter(channel=channel, energy__isnull=False)
        .order_by("-timestamp", "-id")
        .first()
    )
    if latest_reading is not None:
        return latest_reading.energy
    return None


def apply_consumer_energy_delta(customer, reading_timestamp, energy_delta):
    """Add energy_delta to the customer's daily and monthly summary rows."""
    if energy_delta <= 0:
        return

    local_date = timezone.localdate(reading_timestamp)

    daily, _ = DailyEnergySummary.objects.select_for_update().get_or_create(
        customer=customer,
        date=local_date,
        defaults={"total_energy": 0.0},
    )
    daily.total_energy = round(daily.total_energy + energy_delta, 6)
    daily.save(update_fields=["total_energy", "updated_at"])

    monthly, _ = MonthlyEnergySummary.objects.select_for_update().get_or_create(
        customer=customer,
        month=local_date.month,
        year=local_date.year,
        defaults={"total_energy": 0.0},
    )
    monthly.total_energy = round(monthly.total_energy + energy_delta, 6)
    monthly.save(update_fields=["total_energy", "updated_at"])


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
