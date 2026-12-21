from ..models import ProducerAlert
from ..serializers import ProducerAlertSerializer
from .base import ProducerBaseViewSet


class ProducerAlertViewSet(ProducerBaseViewSet):
    serializer_class = ProducerAlertSerializer

    def get_queryset(self):
        return ProducerAlert.objects.filter(
            producer=self.get_producer(),
        )

    def perform_create(self, serializer):
        serializer.save(producer=self.get_producer())

    def perform_update(self, serializer):
        serializer.save(producer=self.get_producer())
