import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.accounts.models import Customer, Industry


class Device(models.Model):

    class Status(models.TextChoices):
        ONLINE = "online", "Online"
        OFFLINE = "offline", "Offline"
        REVOKED = "revoked", "Revoked"

    class PowerStatus(models.TextChoices):
        ON = "on", "ON"
        OFF = "off", "OFF"
        UNKNOWN = "unknown", "Unknown"

    class ApprovalStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="devices"
    )
    industry = models.ForeignKey(
        Industry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consumer_devices"
    )

    device_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=100)

    api_key_hash = models.CharField(max_length=255)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OFFLINE
    )
    power_status = models.CharField(
        max_length=20,
        choices=PowerStatus.choices,
        default=PowerStatus.UNKNOWN
    )
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
    )
    is_industry_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        Industry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_devices",
    )
    supply_enabled = models.BooleanField(default=True)

    last_seen_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_operational(self):
        """Return True only when device is approved, supply is enabled, and not revoked."""
        return (
            self.is_industry_approved
            and self.supply_enabled
            and self.status != self.Status.REVOKED
        )

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        return self.device_id


class DeviceChannel(models.Model):

    device = models.ForeignKey(
        Device,
        on_delete=models.CASCADE,
        related_name="channels"
    )

    channel_id = models.CharField(max_length=100)
    channel_number = models.PositiveIntegerField()
    name = models.CharField(max_length=100)

    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["device", "channel_id"],
                name="unique_device_channel_id"
            ),
            models.UniqueConstraint(
                fields=["device", "channel_number"],
                name="unique_device_channel_number"
            )
        ]

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        return self.channel_id


class Appliance(models.Model):

    class PowerStatus(models.TextChoices):
        ON = "on", "ON"
        OFF = "off", "OFF"
        UNKNOWN = "unknown", "Unknown"

    class ApprovalStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="appliances"
    )

    channel = models.OneToOneField(
        DeviceChannel,
        on_delete=models.CASCADE,
        related_name="appliance"
    )

    name = models.CharField(max_length=100)
    appliance_type = models.CharField(max_length=100)

    rated_power = models.FloatField(null=True, blank=True)

    is_controllable = models.BooleanField(default=True)

    power_status = models.CharField(
        max_length=20,
        choices=PowerStatus.choices,
        default=PowerStatus.UNKNOWN
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        return self.name


class SensorReading(models.Model):

    channel = models.ForeignKey(
        DeviceChannel,
        on_delete=models.CASCADE,
        related_name="readings"
    )

    voltage = models.FloatField(null=True, blank=True)
    current = models.FloatField(null=True, blank=True)
    power = models.FloatField(null=True, blank=True)
    energy = models.FloatField(null=True, blank=True)
    temperature = models.FloatField(null=True, blank=True)
    frequency = models.FloatField(null=True, blank=True)
    power_factor = models.FloatField(null=True, blank=True)

    extra_data = models.JSONField(default=dict, blank=True)

    timestamp = models.DateTimeField(default=timezone.now)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["channel", "timestamp"])
        ]

    def __str__(self):
        return f"{self.channel.channel_id} - {self.timestamp}"


class ChannelLiveState(models.Model):

    channel = models.OneToOneField(
        DeviceChannel,
        on_delete=models.CASCADE,
        related_name="live_state"
    )

    voltage = models.FloatField(null=True, blank=True)
    current = models.FloatField(null=True, blank=True)
    power = models.FloatField(null=True, blank=True)
    energy = models.FloatField(null=True, blank=True)
    temperature = models.FloatField(null=True, blank=True)
    frequency = models.FloatField(null=True, blank=True)
    power_factor = models.FloatField(null=True, blank=True)

    risk_status = models.CharField(
        max_length=20,
        default="normal"
    )

    meter_generation = models.CharField(max_length=100, default="generation_1")
    last_sequence_number = models.BigIntegerField(null=True, blank=True)
    last_reading_at = models.DateTimeField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["channel", "updated_at"]),
        ]

    def __str__(self):
        return f"Live state - {self.channel.channel_id}"


class DeviceLiveState(models.Model):
    """Latest electrical readings and cumulative energy for the main device/home meter."""

    device = models.OneToOneField(
        Device,
        on_delete=models.CASCADE,
        related_name="live_state",
    )

    voltage = models.FloatField(null=True, blank=True)
    current = models.FloatField(null=True, blank=True)
    power = models.FloatField(null=True, blank=True)
    energy = models.FloatField(null=True, blank=True)
    power_factor = models.FloatField(null=True, blank=True)

    meter_generation = models.CharField(max_length=100, default="generation_1")
    last_sequence_number = models.BigIntegerField(null=True, blank=True)
    last_reading_at = models.DateTimeField(null=True, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["device", "updated_at"]),
        ]

    def __str__(self):
        return f"Device live state - {self.device.device_id}"


class ApplianceThreshold(models.Model):

    appliance = models.OneToOneField(
        Appliance,
        on_delete=models.CASCADE,
        related_name="threshold"
    )

    min_voltage = models.FloatField(null=True, blank=True)
    max_voltage = models.FloatField(null=True, blank=True)
    max_current = models.FloatField(null=True, blank=True)
    max_power = models.FloatField(null=True, blank=True)
    max_temperature = models.FloatField(null=True, blank=True)

    emergency_multiplier = models.FloatField(default=2.0)

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        return f"Threshold - {self.appliance.name}"


class FaultEvent(models.Model):

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"
        FALSE_ALARM = "false_alarm", "False Alarm"

    channel = models.ForeignKey(
        DeviceChannel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faults"
    )

    fault_type = models.CharField(max_length=100)
    description = models.TextField()

    measured_value = models.FloatField(null=True, blank=True)
    threshold_value = models.FloatField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN
    )

    detected_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        return self.fault_type


class Alert(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="alerts"
    )

    fault = models.ForeignKey(
        FaultEvent,
        on_delete=models.CASCADE,
        related_name="alerts"
    )

    message = models.TextField()
    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        return self.message[:50]


class DeviceCommand(models.Model):

    class Command(models.TextChoices):
        ON = "on", "ON"
        OFF = "off", "OFF"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        EXPIRED = "expired", "Expired"

    command_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    device = models.ForeignKey(
        Device,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="device_commands"
    )

    channel = models.ForeignKey(
        DeviceChannel,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="commands"
    )

    command = models.CharField(
        max_length=10,
        choices=Command.choices
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    response_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["device", "status"]),
            models.Index(fields=["channel", "status"]),
        ]

    def clean(self):
        # Every command must target either a device channel (consumer) or a whole device (industry).
        if self.device is None and self.channel is None:
            raise ValidationError("A command must target either a device or a channel.")

    def __str__(self):
        target = self.channel.channel_id if self.channel else (
            self.device.device_id if self.device else "unknown"
        )
        return f"{self.command} - {target}"


class DailyEnergySummary(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="daily_energy"
    )

    date = models.DateField()
    total_energy = models.FloatField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "date"],
                name="unique_customer_daily_energy"
            )
        ]


class MonthlyEnergySummary(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="monthly_energy"
    )

    month = models.PositiveIntegerField()
    year = models.PositiveIntegerField()

    total_energy = models.FloatField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "month", "year"],
                name="unique_customer_monthly_energy"
            )
        ]
