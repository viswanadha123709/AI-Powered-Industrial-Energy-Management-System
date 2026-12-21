import math

from rest_framework import serializers

from .models import (
    Battery,
    BatteryReading,
    ConsumerDemand,
    PowerDistribution,
    Producer,
    ProducerAlert,
    SolarPanel,
    SolarReading,
)


def validate_non_negative_finite(value, field_label):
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


class SolarPanelSerializer(serializers.ModelSerializer):
    class Meta:
        model = SolarPanel
        fields = [
            "id",
            "producer",
            "name",
            "capacity",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "producer",
            "created_at",
        ]

    def validate_capacity(self, value):
        return validate_non_negative_finite(value, "Capacity")


class SolarReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SolarReading
        fields = [
            "id",
            "solar_panel",
            "voltage",
            "current",
            "power",
            "energy",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
        ]

    def validate_voltage(self, value):
        return validate_non_negative_finite(value, "Voltage")

    def validate_current(self, value):
        return validate_non_negative_finite(value, "Current")

    def validate_power(self, value):
        return validate_non_negative_finite(value, "Power")

    def validate_energy(self, value):
        return validate_non_negative_finite(value, "Energy")


class BatterySerializer(serializers.ModelSerializer):
    class Meta:
        model = Battery
        fields = [
            "id",
            "producer",
            "name",
            "capacity",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "producer",
            "created_at",
        ]

    def validate_capacity(self, value):
        return validate_non_negative_finite(value, "Capacity")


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

    def validate_voltage(self, value):
        return validate_non_negative_finite(value, "Voltage")

    def validate_current(self, value):
        return validate_non_negative_finite(value, "Current")

    def validate_power(self, value):
        return validate_non_negative_finite(value, "Power")

    def validate_stored_energy(self, value):
        return validate_non_negative_finite(value, "Stored energy")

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


class ConsumerDemandSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsumerDemand
        fields = [
            "id",
            "producer",
            "total_demand",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "producer",
            "created_at",
        ]

    def validate_total_demand(self, value):
        return validate_non_negative_finite(value, "Total demand")


class PowerDistributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PowerDistribution
        fields = [
            "id",
            "producer",
            "available_power",
            "supplied_power",
            "supply_status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "producer",
            "created_at",
        ]

    def validate_available_power(self, value):
        return validate_non_negative_finite(value, "Available power")

    def validate_supplied_power(self, value):
        return validate_non_negative_finite(value, "Supplied power")


class ProducerAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProducerAlert
        fields = [
            "id",
            "producer",
            "message",
            "alert_type",
            "is_resolved",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "producer",
            "created_at",
        ]
