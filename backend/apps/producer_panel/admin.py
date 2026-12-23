from django.contrib import admin

from .models import Battery, BatteryReading, Producer

admin.site.register(Producer)
admin.site.register(Battery)
admin.site.register(BatteryReading)
