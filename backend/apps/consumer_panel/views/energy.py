from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from ..models import DailyEnergySummary, MonthlyEnergySummary
from ..serializers import DailyEnergySummarySerializer, MonthlyEnergySummarySerializer


class DailyEnergySummaryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DailyEnergySummarySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return DailyEnergySummary.objects.filter(
            customer__user=self.request.user
        )


class MonthlyEnergySummaryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MonthlyEnergySummarySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return MonthlyEnergySummary.objects.filter(
            customer__user=self.request.user
        )
