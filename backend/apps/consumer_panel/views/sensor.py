from ..models import ChannelLiveState, SensorReading
from ..serializers import ChannelLiveStateSerializer, SensorReadingSerializer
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
        )
