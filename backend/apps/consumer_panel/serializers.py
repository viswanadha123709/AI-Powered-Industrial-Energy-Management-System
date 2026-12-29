from rest_framework import serializers

from apps.accounts.models import Industry

from .models import (
    Device,
    DeviceChannel,
    Appliance,
    SensorReading,
    ChannelLiveState,
    DeviceLiveState,
    ApplianceThreshold,
    FaultEvent,
    Alert,
    DeviceCommand,
    DailyEnergySummary,
    MonthlyEnergySummary
)


class DeviceSerializer(serializers.ModelSerializer):
    industry_id = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )

    class Meta:
        model = Device
        fields = [
            "id",
            "device_id",
            "name",
            "industry",
            "industry_id",
            "status",
            "power_status",
            "approval_status",
            "is_industry_approved",
            "approved_at",
            "supply_enabled",
            "last_seen_at",
            "created_at"
        ]

        read_only_fields = [
            "industry",
            "status",
            "power_status",
            "approval_status",
            "is_industry_approved",
            "approved_at",
            "supply_enabled",
            "last_seen_at",
            "created_at"
        ]

    def validate(self, attrs):
        raw_industry_id = attrs.pop("industry_id", None)
        if raw_industry_id:
            industry = Industry.objects.filter(
                industry_id=raw_industry_id.strip()
            ).first()
            if not industry:
                raise serializers.ValidationError(
                    {"industry_id": "No industry found with this Industry ID."}
                )
            attrs["industry"] = industry
        return attrs


class DeviceChannelSerializer(serializers.ModelSerializer):

    class Meta:
        model = DeviceChannel
        fields = [
            "id",
            "device",
            "channel_id",
            "channel_number",
            "name",
            "is_active"
        ]


class ApplianceSerializer(serializers.ModelSerializer):

    class Meta:
        model = Appliance
        fields = [
            "id",
            "channel",
            "name",
            "appliance_type",
            "rated_power",
            "is_controllable",
            "power_status",
            "created_at"
        ]

        read_only_fields = [
            "power_status",
            "created_at"
        ]

    def validate_rated_power(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Rated power cannot be negative.")
        return value


class SensorReadingSerializer(serializers.ModelSerializer):

    class Meta:
        model = SensorReading
        fields = [
            "id",
            "channel",
            "voltage",
            "current",
            "power",
            "energy",
            "temperature",
            "frequency",
            "power_factor",
            "extra_data",
            "timestamp",
            "received_at",
        ]
        read_only_fields = [
            "id",
            "channel",
            "voltage",
            "current",
            "power",
            "energy",
            "temperature",
            "frequency",
            "power_factor",
            "extra_data",
            "timestamp",
            "received_at",
        ]


class ChannelLiveStateSerializer(serializers.ModelSerializer):

    class Meta:
        model = ChannelLiveState
        fields = [
            "id",
            "channel",
            "voltage",
            "current",
            "power",
            "energy",
            "temperature",
            "frequency",
            "power_factor",
            "risk_status",
            "meter_generation",
            "last_sequence_number",
            "last_reading_at",
            "updated_at",
        ]
        read_only_fields = fields


class DeviceLiveStateSerializer(serializers.ModelSerializer):

    class Meta:
        model = DeviceLiveState
        fields = [
            "id",
            "device",
            "voltage",
            "current",
            "power",
            "energy",
            "power_factor",
            "meter_generation",
            "last_sequence_number",
            "last_reading_at",
            "updated_at",
        ]
        read_only_fields = fields


class ApplianceThresholdSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApplianceThreshold
        fields = [
            "id",
            "appliance",
            "min_voltage",
            "max_voltage",
            "max_current",
            "max_power",
            "max_temperature",
            "emergency_multiplier",
        ]

    def validate(self, attrs):
        non_negative_fields = [
            "min_voltage",
            "max_voltage",
            "max_current",
            "max_power",
            "max_temperature",
            "emergency_multiplier",
        ]
        for field_name in non_negative_fields:
            value = attrs.get(field_name)
            if value is not None and value < 0:
                label = field_name.replace("_", " ").capitalize()
                raise serializers.ValidationError(
                    {field_name: f"{label} cannot be negative."}
                )
        return attrs


class FaultEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = FaultEvent
        fields = [
            "id",
            "channel",
            "fault_type",
            "description",
            "measured_value",
            "threshold_value",
            "status",
            "detected_at",
        ]
        read_only_fields = [
            "id",
            "channel",
            "fault_type",
            "description",
            "measured_value",
            "threshold_value",
            "status",
            "detected_at",
        ]


class AlertSerializer(serializers.ModelSerializer):

    class Meta:
        model = Alert
        fields = [
            "id",
            "customer",
            "fault",
            "message",
            "is_read",
            "created_at",
        ]
        read_only_fields = ["customer", "fault", "message", "created_at"]


class DeviceCommandSerializer(serializers.ModelSerializer):

    class Meta:
        model = DeviceCommand
        fields = [
            "command_id",
            "channel",
            "command",
            "status",
            "response_message",
            "created_at",
            "completed_at"
        ]

        read_only_fields = [
            "command_id",
            "status",
            "response_message",
            "created_at",
            "completed_at"
        ]


class DailyEnergySummarySerializer(serializers.ModelSerializer):

    class Meta:
        model = DailyEnergySummary
        fields = [
            "id",
            "customer",
            "date",
            "total_energy",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "customer",
            "date",
            "total_energy",
            "updated_at",
        ]


class MonthlyEnergySummarySerializer(serializers.ModelSerializer):

    class Meta:
        model = MonthlyEnergySummary
        fields = [
            "id",
            "customer",
            "month",
            "year",
            "total_energy",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "customer",
            "month",
            "year",
            "total_energy",
            "updated_at",
        ]
