from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Customer
from apps.consumer_panel.models import Device, DeviceCommand

from .models import Battery, BatteryReading


def record_latest_battery_reading(battery, validated_data):
    """
    Save only the latest BatteryReading for live battery monitoring.

    Previous readings for this battery are deleted inside a transaction so
    we keep live status without storing historical battery logs.
    """
    with transaction.atomic():
        locked_battery = Battery.objects.select_for_update().get(pk=battery.pk)
        BatteryReading.objects.filter(battery=locked_battery).delete()
        return BatteryReading.objects.create(**validated_data)


def approve_device_for_industry(device, industry):
    """Mark a consumer device as Industry-approved so it can operate."""
    device.is_industry_approved = True
    device.approval_status = Device.ApprovalStatus.APPROVED
    device.approved_at = timezone.now()
    device.approved_by = industry
    device.save(
        update_fields=[
            "is_industry_approved",
            "approval_status",
            "approved_at",
            "approved_by",
        ]
    )
    return device


def reject_device_for_industry(device, industry):
    """Reject a consumer device so it cannot operate."""
    device.is_industry_approved = False
    device.approval_status = Device.ApprovalStatus.REJECTED
    device.approved_at = None
    device.approved_by = industry
    device.save(
        update_fields=[
            "is_industry_approved",
            "approval_status",
            "approved_at",
            "approved_by",
        ]
    )
    return device


def issue_device_supply_command(device, raw_command):
    """
    Create a pending device-level STOP (off) or RESTORE (on) command.
    Returns (command_obj, error_message).
    """
    normalized = (raw_command or "").strip().lower()
    if normalized == "stop":
        normalized = DeviceCommand.Command.OFF
    elif normalized == "restore":
        normalized = DeviceCommand.Command.ON

    if normalized not in (DeviceCommand.Command.ON, DeviceCommand.Command.OFF):
        return None, "Invalid device command. Use 'on'/'restore' or 'off'/'stop'."

    if not device.is_industry_approved:
        return (
            None,
            f"Device '{device.device_id}' must be approved by the Industry before controlling supply.",
        )

    if device.status == Device.Status.REVOKED:
        return None, f"Cannot send commands to revoked device '{device.device_id}'."

    command_obj = DeviceCommand.objects.create(
        device=device,
        channel=None,
        command=normalized,
        status=DeviceCommand.Status.PENDING,
    )
    return command_obj, None


def get_industry_system_overview():
    """Return real-time counts across all consumers and registered ESP32 devices."""
    devices = Device.objects.all()
    total_devices = devices.count()
    online_devices = devices.filter(status=Device.Status.ONLINE).count()
    approved_devices = devices.filter(is_industry_approved=True).count()
    supply_enabled_devices = devices.filter(supply_enabled=True).count()

    return {
        "total_consumers": Customer.objects.count(),
        "total_devices": total_devices,
        "online_devices": online_devices,
        "offline_devices": total_devices - online_devices,
        "approved_devices": approved_devices,
        "unapproved_devices": total_devices - approved_devices,
        "pending_approval_devices": devices.filter(
            approval_status=Device.ApprovalStatus.PENDING
        ).count(),
        "rejected_devices": devices.filter(
            approval_status=Device.ApprovalStatus.REJECTED
        ).count(),
        "supply_enabled_devices": supply_enabled_devices,
        "supply_disabled_devices": total_devices - supply_enabled_devices,
    }
