from django.db import transaction

from .models import Battery, BatteryReading


def record_latest_battery_reading(battery, validated_data):
    """
    Save only the latest BatteryReading for live battery monitoring.

    Previous readings for this battery are deleted inside a transaction so
    we keep live status without storing historical battery logs.
    """
    with transaction.atomic():
        locked_battery = Battery.objects.select_for_update().get(pk=battery.pk)
        BatteryReading.objects.filter(battery=locked_battery).delete()
        return BatteryReading.objects.create(**validated_data)
