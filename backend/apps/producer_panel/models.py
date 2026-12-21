from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.accounts.models import Industry


class Producer(models.Model):
    industry = models.OneToOneField(
        Industry,
        on_delete=models.CASCADE,
        related_name="producer",
    )
    name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class SolarPanel(models.Model):
    producer = models.ForeignKey(
        Producer,
        on_delete=models.CASCADE,
        related_name="solar_panels",
    )
    name = models.CharField(max_length=120)
    capacity = models.FloatField(
        validators=[MinValueValidator(0.0)],
        help_text="Rated capacity in kW",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.producer.name})"


class SolarReading(models.Model):
    solar_panel = models.ForeignKey(
        SolarPanel,
        on_delete=models.CASCADE,
        related_name="readings",
    )
    voltage = models.FloatField(validators=[MinValueValidator(0.0)])
    current = models.FloatField(validators=[MinValueValidator(0.0)])
    power = models.FloatField(validators=[MinValueValidator(0.0)])
    energy = models.FloatField(validators=[MinValueValidator(0.0)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["solar_panel", "created_at"]),
        ]

    def __str__(self):
        return f"{self.solar_panel.name} - {self.created_at}"


class Battery(models.Model):
    producer = models.ForeignKey(
        Producer,
        on_delete=models.CASCADE,
        related_name="batteries",
    )
    name = models.CharField(max_length=120)
    capacity = models.FloatField(
        validators=[MinValueValidator(0.0)],
        help_text="Storage capacity in kWh",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.producer.name})"


class BatteryReading(models.Model):
    class Status(models.TextChoices):
        CHARGING = "charging", "Charging"
        DISCHARGING = "discharging", "Discharging"
        IDLE = "idle", "Idle"

    battery = models.ForeignKey(
        Battery,
        on_delete=models.CASCADE,
        related_name="readings",
    )
    voltage = models.FloatField(validators=[MinValueValidator(0.0)])
    current = models.FloatField(validators=[MinValueValidator(0.0)])
    power = models.FloatField(validators=[MinValueValidator(0.0)])
    battery_percentage = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)]
    )
    stored_energy = models.FloatField(validators=[MinValueValidator(0.0)])
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IDLE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["battery", "created_at"]),
        ]

    def __str__(self):
        return f"{self.battery.name} ({self.battery_percentage}%)"


class ConsumerDemand(models.Model):
    producer = models.ForeignKey(
        Producer,
        on_delete=models.CASCADE,
        related_name="consumer_demands",
    )
    total_demand = models.FloatField(
        validators=[MinValueValidator(0.0)],
        help_text="Total demand in kW",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.producer.name} - {self.total_demand} kW"


class PowerDistribution(models.Model):
    class SupplyStatus(models.TextChoices):
        NORMAL = "normal", "Normal"
        LIMITED = "limited", "Limited"
        STOPPED = "stopped", "Stopped"

    producer = models.ForeignKey(
        Producer,
        on_delete=models.CASCADE,
        related_name="power_distributions",
    )
    available_power = models.FloatField(validators=[MinValueValidator(0.0)])
    supplied_power = models.FloatField(validators=[MinValueValidator(0.0)])
    supply_status = models.CharField(
        max_length=20,
        choices=SupplyStatus.choices,
        default=SupplyStatus.NORMAL,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.producer.name} - {self.supply_status}"


class ProducerAlert(models.Model):
    class AlertType(models.TextChoices):
        LOW_BATTERY = "low_battery", "Low Battery"
        HIGH_DEMAND = "high_demand", "High Demand"
        SHORTAGE = "shortage", "Shortage"

    producer = models.ForeignKey(
        Producer,
        on_delete=models.CASCADE,
        related_name="alerts",
    )
    message = models.TextField()
    alert_type = models.CharField(
        max_length=20,
        choices=AlertType.choices,
    )
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.alert_type} - {self.producer.name}"
