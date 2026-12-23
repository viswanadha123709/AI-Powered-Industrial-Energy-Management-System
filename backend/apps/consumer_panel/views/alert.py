from ..models import Alert
from ..serializers import AlertSerializer
from .base import ConsumerBaseViewSet


class AlertViewSet(ConsumerBaseViewSet):
    serializer_class = AlertSerializer
    # Alerts are created internally by fault handling, not manually via POST.
    http_method_names = ["get", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Alert.objects.filter(
            customer=self.get_customer()
        ).select_related("fault")
