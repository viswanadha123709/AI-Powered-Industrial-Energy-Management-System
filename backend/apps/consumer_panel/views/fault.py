from ..models import FaultEvent
from ..serializers import FaultEventSerializer
from .base import ConsumerReadOnlyViewSet


class FaultEventViewSet(ConsumerReadOnlyViewSet):
    serializer_class = FaultEventSerializer

    def get_queryset(self):
        return FaultEvent.objects.filter(
            channel__device__customer=self.get_customer()
        )
