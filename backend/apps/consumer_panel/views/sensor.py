from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from ..models import ChannelLiveState, SensorReading
from ..serializers import ChannelLiveStateSerializer, SensorReadingSerializer


class SensorReadingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SensorReadingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SensorReading.objects.filter(
            channel__device__customer__user=self.request.user
        ).select_related("channel")


class ChannelLiveStateViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ChannelLiveStateSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ChannelLiveState.objects.filter(
            channel__device__customer__user=self.request.user
        )
