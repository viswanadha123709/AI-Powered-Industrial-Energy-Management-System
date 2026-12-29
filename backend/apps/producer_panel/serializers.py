import math

from rest_framework import serializers

from apps.accounts.models import Customer
from apps.consumer_panel.models import (
    ChannelLiveState,
    Device,
    DeviceCommand,
)

from .models import Battery, BatteryReading, Producer


def validate_non_negative_finite(value, field_label):
    """Ensure a sensor or capacity number is finite and not negative."""
    if value is None:
        return value
    if not math.isfinite(value):
        raise serializers.ValidationError(f"{field_label} must be a finite number.")
    if value < 0:
        raise serializers.ValidationError(f"{field_label} cannot be negative.")
    return value


def _serialize_device_live_state(device):
    """Serialize main connection DeviceLiveState without falling back to channel sums."""
    live = getattr(device, "live_state", None)
    if live is None:
        return None
    return {
        "voltage": live.voltage,
        "current": live.current,
        "power": live.power,
        "energy": live.energy,
        "power_factor": live.power_factor,
        "meter_generation": live.meter_generation,
        "last_sequence_number": live.last_sequence_number,
        "last_reading_at": live.last_reading_at,
        "updated_at": live.updated_at,
    }


def _sum_customer_main_energy(customer):
    """Return sum of cumulative main-meter DeviceLiveState energy across a customer's devices."""
    total = 0.0
    has_meter = False
    for dev in customer.devices.all():
        live = getattr(dev, "live_state", None)
        if live is not None and live.energy is not None:
            total += live.energy
            has_meter = True
    return round(total, 4) if has_meter else None


def _sum_customer_channel_energy(customer):
    """Return sum of cumulative ChannelLiveState energy across a customer's monitored channels."""
    states = ChannelLiveState.objects.filter(
        channel__device__customer=customer,
        energy__isnull=False,
    )
    total = 0.0
    has_meter = False
    for state in states:
        total += state.energy
        has_meter = True
    return round(total, 4) if has_meter else None


class ProducerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Producer
        fields = [
            "id",
            "industry",
            "name",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "industry",
            "created_at",
        ]


class BatteryReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = BatteryReading
        fields = [
            "id",
            "battery",
            "voltage",
            "current",
            "power",
            "battery_percentage",
            "stored_energy",
            "status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
        ]

    def validate_battery_percentage(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError(
                "Battery percentage must be a finite number."
            )
        if value < 0 or value > 100:
            raise serializers.ValidationError(
                "Battery percentage must be between 0 and 100."
            )
        return value

    def validate(self, attrs):
        numeric_fields = [
            ("voltage", "Voltage"),
            ("current", "Current"),
            ("power", "Power"),
            ("stored_energy", "Stored energy"),
        ]
        for field_name, label in numeric_fields:
            if field_name in attrs:
                validate_non_negative_finite(attrs[field_name], label)
        return attrs


class BatterySerializer(serializers.ModelSerializer):
    latest_reading = serializers.SerializerMethodField()

    class Meta:
        model = Battery
        fields = [
            "id",
            "producer",
            "name",
            "capacity",
            "is_active",
            "latest_reading",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "producer",
            "latest_reading",
            "created_at",
        ]

    def validate_capacity(self, value):
        return validate_non_negative_finite(value, "Capacity")

    def get_latest_reading(self, obj):
        reading = obj.readings.order_by("-created_at", "-id").first()
        if reading is None:
            return None
        return BatteryReadingSerializer(reading).data


class IndustryDeviceCommandSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceCommand
        fields = [
            "id",
            "command_id",
            "device",
            "command",
            "status",
            "response_message",
            "created_at",
            "completed_at",
        ]
        read_only_fields = [
            "id",
            "command_id",
            "device",
            "command",
            "status",
            "response_message",
            "created_at",
            "completed_at",
        ]


class DevicePowerControlSerializer(serializers.Serializer):
    command = serializers.ChoiceField(
        choices=[
            DeviceCommand.Command.ON,
            DeviceCommand.Command.OFF,
            "stop",
            "restore",
        ]
    )


class IndustryConsumerSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.first_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    device_count = serializers.SerializerMethodField()
    online_device_count = serializers.SerializerMethodField()
    approved_device_count = serializers.SerializerMethodField()
    main_device_energy_kwh = serializers.SerializerMethodField()
    channel_energy_kwh = serializers.SerializerMethodField()
    devices = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "email",
            "age",
            "created_at",
            "device_count",
            "online_device_count",
            "approved_device_count",
            "main_device_energy_kwh",
            "channel_energy_kwh",
            "devices",
        ]
        read_only_fields = fields

    def get_device_count(self, obj):
        return obj.devices.count()

    def get_online_device_count(self, obj):
        return obj.devices.filter(status=Device.Status.ONLINE).count()

    def get_approved_device_count(self, obj):
        return obj.devices.filter(is_industry_approved=True).count()

    def get_main_device_energy_kwh(self, obj):
        return _sum_customer_main_energy(obj)

    def get_channel_energy_kwh(self, obj):
        return _sum_customer_channel_energy(obj)

    def get_devices(self, obj):
        items = []
        for dev in obj.devices.all().order_by("id"):
            main_live = getattr(dev, "live_state", None)
            items.append(
                {
                    "id": dev.id,
                    "device_id": dev.device_id,
                    "name": dev.name,
                    "status": dev.status,
                    "power_status": dev.power_status,
                    "approval_status": dev.approval_status,
                    "is_industry_approved": dev.is_industry_approved,
                    "supply_enabled": dev.supply_enabled,
                    "main_energy_kwh": main_live.energy if main_live is not None else None,
                    "last_seen_at": dev.last_seen_at,
                }
            )
        return items


class IndustryDeviceSerializer(serializers.ModelSerializer):
    customer_id = serializers.IntegerField(source="customer.id", read_only=True)
    customer_name = serializers.CharField(
        source="customer.user.first_name",
        read_only=True,
    )
    customer_email = serializers.EmailField(
        source="customer.user.email",
        read_only=True,
    )
    main_live_state = serializers.SerializerMethodField()
    total_channel_energy = serializers.SerializerMethodField()
    latest_reading = serializers.SerializerMethodField()
    latest_command = serializers.SerializerMethodField()
    channel_count = serializers.SerializerMethodField()
    appliance_count = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            "id",
            "device_id",
            "name",
            "customer_id",
            "customer_name",
            "customer_email",
            "status",
            "power_status",
            "approval_status",
            "is_industry_approved",
            "approved_at",
            "supply_enabled",
            "last_seen_at",
            "channel_count",
            "appliance_count",
            "main_live_state",
            "total_channel_energy",
            "latest_reading",
            "latest_command",
            "created_at",
        ]
        read_only_fields = fields

    def get_channel_count(self, obj):
        return obj.channels.count()

    def get_appliance_count(self, obj):
        count = 0
        for ch in obj.channels.all():
            if getattr(ch, "appliance", None) is not None:
                count += 1
        return count

    def get_main_live_state(self, obj):
        return _serialize_device_live_state(obj)

    def get_total_channel_energy(self, obj):
        total = 0.0
        has_energy = False
        for ch in obj.channels.all():
            live = getattr(ch, "live_state", None)
            if live is not None and live.energy is not None:
                total += live.energy
                has_energy = True
        return round(total, 4) if has_energy else None

    def get_latest_reading(self, obj):
        # Prefer the main connection live state when available, or fall back to channel live state.
        main = _serialize_device_live_state(obj)
        if main is not None:
            return {
                "channel_id": "MAIN",
                "voltage": main["voltage"],
                "current": main["current"],
                "power": main["power"],
                "energy": main["energy"],
                "temperature": None,
                "frequency": None,
                "power_factor": main["power_factor"],
                "risk_status": "normal",
                "updated_at": main["updated_at"],
            }

        live = (
            ChannelLiveState.objects.filter(channel__device=obj)
            .select_related("channel")
            .order_by("-updated_at")
            .first()
        )
        if live is None:
            return None
        return {
            "channel_id": live.channel.channel_id,
            "voltage": live.voltage,
            "current": live.current,
            "power": live.power,
            "energy": live.energy,
            "temperature": live.temperature,
            "frequency": live.frequency,
            "power_factor": live.power_factor,
            "risk_status": live.risk_status,
            "updated_at": live.updated_at,
        }

    def get_latest_command(self, obj):
        cmd = (
            DeviceCommand.objects.filter(device=obj, channel__isnull=True)
            .order_by("-created_at", "-id")
            .first()
        )
        if cmd is None:
            return None
        return IndustryDeviceCommandSerializer(cmd).data


class IndustryDeviceDetailSerializer(IndustryDeviceSerializer):
    consumer = serializers.SerializerMethodField()
    device_live_state = serializers.SerializerMethodField()
    channels = serializers.SerializerMethodField()
    recent_commands = serializers.SerializerMethodField()
    total_live_power = serializers.SerializerMethodField()

    class Meta(IndustryDeviceSerializer.Meta):
        fields = IndustryDeviceSerializer.Meta.fields + [
            "consumer",
            "device_live_state",
            "channels",
            "recent_commands",
            "total_live_power",
        ]
        read_only_fields = fields

    def get_consumer(self, obj):
        customer = obj.customer
        return {
            "id": customer.id,
            "name": customer.user.first_name,
            "email": customer.user.email,
            "age": customer.age,
            "created_at": customer.created_at,
            "main_device_energy_kwh": _sum_customer_main_energy(customer),
            "channel_energy_kwh": _sum_customer_channel_energy(customer),
        }

    def get_device_live_state(self, obj):
        return _serialize_device_live_state(obj)

    def get_channels(self, obj):
        result = []
        for ch in obj.channels.all().order_by("channel_number", "id"):
            live = getattr(ch, "live_state", None)
            appliance = getattr(ch, "appliance", None)
            result.append(
                {
                    "id": ch.id,
                    "channel_id": ch.channel_id,
                    "channel_number": ch.channel_number,
                    "name": ch.name,
                    "is_active": ch.is_active,
                    "live_state": (
                        {
                            "voltage": live.voltage,
                            "current": live.current,
                            "power": live.power,
                            "energy": live.energy,
                            "temperature": live.temperature,
                            "frequency": live.frequency,
                            "power_factor": live.power_factor,
                            "risk_status": live.risk_status,
                            "meter_generation": live.meter_generation,
                            "last_reading_at": live.last_reading_at,
                            "updated_at": live.updated_at,
                        }
                        if live is not None
                        else None
                    ),
                    "appliance": (
                        {
                            "id": appliance.id,
                            "name": appliance.name,
                            "appliance_type": appliance.appliance_type,
                            "rated_power": appliance.rated_power,
                            "is_controllable": appliance.is_controllable,
                            "power_status": appliance.power_status,
                        }
                        if appliance is not None
                        else None
                    ),
                }
            )
        return result

    def get_recent_commands(self, obj):
        cmds = DeviceCommand.objects.filter(device=obj, channel__isnull=True).order_by(
            "-created_at", "-id"
        )[:5]
        return IndustryDeviceCommandSerializer(cmds, many=True).data

    def get_total_live_power(self, obj):
        # Prefer the main meter power if reported; otherwise sum monitored channels.
        main = getattr(obj, "live_state", None)
        if main is not None and main.power is not None:
            return main.power

        total = 0.0
        has_power = False
        for ch in obj.channels.all():
            live = getattr(ch, "live_state", None)
            if live is not None and live.power is not None:
                total += live.power
                has_power = True
        return round(total, 3) if has_power else None
