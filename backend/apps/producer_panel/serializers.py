import math

from rest_framework import serializers

from apps.consumer_panel.models import ChannelLiveState, Device, DeviceCommand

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
        choices=[DeviceCommand.Command.ON, DeviceCommand.Command.OFF]
    )


class IndustryDeviceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.user.first_name",
        read_only=True,
    )
    customer_email = serializers.EmailField(
        source="customer.user.email",
        read_only=True,
    )
    latest_reading = serializers.SerializerMethodField()
    latest_command = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            "id",
            "device_id",
            "name",
            "customer_name",
            "customer_email",
            "status",
            "power_status",
            "last_seen_at",
            "latest_reading",
            "latest_command",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "device_id",
            "name",
            "customer_name",
            "customer_email",
            "status",
            "power_status",
            "last_seen_at",
            "latest_reading",
            "latest_command",
            "created_at",
        ]

    def get_latest_reading(self, obj):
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
