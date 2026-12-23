from ..models import DailyEnergySummary, MonthlyEnergySummary
from ..serializers import DailyEnergySummarySerializer, MonthlyEnergySummarySerializer
from .base import ConsumerReadOnlyViewSet


class DailyEnergySummaryViewSet(ConsumerReadOnlyViewSet):
    serializer_class = DailyEnergySummarySerializer

    def get_queryset(self):
        return DailyEnergySummary.objects.filter(
            customer=self.get_customer()
        )


class MonthlyEnergySummaryViewSet(ConsumerReadOnlyViewSet):
    serializer_class = MonthlyEnergySummarySerializer

    def get_queryset(self):
        return MonthlyEnergySummary.objects.filter(
            customer=self.get_customer()
        )
