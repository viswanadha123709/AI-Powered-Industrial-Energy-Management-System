from rest_framework import serializers

from .models import (
    Device,
    DeviceChannel,
    Appliance,
    SensorReading,
    ChannelLiveState,
    ApplianceThreshold,
    FaultEvent,
    Alert,
    DeviceCommand,
    DailyEnergySummary,
    MonthlyEnergySummary
)


class DeviceSerializer(serializers.ModelSerializer):

    class Meta:
        model = Device
        fields = [
            "id",
            "device_id",
            "name",
            "status",
            "last_seen_at",
            "created_at"
        ]

        read_only_fields = [
            "status",
            "last_seen_at",
            "created_at"
        ]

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


class SensorReadingSerializer(serializers.ModelSerializer):

    class Meta:
        model = SensorReading
        fields = "__all__"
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
        fields = "__all__"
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
            "risk_status",
            "updated_at",
        ]


class ApplianceThresholdSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApplianceThreshold
        fields = "__all__"


class FaultEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = FaultEvent
        fields = "__all__"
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
        fields = "__all__"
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
        fields = "__all__"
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
        fields = "__all__"
        read_only_fields = [
            "id",
            "customer",
            "month",
            "year",
            "total_energy",
            "updated_at",
        ]

