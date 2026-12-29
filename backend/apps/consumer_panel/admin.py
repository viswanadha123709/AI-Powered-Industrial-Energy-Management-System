from django.contrib import admin

from .models import (
    Alert,
    Appliance,
    ApplianceThreshold,
    ChannelLiveState,
    DailyEnergySummary,
    Device,
    DeviceChannel,
    DeviceCommand,
    DeviceLiveState,
    FaultEvent,
    MonthlyEnergySummary,
    SensorReading,
)

admin.site.register(Device)
admin.site.register(DeviceChannel)
admin.site.register(Appliance)
admin.site.register(SensorReading)
admin.site.register(ChannelLiveState)
admin.site.register(DeviceLiveState)
admin.site.register(ApplianceThreshold)
admin.site.register(FaultEvent)
admin.site.register(Alert)
admin.site.register(DeviceCommand)
admin.site.register(DailyEnergySummary)
admin.site.register(MonthlyEnergySummary)
