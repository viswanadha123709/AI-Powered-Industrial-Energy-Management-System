
import uuid

from django.db import models
from django.utils import timezone

from apps.accounts.models import Customer


class Device(models.Model):

    class Status(models.TextChoices):
        UNCLAIMED = "unclaimed", "Unclaimed"
        ONLINE = "online", "Online"
        OFFLINE = "offline", "Offline"
        REVOKED = "revoked", "Revoked"

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="devices"
    )

    device_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=100)
    firmware_version = models.CharField(max_length=50, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNCLAIMED
    )

    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.device_id


class DeviceCredential(models.Model):

    device = models.OneToOneField(
        Device,
        on_delete=models.CASCADE,
        related_name="credential"
    )

    password_hash = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class DeviceConfiguration(models.Model):

    device = models.OneToOneField(
        Device,
        on_delete=models.CASCADE,
        related_name="configuration"
    )

    sampling_interval = models.PositiveIntegerField(default=2)
    is_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


class DeviceChannel(models.Model):

    device = models.ForeignKey(
        Device,
        on_delete=models.CASCADE,
        related_name="channels"
    )

    channel_number = models.PositiveIntegerField()
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["device", "channel_number"],
                name="unique_device_channel"
            )
        ]

    def __str__(self):
        return f"{self.device.device_id} - {self.name}"


class Appliance(models.Model):

    class ControlStatus(models.TextChoices):
        ON = "on", "ON"
        OFF = "off", "OFF"
        UNKNOWN = "unknown", "Unknown"

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="appliances"
    )

    channel = models.ForeignKey(
        DeviceChannel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appliances"
    )

    name = models.CharField(max_length=100)
    appliance_type = models.CharField(max_length=100)

    rated_power = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    is_controllable = models.BooleanField(default=False)

    control_status = models.CharField(
        max_length=10,
        choices=ControlStatus.choices,
        default=ControlStatus.UNKNOWN
    )

    last_controlled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class SensorReading(models.Model):

    channel = models.ForeignKey(
        DeviceChannel,
        on_delete=models.CASCADE,
        related_name="readings"
    )

    voltage = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    current = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True
    )

    power = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    energy = models.DecimalField(
        max_digits=12, decimal_places=3,
        null=True, blank=True
    )

    temperature = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    frequency = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    power_factor = models.DecimalField(
        max_digits=5, decimal_places=3,
        null=True, blank=True
    )

    timestamp = models.DateTimeField(default=timezone.now)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["channel", "timestamp"]),
        ]

    def __str__(self):
        return f"{self.channel} - {self.timestamp}"


class ChannelLiveState(models.Model):

    channel = models.OneToOneField(
        DeviceChannel,
        on_delete=models.CASCADE,
        related_name="live_state"
    )

    voltage = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    current = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True
    )

    power = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    temperature = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    avg_voltage = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    avg_current = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True
    )

    avg_power = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    sample_count = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True)


class ApplianceThreshold(models.Model):

    appliance = models.OneToOneField(
        Appliance,
        on_delete=models.CASCADE,
        related_name="thresholds"
    )

    min_voltage = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    max_voltage = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    max_current = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True
    )

    max_power = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    max_temperature = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True
    )

    emergency_multiplier = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=2.00
    )


class FaultEvent(models.Model):

    class FaultType(models.TextChoices):
        OVERCURRENT = "overcurrent", "Overcurrent"
        OVERVOLTAGE = "overvoltage", "Overvoltage"
        UNDERVOLTAGE = "undervoltage", "Undervoltage"
        OVERHEATING = "overheating", "Overheating"
        ABNORMAL_POWER = "abnormal_power", "Abnormal Power"
        SENSOR_MISSING = "sensor_missing", "Sensor Missing"
        OTHER = "other", "Other"

    class DetectionMethod(models.TextChoices):
        RULE_BASED = "rule_based", "Rule Based"
        ML = "ml", "Machine Learning"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        INVESTIGATING = "investigating", "Investigating"
        RESOLVED = "resolved", "Resolved"
        FALSE_ALARM = "false_alarm", "False Alarm"

    appliance = models.ForeignKey(
        Appliance,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faults"
    )

    channel = models.ForeignKey(
        DeviceChannel,
        on_delete=models.CASCADE,
        related_name="faults"
    )

    fault_type = models.CharField(
        max_length=30,
        choices=FaultType.choices
    )

    description = models.TextField(blank=True)

    measured_value = models.DecimalField(
        max_digits=12, decimal_places=3,
        null=True, blank=True
    )

    threshold_value = models.DecimalField(
        max_digits=12, decimal_places=3,
        null=True, blank=True
    )

    detection_method = models.CharField(
        max_length=20,
        choices=DetectionMethod.choices,
        default=DetectionMethod.RULE_BASED
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN
    )

    detected_at = models.DateTimeField(auto_now_add=True)


class RiskAssessment(models.Model):

    class RiskLevel(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    fault = models.ForeignKey(
        FaultEvent,
        on_delete=models.CASCADE,
        related_name="risk_assessments"
    )

    risk_score = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    risk_level = models.CharField(
        max_length=10,
        choices=RiskLevel.choices
    )

    reason = models.TextField(blank=True)
    assessed_at = models.DateTimeField(auto_now_add=True)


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


class DeviceCommand(models.Model):

    class CommandType(models.TextChoices):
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

    appliance = models.ForeignKey(
        Appliance,
        on_delete=models.CASCADE,
        related_name="commands"
    )

    command = models.CharField(
        max_length=5,
        choices=CommandType.choices
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING
    )

    response_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)


class MonthlyEnergySummary(models.Model):

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="energy_summaries"
    )

    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()

    total_energy = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0
    )

    estimated_bill = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "month", "year"],
                name="unique_customer_monthly_summary"
            )
        ]

    def __str__(self):
        return f"{self.customer} - {self.month}/{self.year}"
