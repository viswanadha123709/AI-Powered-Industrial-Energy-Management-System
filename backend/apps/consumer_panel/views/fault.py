from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from ..models import FaultEvent
from ..serializers import FaultEventSerializer


class FaultEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FaultEventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return FaultEvent.objects.filter(
            channel__device__customer__user=self.request.user
        )
