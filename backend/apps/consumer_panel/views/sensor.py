from ..models import ChannelLiveState, DeviceLiveState, SensorReading
from ..serializers import (
    ChannelLiveStateSerializer,
    DeviceLiveStateSerializer,
    SensorReadingSerializer,
)
from .base import ConsumerReadOnlyViewSet


class SensorReadingViewSet(ConsumerReadOnlyViewSet):
    serializer_class = SensorReadingSerializer

    def get_queryset(self):
        return SensorReading.objects.filter(
            channel__device__customer=self.get_customer()
        ).select_related("channel")


class ChannelLiveStateViewSet(ConsumerReadOnlyViewSet):
    serializer_class = ChannelLiveStateSerializer

    def get_queryset(self):
        return ChannelLiveState.objects.filter(
            channel__device__customer=self.get_customer()
        ).select_related("channel", "channel__device")


class DeviceLiveStateViewSet(ConsumerReadOnlyViewSet):
    serializer_class = DeviceLiveStateSerializer

    def get_queryset(self):
        return DeviceLiveState.objects.filter(
            device__customer=self.get_customer()
        ).select_related("device")
