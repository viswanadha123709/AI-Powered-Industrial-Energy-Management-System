from django.db import DatabaseError
from django.utils import timezone
from langchain_core.tools import tool

from apps.consumer_panel.models import (
    Alert,
    Appliance,
    ChannelLiveState,
    DailyEnergySummary,
    Device,
    DeviceCommand,
    DeviceLiveState,
    MonthlyEnergySummary,
)
from apps.consumer_panel.services import validate_channel_for_appliance_command


def _format_value(value, unit=""):
    if value is None:
        return "not reported"
    if unit:
        return f"{value} {unit}"
    return str(value)


def _find_customer_appliances(customer, appliance_name):
    """
    Find appliances owned by the given Customer.
    Checks for an exact (case-insensitive) name match first, then partial matches.
    """
    cleaned_name = (appliance_name or "").strip()
    base_qs = (
        Appliance.objects.filter(customer=customer)
        .select_related("channel", "channel__device", "channel__live_state")
        .order_by("id")
    )

    exact_matches = list(base_qs.filter(name__iexact=cleaned_name))
    if exact_matches:
        return exact_matches

    return list(base_qs.filter(name__icontains=cleaned_name))


def _format_channel_sensor_summary(channel):
    """Return a readable string of the latest sensor values on a channel, if present."""
    live_state = getattr(channel, "live_state", None)
    if live_state is None:
        return "no sensor readings recorded yet"

    return (
        f"voltage={_format_value(live_state.voltage, 'V')}, "
        f"current={_format_value(live_state.current, 'A')}, "
        f"power={_format_value(live_state.power, 'W')}, "
        f"temperature={_format_value(live_state.temperature, 'C')}, "
        f"cumulative_energy={_format_value(live_state.energy, 'kWh')}, "
        f"frequency={_format_value(live_state.frequency, 'Hz')}, "
        f"power_factor={_format_value(live_state.power_factor)}, "
        f"risk={live_state.risk_status}, "
        f"updated_at={live_state.updated_at.isoformat()}"
    )


def _control_appliance(customer, appliance_name, target_command):
    """
    Validate ownership and controllability, then create a pending DeviceCommand.
    Does not change Appliance.power_status until the ESP32 sends an acknowledgement.
    """
    cleaned_name = (appliance_name or "").strip()
    if not cleaned_name:
        return "Please specify the appliance name you want to control."

    try:
        if not Device.objects.filter(customer=customer).exists():
            return "You do not have any registered devices yet."

        matches = _find_customer_appliances(customer, cleaned_name)
    except DatabaseError:
        return "Unable to look up your appliances right now due to a database error."

    if len(matches) == 0:
        return f"No appliance found matching '{cleaned_name}' under your account."

    if len(matches) > 1:
        names = []
        for item in matches:
            names.append(item.name)
        return (
            f"Multiple appliances matched '{cleaned_name}': {', '.join(names)}. "
            "Please specify the exact appliance name."
        )

    appliance = matches[0]
    channel = appliance.channel

    is_valid, error_message = validate_channel_for_appliance_command(channel, customer)
    if not is_valid:
        return error_message

    try:
        command_obj = DeviceCommand.objects.create(
            channel=channel,
            command=target_command,
            status=DeviceCommand.Status.PENDING,
        )
    except DatabaseError:
        return (
            f"Failed to create the '{target_command.upper()}' command for '{appliance.name}' "
            "due to a database error. Please try again later."
        )

    return (
        f"A '{target_command.upper()}' command has been queued for '{appliance.name}' "
        f"(command_id: {command_obj.command_id}, status: {command_obj.status}). "
        f"Current confirmed power status is still '{appliance.power_status}'. "
        "It is awaiting ESP32 acknowledgement."
    )


def create_consumer_tools(customer):
    """
    Create LangChain tools locked to the authenticated Customer.
    The AI model cannot supply or override customer identity.
    """

    @tool
    def get_appliances() -> str:
        """List all appliances registered under the logged-in customer's account with cumulative kWh."""
        try:
            has_devices = Device.objects.filter(customer=customer).exists()
            if not has_devices:
                return "You do not have any registered devices yet."

            appliances = list(
                Appliance.objects.filter(customer=customer)
                .select_related("channel", "channel__device", "channel__live_state")
                .order_by("id")
            )
        except DatabaseError:
            return "Unable to retrieve your appliances right now due to a database error."

        if not appliances:
            return "You have registered devices, but no appliances are assigned yet."

        lines = []
        for item in appliances:
            device = item.channel.device
            live = getattr(item.channel, "live_state", None)
            energy_val = live.energy if live is not None else None
            controllable_text = "controllable" if item.is_controllable else "monitor-only"
            supply_text = "supply_enabled" if device.supply_enabled else "supply_disabled"
            lines.append(
                f"- {item.name} (type: {item.appliance_type}, "
                f"device: {device.device_id} [{device.status}, approval={device.approval_status}, {supply_text}], "
                f"channel: {item.channel.channel_id}, "
                f"rated_power: {_format_value(item.rated_power, 'W')}, "
                f"cumulative_energy: {_format_value(energy_val, 'kWh')}, "
                f"power_status: {item.power_status}, {controllable_text})"
            )
        return "\n".join(lines)

    @tool
    def get_appliance_status(appliance_name: str) -> str:
        """Check the current confirmed power status (ON, OFF, or UNKNOWN), cumulative kWh, and latest sensor readings of a customer's appliance."""
        cleaned_name = (appliance_name or "").strip()
        if not cleaned_name:
            return "Please provide an appliance name to check."

        try:
            if not Device.objects.filter(customer=customer).exists():
                return "You do not have any registered devices yet."

            matches = _find_customer_appliances(customer, cleaned_name)
        except DatabaseError:
            return "Unable to check appliance status right now due to a database error."

        if not matches:
            return f"No appliance found matching '{cleaned_name}' under your account."

        lines = []
        for item in matches:
            device = item.channel.device
            sensor_summary = _format_channel_sensor_summary(item.channel)
            supply_text = "enabled" if device.supply_enabled else "disabled"
            lines.append(
                f"- {item.name}: power_status is {item.power_status.upper()}, "
                f"device {device.device_id} is {device.status} "
                f"(approval={device.approval_status}, supply={supply_text}), "
                f"channel {item.channel.channel_id} is "
                f"{'active' if item.channel.is_active else 'inactive'}, "
                f"latest readings: {sensor_summary}."
            )
        return "\n".join(lines)

    @tool
    def get_live_readings(appliance_name: str = "") -> str:
        """Retrieve latest main home/device connection readings and individual channel readings (cumulative kWh, V, A, W, PF, temp)."""
        cleaned_name = (appliance_name or "").strip()

        try:
            if not Device.objects.filter(customer=customer).exists():
                return "You do not have any registered devices yet."

            device_states = list(
                DeviceLiveState.objects.filter(device__customer=customer)
                .select_related("device")
                .order_by("-updated_at")
            )

            queryset = (
                ChannelLiveState.objects.filter(channel__device__customer=customer)
                .select_related("channel", "channel__device", "channel__appliance")
                .order_by("-updated_at")
            )

            if cleaned_name:
                exact_qs = queryset.filter(channel__appliance__name__iexact=cleaned_name)
                live_states = list(exact_qs) if exact_qs.exists() else list(
                    queryset.filter(channel__appliance__name__icontains=cleaned_name)
                )
            else:
                live_states = list(queryset)
        except DatabaseError:
            return "Unable to retrieve live sensor readings right now due to a database error."

        lines = []
        if not cleaned_name and device_states:
            lines.append("Main Connection Meters (DeviceLiveState):")
            for d_state in device_states:
                dev = d_state.device
                lines.append(
                    f"- Main Device {dev.device_id} ('{dev.name}') [{dev.status}]: "
                    f"cumulative_energy={_format_value(d_state.energy, 'kWh')}, "
                    f"voltage={_format_value(d_state.voltage, 'V')}, "
                    f"current={_format_value(d_state.current, 'A')}, "
                    f"power={_format_value(d_state.power, 'W')}, "
                    f"power_factor={_format_value(d_state.power_factor)}, "
                    f"generation={d_state.meter_generation}, "
                    f"updated_at={d_state.updated_at.isoformat()}"
                )

        if live_states:
            lines.append("Individual Channel / Appliance Meters (ChannelLiveState):")
            for state in live_states:
                channel = state.channel
                device = channel.device
                appliance = getattr(channel, "appliance", None)
                if appliance is not None:
                    label = f"{appliance.name} ({channel.channel_id})"
                else:
                    label = f"{channel.name} ({channel.channel_id})"

                lines.append(
                    f"- {label} on {device.device_id} [{device.status}]: "
                    f"{_format_channel_sensor_summary(channel)}"
                )

        if not lines:
            if cleaned_name:
                return f"No live sensor readings found for '{cleaned_name}'."
            return "No live sensor readings are available yet."

        return "\n".join(lines)

    @tool
    def get_daily_usage() -> str:
        """Report legacy daily summary if recorded, and explain that live energy now uses hardware cumulative kWh."""
        today = timezone.localdate()

        try:
            if not Device.objects.filter(customer=customer).exists():
                return "You do not have any registered devices yet."

            summary = DailyEnergySummary.objects.filter(
                customer=customer,
                date=today,
            ).first()
            main_states = list(
                DeviceLiveState.objects.filter(device__customer=customer)
                .select_related("device")
                .order_by("id")
            )
        except DatabaseError:
            return "Unable to retrieve energy information right now due to a database error."

        notes = [
            "Daily consumption is no longer calculated from raw readings in Django. "
            "Hardware meters maintain cumulative energy (kWh) at two independent levels: "
            "main home/device connection and individual appliances."
        ]
        if summary is not None:
            notes.append(
                f"Legacy stored daily summary for {today.isoformat()}: {summary.total_energy} kWh."
            )
        if main_states:
            for d_state in main_states:
                notes.append(
                    f"Main device {d_state.device.device_id} cumulative meter reading: "
                    f"{_format_value(d_state.energy, 'kWh')} (not a single-day total)."
                )
        return " ".join(notes)

    @tool
    def get_monthly_usage() -> str:
        """Report legacy monthly summary if recorded, and explain that live energy now uses hardware cumulative kWh."""
        today = timezone.localdate()
        if today.month == 1:
            prev_month = 12
            prev_year = today.year - 1
        else:
            prev_month = today.month - 1
            prev_year = today.year

        try:
            if not Device.objects.filter(customer=customer).exists():
                return "You do not have any registered devices yet."

            current_summary = MonthlyEnergySummary.objects.filter(
                customer=customer,
                month=today.month,
                year=today.year,
            ).first()
            previous_summary = MonthlyEnergySummary.objects.filter(
                customer=customer,
                month=prev_month,
                year=prev_year,
            ).first()
        except DatabaseError:
            return "Unable to retrieve monthly energy information right now due to a database error."

        notes = [
            "Monthly consumption is no longer calculated from raw readings in Django; "
            "live monitoring tracks hardware-reported cumulative kWh on main devices and channels."
        ]
        if current_summary is not None:
            notes.append(
                f"Legacy stored monthly summary ({today.year}-{today.month:02d}): "
                f"{current_summary.total_energy} kWh."
            )
        if previous_summary is not None:
            notes.append(
                f"Legacy previous month ({prev_year}-{prev_month:02d}): "
                f"{previous_summary.total_energy} kWh."
            )
        return " ".join(notes)

    @tool
    def get_alerts() -> str:
        """Retrieve the latest alerts and fault details for the logged-in customer."""
        try:
            alerts = list(
                Alert.objects.filter(customer=customer)
                .select_related(
                    "fault",
                    "fault__channel",
                    "fault__channel__appliance",
                    "fault__channel__live_state",
                )
                .order_by("-created_at")[:10]
            )
        except DatabaseError:
            return "Unable to retrieve your alerts right now due to a database error."

        if not alerts:
            return "You currently have no alerts."

        lines = []
        for alert in alerts:
            fault = alert.fault
            read_label = "read" if alert.is_read else "unread"
            appliance_label = "unknown appliance"
            risk_label = ""

            if fault.channel is not None:
                appliance = getattr(fault.channel, "appliance", None)
                if appliance is not None:
                    appliance_label = appliance.name
                else:
                    appliance_label = fault.channel.channel_id

                live_state = getattr(fault.channel, "live_state", None)
                if live_state is not None:
                    risk_label = f", risk={live_state.risk_status}"

            lines.append(
                f"- [{read_label}] {fault.fault_type} on {appliance_label}: "
                f"{alert.message} "
                f"(measured={_format_value(fault.measured_value)}, "
                f"threshold={_format_value(fault.threshold_value)}, "
                f"status={fault.status}{risk_label}, "
                f"detected_at={fault.detected_at.isoformat()})"
            )
        return "\n".join(lines)

    @tool
    def turn_on_appliance(appliance_name: str) -> str:
        """Send an ON control command for one of the customer's controllable appliances."""
        return _control_appliance(customer, appliance_name, DeviceCommand.Command.ON)

    @tool
    def turn_off_appliance(appliance_name: str) -> str:
        """Send an OFF control command for one of the customer's controllable appliances."""
        return _control_appliance(customer, appliance_name, DeviceCommand.Command.OFF)

    return [
        get_appliances,
        get_appliance_status,
        get_live_readings,
        get_daily_usage,
        get_monthly_usage,
        get_alerts,
        turn_on_appliance,
        turn_off_appliance,
    ]
