from django.db import DatabaseError
from django.db.models import Q
from langchain_core.tools import tool

from apps.accounts.models import Customer
from apps.consumer_panel.models import (
    ChannelLiveState,
    Device,
    DeviceCommand,
    DeviceLiveState,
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
        .select_related("customer__user", "live_state")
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
        """List all registered consumers with their email, device counts, and cumulative main/channel kWh."""
        try:
            customers = list(
                Customer.objects.select_related("user")
                .prefetch_related("devices__live_state")
                .order_by("id")
            )
            if not customers:
                return "No consumers are registered in IEMS yet."

            lines = []
            for cust in customers:
                devices = list(cust.devices.all())
                online_count = sum(
                    1 for d in devices if d.status == Device.Status.ONLINE
                )
                main_total = 0.0
                has_main = False
                for dev in devices:
                    main_live = getattr(dev, "live_state", None)
                    if main_live is not None and main_live.energy is not None:
                        main_total += main_live.energy
                        has_main = True

                ch_states = ChannelLiveState.objects.filter(
                    channel__device__customer=cust,
                    energy__isnull=False,
                )
                ch_total = round(sum(s.energy for s in ch_states), 4) if ch_states else None
                main_text = f"{round(main_total, 4)} kWh" if has_main else "not reported"
                ch_text = f"{ch_total} kWh" if ch_total is not None else "not reported"

                lines.append(
                    f"- {cust.user.first_name or cust.user.email} "
                    f"(id={cust.id}, email={cust.user.email}, "
                    f"devices={len(devices)}, online={online_count}, "
                    f"main_cumulative_energy={main_text}, channel_cumulative_energy={ch_text})"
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
                .prefetch_related("devices__live_state")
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
                    main_live = getattr(dev, "live_state", None)
                    main_kwh = (
                        _format_value(main_live.energy, "kWh")
                        if main_live is not None
                        else "not reported"
                    )
                    lines.append(
                        f"- {cust.user.first_name} ({cust.user.email}) -> "
                        f"{dev.device_id} '{dev.name}' [status={dev.status}, "
                        f"approval={dev.approval_status}, supply={supply}, "
                        f"power_status={dev.power_status}, main_cumulative_energy={main_kwh}]"
                    )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve consumer devices due to a database error."

    @tool
    def get_all_devices() -> str:
        """List all ESP32 devices registered across IEMS with owner, approval, supply, main energy, and live power."""
        try:
            devices = list(
                Device.objects.select_related("customer__user", "live_state")
                .prefetch_related("channels__live_state")
                .order_by("id")
            )
            if not devices:
                return "No ESP32 devices are registered in IEMS yet."

            lines = []
            for dev in devices:
                main_live = getattr(dev, "live_state", None)
                main_energy = _format_value(main_live.energy, "kWh") if main_live else "not reported"
                main_power = _format_value(main_live.power, "W") if main_live else "not reported"
                supply_text = "enabled" if dev.supply_enabled else "disabled"
                lines.append(
                    f"- {dev.device_id} '{dev.name}' | owner: {dev.customer.user.first_name} "
                    f"({dev.customer.user.email}) | status={dev.status} | "
                    f"approval={dev.approval_status} | supply={supply_text} | "
                    f"power_status={dev.power_status} | main_cumulative_energy={main_energy} | "
                    f"main_power={main_power}"
                )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve devices due to a database error."

    @tool
    def get_device_details(device_id: str) -> str:
        """Get complete details for a device (main connection cumulative kWh, owner consumer info, channels, appliances)."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            supply_text = "enabled" if device.supply_enabled else "disabled"
            main_live = getattr(device, "live_state", None)
            main_text = (
                f"cumulative_energy={_format_value(main_live.energy, 'kWh')}, "
                f"V={_format_value(main_live.voltage, 'V')}, "
                f"I={_format_value(main_live.current, 'A')}, "
                f"P={_format_value(main_live.power, 'W')}, "
                f"PF={_format_value(main_live.power_factor)}, "
                f"generation={main_live.meter_generation}, "
                f"updated_at={main_live.updated_at.isoformat()}"
                if main_live is not None
                else "no main meter readings recorded yet"
            )
            lines = [
                f"Device: {device.device_id} ('{device.name}')",
                f"Consumer: {device.customer.user.first_name} ({device.customer.user.email})",
                f"Status: {device.status} | Approval: {device.approval_status} | "
                f"Supply: {supply_text} | Confirmed Power: {device.power_status}",
                f"Main Connection Meter: {main_text}",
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
                        f"cumulative_energy={_format_value(live.energy, 'kWh')}, "
                        f"V={_format_value(live.voltage, 'V')}, "
                        f"I={_format_value(live.current, 'A')}, "
                        f"P={_format_value(live.power, 'W')}"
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
        """Retrieve latest main device and channel live readings (cumulative kWh, V, A, W, PF, temp)."""
        try:
            cleaned = (device_id or "").strip()
            dev_qs = DeviceLiveState.objects.select_related(
                "device", "device__customer__user"
            ).order_by("-updated_at")
            ch_qs = ChannelLiveState.objects.select_related(
                "channel", "channel__device", "channel__device__customer__user"
            ).order_by("-updated_at")

            if cleaned:
                dev_qs = dev_qs.filter(
                    Q(device__device_id__iexact=cleaned)
                    | Q(device__name__iexact=cleaned)
                )
                ch_qs = ch_qs.filter(
                    Q(channel__device__device_id__iexact=cleaned)
                    | Q(channel__device__name__iexact=cleaned)
                )

            dev_states = list(dev_qs)
            ch_states = list(ch_qs)
            if not dev_states and not ch_states:
                return (
                    f"No live sensor readings found for '{cleaned}'."
                    if cleaned
                    else "No live sensor readings are available in IEMS yet."
                )

            lines = []
            for d_state in dev_states:
                dev = d_state.device
                lines.append(
                    f"- MAIN {dev.device_id} (owner={dev.customer.user.email}): "
                    f"cumulative_energy={_format_value(d_state.energy, 'kWh')}, "
                    f"voltage={_format_value(d_state.voltage, 'V')}, "
                    f"current={_format_value(d_state.current, 'A')}, "
                    f"power={_format_value(d_state.power, 'W')}, "
                    f"power_factor={_format_value(d_state.power_factor)}, "
                    f"generation={d_state.meter_generation}, "
                    f"updated_at={d_state.updated_at.isoformat()}"
                )

            for state in ch_states:
                dev = state.channel.device
                lines.append(
                    f"- {dev.device_id} / {state.channel.channel_id} "
                    f"(owner={dev.customer.user.email}): "
                    f"cumulative_energy={_format_value(state.energy, 'kWh')}, "
                    f"voltage={_format_value(state.voltage, 'V')}, "
                    f"current={_format_value(state.current, 'A')}, "
                    f"power={_format_value(state.power, 'W')}, "
                    f"temperature={_format_value(state.temperature, 'C')}, "
                    f"risk={state.risk_status}, updated_at={state.updated_at.isoformat()}"
                )
            return "\n".join(lines)
        except DatabaseError:
            return "Unable to retrieve live readings due to a database error."

    @tool
    def get_device_appliances(device_id: str) -> str:
        """List connected appliances on a device with cumulative kWh for read-only Industry monitoring."""
        try:
            device = _find_device_by_identifier(device_id)
            if device is None:
                return f"No device found with ID or name '{device_id}'."

            lines = []
            for ch in device.channels.all().order_by("channel_number", "id"):
                appliance = getattr(ch, "appliance", None)
                if appliance is not None:
                    live = getattr(ch, "live_state", None)
                    kwh = _format_value(live.energy, "kWh") if live else "not reported"
                    lines.append(
                        f"- {appliance.name} ({appliance.appliance_type}) on {ch.channel_id}: "
                        f"rated_power={_format_value(appliance.rated_power, 'W')}, "
                        f"cumulative_energy={kwh}, "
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
