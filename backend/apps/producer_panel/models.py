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
