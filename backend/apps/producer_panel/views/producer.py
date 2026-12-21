from rest_framework import serializers

from ..models import Producer
from ..serializers import ProducerSerializer
from .base import ProducerBaseViewSet


class ProducerViewSet(ProducerBaseViewSet):
    serializer_class = ProducerSerializer

    def get_queryset(self):
        return Producer.objects.filter(
            industry=self.get_industry(),
        )

    def perform_create(self, serializer):
        industry = self.get_industry()
        if Producer.objects.filter(industry=industry).exists():
            raise serializers.ValidationError(
                "A producer profile already exists for this industry."
            )
        serializer.save(industry=industry)

    def perform_update(self, serializer):
        serializer.save(industry=self.get_industry())
