from django.contrib import admin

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

admin.site.register(Producer)
admin.site.register(SolarPanel)
admin.site.register(SolarReading)
admin.site.register(Battery)
admin.site.register(BatteryReading)
admin.site.register(ConsumerDemand)
admin.site.register(PowerDistribution)
admin.site.register(ProducerAlert)
