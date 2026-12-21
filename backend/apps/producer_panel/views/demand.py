from ..models import ConsumerDemand
from ..serializers import ConsumerDemandSerializer
from .base import ProducerBaseViewSet


class ConsumerDemandViewSet(ProducerBaseViewSet):
    serializer_class = ConsumerDemandSerializer

    def get_queryset(self):
        return ConsumerDemand.objects.filter(
            producer=self.get_producer(),
        )

    def perform_create(self, serializer):
        serializer.save(producer=self.get_producer())

    def perform_update(self, serializer):
        serializer.save(producer=self.get_producer())
