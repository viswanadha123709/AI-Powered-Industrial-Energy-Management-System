from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone
from langchain_core.tools import tool

from apps.accounts.models import Customer
from apps.consumer_panel.models import (
    ChannelLiveState,
    DailyEnergySummary,
    Device,
    DeviceCommand,
    MonthlyEnergySummary,
)
from apps.producer_panel.models import Battery, Producer
from apps.producer_panel.services import (
    approve_device_for_industry,
    issue_device_supply_command,
    reject_device_for_industry,
)


def _format_value(value, unit=""):
    if value is None:
        return "not reported"
    if unit:
        return f"{value} {unit}"
    return str(value)


def _find_device_by_identifier(device_identifier):
    cleaned = (device_identifier or "").strip()
    if not cleaned:
        return None
    return (
        Device.objects.filter(
            Q(device_id__iexact=cleaned) | Q(name__iexact=cleaned)
        )
        .select_related("customer__user")
        .prefetch_related("channels__live_state", "channels__appliance")
        .first()
    )


def create_industry_tools(industry):
    """
    Create LangChain tools locked to the central Industry/Producer authority.
    Provides system-wide monitoring, device approval/rejection, and device-level
    STOP/RESTORE control—never individual appliance ON/OFF control.
    """

    @tool
    def get_all_consumers() -> str:
        """List all registered consumers with their email, device counts, and energy summaries."""
        try:
            customers = list(
                Customer.objects.select_related("user")
                .prefetch_related("devices")
                .order_by("id")
            )
            if not customers:
                return "No consumers are registered in IEMS yet."

            today = timezone.localdate()
            lines = []
            for cust in customers:
                devices = list(cust.devices.all())
                online_count = sum(
                    1 for d in devices if d.status == Device.Status.ONLINE
                )
                daily = DailyEnergySummary.objects.filter(
                    customer=cust, date=today
                ).first()
                monthly = MonthlyEnergySummary.objects.filter(
                    customer=cust, month=today.month, year=today.year
                ).first()
                daily_kwh = daily.total_energy if daily is not None else 0.0
                monthly_kwh = monthly.total_energy if monthly is not None else 0.0
                lines.append(
                    f"- {cust.user.first_name or cust.user.email} "
                    f"(id={cust.id}, email={cust.user.email}, "
                    f"devices={len(devices)}, online={online_count}, "
                    f"today={daily_kwh} kWh, month={monthly_kwh} kWh)"
                )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve consumer records right now due to a database error."

    @tool
    def get_consumer_devices(customer_query: str) -> str:
        """List all ESP32 devices belonging to a specific consumer by name or email."""
        cleaned = (customer_query or "").strip()
        if not cleaned:
            return "Please provide the consumer's name or email address."

        try:
            customers = list(
                Customer.objects.filter(
                    Q(user__email__icontains=cleaned)
                    | Q(user__first_name__icontains=cleaned)
                )
                .select_related("user")
                .prefetch_related("devices")
            )
            if not customers:
                return f"No consumer found matching '{cleaned}'."

            lines = []
            for cust in customers:
                devices = list(cust.devices.all().order_by("id"))
                if not devices:
                    lines.append(
                        f"- {cust.user.first_name} ({cust.user.email}): no registered devices."
                    )
                    continue
                for dev in devices:
                    supply = "enabled" if dev.supply_enabled else "disabled"
                    lines.append(
                        f"- {cust.user.first_name} ({cust.user.email}) -> "
                        f"{dev.device_id} '{dev.name}' [status={dev.status}, "
                        f"approval={dev.approval_status}, supply={supply}, "
                        f"power_status={dev.power_status}]"
                    )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve consumer devices due to a database error."

    @tool
    def get_all_devices() -> str:
        """List all ESP32 devices registered across IEMS with consumer owner, approval, supply, and live power."""
        try:
            devices = list(
                Device.objects.select_related("customer__user")
                .prefetch_related("channels__live_state")
                .order_by("id")
            )
            if not devices:
                return "No ESP32 devices are registered in IEMS yet."

            lines = []
            for dev in devices:
                total_power = 0.0
                has_power = False
                for ch in dev.channels.all():
                    live = getattr(ch, "live_state", None)
                    if live is not None and live.power is not None:
                        total_power += live.power
                        has_power = True

                power_text = f"{round(total_power, 2)} W" if has_power else "not reported"
                supply_text = "enabled" if dev.supply_enabled else "disabled"
                lines.append(
                    f"- {dev.device_id} '{dev.name}' | owner: {dev.customer.user.first_name} "
                    f"({dev.customer.user.email}) | status={dev.status} | "
                    f"approval={dev.approval_status} | supply={supply_text} | "
                    f"power_status={dev.power_status} | live_power={power_text}"
                )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve devices due to a database error."

    @tool
    def get_device_details(device_id: str) -> str:
        """Get complete details for a device (device info, owner consumer info, channels, appliances, and live readings)."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            supply_text = "enabled" if device.supply_enabled else "disabled"
            lines = [
                f"Device: {device.device_id} ('{device.name}')",
                f"Consumer: {device.customer.user.first_name} ({device.customer.user.email})",
                f"Status: {device.status} | Approval: {device.approval_status} | "
                f"Supply: {supply_text} | Confirmed Power: {device.power_status}",
                f"Last Seen: {device.last_seen_at.isoformat() if device.last_seen_at else 'never'}",
            ]

            channels = list(device.channels.all().order_by("channel_number", "id"))
            if not channels:
                lines.append("Channels: none registered.")
            else:
                lines.append("Channels & Connected Appliances (read-only):")
                for ch in channels:
                    appliance = getattr(ch, "appliance", None)
                    app_text = (
                        f"{appliance.name} ({appliance.appliance_type}, "
                        f"power_status={appliance.power_status})"
                        if appliance is not None
                        else "no appliance"
                    )
                    live = getattr(ch, "live_state", None)
                    live_text = (
                        f"V={_format_value(live.voltage, 'V')}, "
                        f"I={_format_value(live.current, 'A')}, "
                        f"P={_format_value(live.power, 'W')}, "
                        f"E={_format_value(live.energy, 'kWh')}"
                        if live is not None
                        else "no readings"
                    )
                    lines.append(f"  - {ch.channel_id} ({ch.name}): {app_text} | {live_text}")

            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve device details due to a database error."

    @tool
    def get_device_status(device_id: str) -> str:
        """Check a device's online/offline status, approval status, supply status, and latest device command acknowledgement."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            latest_cmd = (
                DeviceCommand.objects.filter(device=device, channel__isnull=True)
                .order_by("-created_at", "-id")
                .first()
            )
            cmd_text = (
                f"latest command={latest_cmd.command.upper()} "
                f"(status={latest_cmd.status}, msg='{latest_cmd.response_message or 'none'}')"
                if latest_cmd is not None
                else "no device-level commands sent"
            )
            supply_text = "enabled" if device.supply_enabled else "disabled"
            return (
                f"{device.device_id} ('{device.name}', owner={device.customer.user.email}): "
                f"connection={device.status}, approval={device.approval_status}, "
                f"supply_enabled={device.supply_enabled} ({supply_text}), "
                f"confirmed_power_status={device.power_status}; {cmd_text}."
            )
        except DatabaseError:
            return "Unable to check device status due to a database error."

    @tool
    def get_device_live_readings(device_id: str = "") -> str:
        """Retrieve latest live sensor readings (voltage, current, power, energy, temperature) for a device or all devices."""
        try:
            qs = (
                ChannelLiveState.objects.select_related(
                    "channel", "channel__device", "channel__device__customer__user"
                )
                .order_by("-updated_at")
            )
            cleaned = (device_id or "").strip()
            if cleaned:
                qs = qs.filter(
                    Q(channel__device__device_id__iexact=cleaned)
                    | Q(channel__device__name__iexact=cleaned)
                )

            states = list(qs)
            if not states:
                return (
                    f"No live sensor readings found for '{cleaned}'."
                    if cleaned
                    else "No live sensor readings are available in IEMS yet."
                )

            lines = []
            for state in states:
                dev = state.channel.device
                lines.append(
                    f"- {dev.device_id} / {state.channel.channel_id} "
                    f"(owner={dev.customer.user.email}): "
                    f"voltage={_format_value(state.voltage, 'V')}, "
                    f"current={_format_value(state.current, 'A')}, "
                    f"power={_format_value(state.power, 'W')}, "
                    f"energy={_format_value(state.energy, 'kWh')}, "
                    f"temperature={_format_value(state.temperature, 'C')}, "
                    f"risk={state.risk_status}, updated_at={state.updated_at.isoformat()}"
                )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve live readings due to a database error."

    @tool
    def get_device_appliances(device_id: str) -> str:
        """List connected appliances on a device for read-only Industry monitoring."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            lines = []
            for ch in device.channels.all().order_by("channel_number", "id"):
                appliance = getattr(ch, "appliance", None)
                if appliance is not None:
                    lines.append(
                        f"- {appliance.name} ({appliance.appliance_type}) on {ch.channel_id}: "
                        f"rated_power={_format_value(appliance.rated_power, 'W')}, "
                        f"power_status={appliance.power_status} (monitor-only for Industry)"
                    )
            if not lines:
                return f"Device '{device.device_id}' has no connected appliances."
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve device appliances due to a database error."

    @tool
    def get_unapproved_devices() -> str:
        """List all devices waiting for Industry approval or currently rejected."""
        try:
            devices = list(
                Device.objects.filter(is_industry_approved=False)
                .select_related("customer__user")
                .order_by("id")
            )
            if not devices:
                return "All registered devices are currently approved by the Industry."

            lines = []
            for dev in devices:
                lines.append(
                    f"- {dev.device_id} '{dev.name}' | owner: {dev.customer.user.first_name} "
                    f"({dev.customer.user.email}) | approval_status={dev.approval_status}"
                )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve unapproved devices due to a database error."

    @tool
    def approve_device(device_id: str) -> str:
        """Approve a consumer's ESP32 device so it becomes authorized to operate."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."
            if device.is_industry_approved:
                return f"Device '{device.device_id}' is already approved."

            approve_device_for_industry(device, industry)
            return (
                f"Device '{device.device_id}' ('{device.name}', owner={device.customer.user.email}) "
                f"has been APPROVED by the Industry at {device.approved_at.isoformat()}."
            )
        except DatabaseError:
            return "Failed to approve device due to a database error."

    @tool
    def reject_device(device_id: str) -> str:
        """Reject a consumer's ESP32 device so it cannot operate."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            reject_device_for_industry(device, industry)
            return (
                f"Device '{device.device_id}' ('{device.name}', owner={device.customer.user.email}) "
                "has been marked as REJECTED and cannot operate."
            )
        except DatabaseError:
            return "Failed to reject device due to a database error."

    @tool
    def stop_device(device_id: str) -> str:
        """Send a device-level STOP command to disable power supply to an entire approved ESP32 device."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            command_obj, error = issue_device_supply_command(
                device, DeviceCommand.Command.OFF
            )
            if error is not None:
                return error

            return (
                f"Device-level STOP command queued for '{device.device_id}' "
                f"(command_id={command_obj.command_id}, status={command_obj.status}). "
                f"Current supply_enabled is still {device.supply_enabled} until the ESP32 acknowledges."
            )
        except DatabaseError:
            return "Failed to queue STOP command due to a database error."

    @tool
    def restore_device(device_id: str) -> str:
        """Send a device-level RESTORE command to re-enable power supply to an entire approved ESP32 device."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            command_obj, error = issue_device_supply_command(
                device, DeviceCommand.Command.ON
            )
            if error is not None:
                return error

            return (
                f"Device-level RESTORE command queued for '{device.device_id}' "
                f"(command_id={command_obj.command_id}, status={command_obj.status}). "
                f"Current supply_enabled is still {device.supply_enabled} until the ESP32 acknowledges."
            )
        except DatabaseError:
            return "Failed to queue RESTORE command due to a database error."

    @tool
    def get_battery_status() -> str:
        """Retrieve live battery storage metrics (SOC %, stored energy, voltage, current, power, status)."""
        try:
            producer = Producer.objects.filter(industry=industry).first()
            if producer is None:
                return "No Producer battery storage profile exists yet."

            batteries = list(
                Battery.objects.filter(producer=producer)
                .prefetch_related("readings")
                .order_by("id")
            )
            if not batteries:
                return "No batteries are registered under this Industry yet."

            lines = []
            for bat in batteries:
                reading = bat.readings.order_by("-created_at", "-id").first()
                state_text = "active" if bat.is_active else "inactive"
                if reading is None:
                    lines.append(
                        f"- {bat.name} ({state_text}, capacity={bat.capacity} kWh): no readings recorded yet."
                    )
                else:
                    lines.append(
                        f"- {bat.name} ({state_text}, capacity={bat.capacity} kWh): "
                        f"SOC={reading.battery_percentage}%, stored={reading.stored_energy} kWh, "
                        f"voltage={reading.voltage} V, current={reading.current} A, "
                        f"power={reading.power} kW, status={reading.status}, "
                        f"updated_at={reading.created_at.isoformat()}"
                    )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve battery status due to a database error."

    return [
        get_all_consumers,
        get_consumer_devices,
        get_all_devices,
        get_device_details,
        get_device_status,
        get_device_live_readings,
        get_device_appliances,
        get_unapproved_devices,
        approve_device,
        reject_device,
        stop_device,
        restore_device,
        get_battery_status,
    ]
