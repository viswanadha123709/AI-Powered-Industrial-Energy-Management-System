from ..models import PowerDistribution
from ..serializers import PowerDistributionSerializer
from .base import ProducerBaseViewSet


class PowerDistributionViewSet(ProducerBaseViewSet):
    serializer_class = PowerDistributionSerializer

    def get_queryset(self):
        return PowerDistribution.objects.filter(
            producer=self.get_producer(),
        )

    def perform_create(self, serializer):
        serializer.save(producer=self.get_producer())

    def perform_update(self, serializer):
        serializer.save(producer=self.get_producer())
