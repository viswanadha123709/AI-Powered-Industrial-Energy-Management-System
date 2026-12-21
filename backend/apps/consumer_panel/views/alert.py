from ..models import Alert
from ..serializers import AlertSerializer
from .base import ConsumerBaseViewSet


class AlertViewSet(ConsumerBaseViewSet):
    serializer_class = AlertSerializer

    def get_queryset(self):
        return Alert.objects.filter(
            customer=self.get_customer()
        )
